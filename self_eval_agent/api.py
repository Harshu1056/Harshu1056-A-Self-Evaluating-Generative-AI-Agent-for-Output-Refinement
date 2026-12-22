import csv
import json
from datetime import UTC, datetime
from io import StringIO
from threading import Event, Lock
from typing import BinaryIO
from uuid import uuid4

from fastapi import BackgroundTasks, FastAPI, File, HTTPException, UploadFile
from docx import Document
from openpyxl import load_workbook
from pypdf import PdfReader
from pptx import Presentation
import xlrd
from fastapi.middleware.cors import CORSMiddleware
from pydantic import BaseModel

from config import (
    CRITIC_MODEL,
    GENERATOR_MODEL,
    MAX_ITERATIONS,
    QUALITY_THRESHOLD,
    REFINER_MODEL,
)
from pipeline.orchestrator import PipelineOrchestrator
from utils.ollama_client import RunCancelled

app = FastAPI(title="Self-Evaluating AI Agent API")
RUNS: dict[str, dict[str, object]] = {}
RUNS_LOCK = Lock()
MAX_FILE_BYTES = 1024 * 1024 * 1024
MAX_PDF_CONTEXT_CHARS = 24_000
SUPPORTED_DOCUMENT_TYPES = {
    ".pdf": "PDF",
    ".docx": "Word document",
    ".xlsx": "Excel workbook",
    ".xls": "Excel workbook",
    ".csv": "CSV data",
    ".txt": "Text document",
    ".md": "Markdown document",
    ".json": "JSON data",
    ".pptx": "PowerPoint presentation",
}

app.add_middleware(
    CORSMiddleware,
    allow_origins=["*"],
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)


class RunRequest(BaseModel):
    query: str


def extract_pdf_text(file_stream: BinaryIO) -> tuple[str, int]:
    file_stream.seek(0)
    reader = PdfReader(file_stream)
    text = "\n".join(page.extract_text() or "" for page in reader.pages).strip()
    return text, len(reader.pages)


def extract_docx_text(file_stream: BinaryIO) -> tuple[str, int]:
    file_stream.seek(0)
    document = Document(file_stream)
    sections = [paragraph.text.strip() for paragraph in document.paragraphs if paragraph.text.strip()]
    for table_index, table in enumerate(document.tables, start=1):
        rows = [" | ".join(cell.text.strip() for cell in row.cells) for row in table.rows]
        sections.append(f"Table {table_index}:\n" + "\n".join(rows))
    return "\n\n".join(sections), len(document.paragraphs) + len(document.tables)


def extract_excel_text(file_stream: BinaryIO) -> tuple[str, int]:
    file_stream.seek(0)
    workbook = load_workbook(file_stream, read_only=True, data_only=True)
    sections: list[str] = []
    row_count = 0
    for worksheet in workbook.worksheets:
        rows: list[str] = [f"Sheet: {worksheet.title}"]
        for row in worksheet.iter_rows(values_only=True):
            values = [str(value).strip() if value is not None else "" for value in row]
            if any(values):
                rows.append(" | ".join(values))
                row_count += 1
        sections.append("\n".join(rows))
    return "\n\n".join(sections), row_count


def extract_legacy_excel_text(file_stream: BinaryIO, file_size: int) -> tuple[str, int]:
    if file_size > 100 * 1024 * 1024:
        raise ValueError("Large legacy XLS files should be converted to XLSX before analysis.")
    file_stream.seek(0)
    workbook = xlrd.open_workbook(file_contents=file_stream.read())
    sections: list[str] = []
    row_count = 0
    for worksheet in workbook.sheets():
        rows: list[str] = [f"Sheet: {worksheet.name}"]
        for row_index in range(worksheet.nrows):
            values = [str(value).strip() if value is not None else "" for value in worksheet.row_values(row_index)]
            if any(values):
                rows.append(" | ".join(values))
                row_count += 1
        sections.append("\n".join(rows))
    return "\n\n".join(sections), row_count


def extract_csv_text(file_stream: BinaryIO) -> tuple[str, int]:
    file_stream.seek(0)
    content = file_stream.read(MAX_PDF_CONTEXT_CHARS + 1).decode("utf-8-sig", errors="replace")
    rows = [" | ".join(row) for row in csv.reader(StringIO(content)) if any(cell.strip() for cell in row)]
    return "\n".join(rows), len(rows)


def extract_pptx_text(file_stream: BinaryIO) -> tuple[str, int]:
    file_stream.seek(0)
    presentation = Presentation(file_stream)
    sections: list[str] = []
    for slide_number, slide in enumerate(presentation.slides, start=1):
        texts = [shape.text.strip() for shape in slide.shapes if hasattr(shape, "text") and shape.text.strip()]
        sections.append(f"Slide {slide_number}:\n" + "\n".join(texts))
    return "\n\n".join(sections), len(presentation.slides)


def extract_plain_text(file_stream: BinaryIO, extension: str, file_size: int) -> tuple[str, int]:
    file_stream.seek(0)
    content = file_stream.read(MAX_PDF_CONTEXT_CHARS + 1).decode("utf-8-sig", errors="replace").strip()
    if extension == ".json" and file_size <= MAX_PDF_CONTEXT_CHARS:
        try:
            content = json.dumps(json.loads(content), indent=2, ensure_ascii=True)
        except json.JSONDecodeError as exc:
            raise ValueError("The JSON file is not valid.") from exc
    return content, len(content.splitlines())


def extract_document_text(file_stream: BinaryIO, extension: str, file_size: int) -> tuple[str, int]:
    if extension == ".pdf":
        return extract_pdf_text(file_stream)
    if extension == ".docx":
        return extract_docx_text(file_stream)
    if extension == ".xlsx":
        return extract_excel_text(file_stream)
    if extension == ".xls":
        return extract_legacy_excel_text(file_stream, file_size)
    if extension == ".csv":
        return extract_csv_text(file_stream)
    if extension == ".pptx":
        return extract_pptx_text(file_stream)
    return extract_plain_text(file_stream, extension, file_size)


def serialize_result(result: object) -> dict[str, object]:
    pipeline_result = result
    return {
        "user_query": pipeline_result.user_query,
        "initial_response": pipeline_result.initial_response,
        "iterations": pipeline_result.iterations,
        "final_response": pipeline_result.final_response,
        "total_iterations": pipeline_result.total_iterations,
        "final_score": pipeline_result.final_score,
        "final_critique": pipeline_result.final_critique,
        "quality_approved": pipeline_result.quality_approved,
        "improvement_log": pipeline_result.improvement_log,
        "stop_reason": pipeline_result.stop_reason,
        "duration_seconds": pipeline_result.duration_seconds,
    }


def execute_run(run_id: str, query: str) -> None:
    def update_status(stage: str, iteration: int) -> None:
        with RUNS_LOCK:
            RUNS[run_id].update({"stage": stage, "iteration": iteration})

    with RUNS_LOCK:
        cancel_event = RUNS[run_id]["cancel_event"]

    try:
        result = PipelineOrchestrator().run(
            query,
            status_callback=update_status,
            should_cancel=cancel_event.is_set,
        )
        with RUNS_LOCK:
            RUNS[run_id].update(
                {
                    "status": "completed",
                    "stage": "Completed",
                    "result": serialize_result(result),
                }
            )
    except RunCancelled:
        with RUNS_LOCK:
            RUNS[run_id].update(
                {
                    "status": "cancelled",
                    "stage": "Stopped",
                    "error": "Run stopped by user.",
                }
            )
    except Exception as exc:
        with RUNS_LOCK:
            RUNS[run_id].update(
                {
                    "status": "failed",
                    "stage": "Failed",
                    "error": str(exc),
                }
            )


@app.get("/api/settings")
def get_settings() -> dict[str, object]:
    return {
        "max_iterations": MAX_ITERATIONS,
        "quality_threshold": QUALITY_THRESHOLD,
        "generator_model": GENERATOR_MODEL,
        "critic_model": CRITIC_MODEL,
        "refiner_model": REFINER_MODEL,
    }


@app.post("/api/documents/extract")
async def extract_document(file: UploadFile = File(...)) -> dict[str, object]:
    filename = file.filename or "document"
    extension = "." + filename.rsplit(".", 1)[-1].lower() if "." in filename else ""
    if extension not in SUPPORTED_DOCUMENT_TYPES:
        raise HTTPException(
            status_code=415,
            detail="Supported files: PDF, DOCX, XLSX, XLS, CSV, TXT, MD, JSON, and PPTX. Convert legacy DOC files to DOCX first.",
        )

    file_stream = file.file
    file_stream.seek(0, 2)
    file_size = file_stream.tell()
    file_stream.seek(0)
    if not file_size:
        raise HTTPException(status_code=422, detail="The uploaded PDF is empty.")
    if file_size > MAX_FILE_BYTES:
        raise HTTPException(status_code=413, detail="Files must be 1 GB or smaller.")

    try:
        text, item_count = extract_document_text(file_stream, extension, file_size)
    except Exception as exc:
        raise HTTPException(status_code=422, detail=f"Could not read this file: {exc}") from exc

    if not text:
        raise HTTPException(status_code=422, detail="No readable text was found in this file.")

    context = text[:MAX_PDF_CONTEXT_CHARS]
    return {
        "filename": filename,
        "file_type": SUPPORTED_DOCUMENT_TYPES[extension],
        "item_count": item_count,
        "text": context,
        "truncated": len(text) > len(context),
    }


@app.post("/api/run")
def run_pipeline(payload: RunRequest) -> dict[str, object]:
    result = PipelineOrchestrator().run(payload.query.strip())
    return serialize_result(result)


@app.post("/api/runs", status_code=202)
def start_pipeline_run(payload: RunRequest, background_tasks: BackgroundTasks) -> dict[str, str]:
    query = payload.query.strip()
    if not query:
        raise HTTPException(status_code=422, detail="Query cannot be empty.")

    run_id = str(uuid4())
    with RUNS_LOCK:
        RUNS[run_id] = {
            "status": "running",
            "stage": "Queued",
            "iteration": 0,
            "started_at": datetime.now(UTC).isoformat(),
            "error": "",
            "result": None,
            "cancel_event": Event(),
        }
    background_tasks.add_task(execute_run, run_id, query)
    return {"run_id": run_id}


@app.post("/api/runs/{run_id}/cancel")
def cancel_pipeline_run(run_id: str) -> dict[str, str]:
    with RUNS_LOCK:
        run = RUNS.get(run_id)
        if run is None:
            raise HTTPException(status_code=404, detail="Run not found.")
        if run["status"] != "running":
            return {"status": str(run["status"]), "message": "Run is no longer active."}

        cancel_event = run["cancel_event"]
        cancel_event.set()
        run.update({"stage": "Stopping", "cancel_requested": True})
    return {"status": "cancelling", "message": "Stop requested."}


@app.get("/api/runs/{run_id}")
def get_pipeline_run(run_id: str) -> dict[str, object]:
    with RUNS_LOCK:
        run = RUNS.get(run_id)
        if run is None:
            raise HTTPException(status_code=404, detail="Run not found.")
        return {key: value for key, value in run.items() if key != "cancel_event"}
