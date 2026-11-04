import json
import re
from datetime import UTC, datetime
from pathlib import Path
from time import perf_counter
from typing import Any, Callable

import requests

from config import OLLAMA_BASE_URL, OLLAMA_TRACE_PATH


class RunCancelled(Exception):
    """Raised when the user stops an active pipeline run."""


def clean_model_output(content: str) -> str:
    """Remove hidden reasoning without damaging intentional Markdown or code blocks."""
    content = re.sub(r"<think>.*?</think>\s*", "", content, flags=re.DOTALL | re.IGNORECASE)
    if "</think>" in content.lower():
        content = re.split(r"</think>\s*", content, maxsplit=1, flags=re.IGNORECASE)[1]
    content = re.sub(r"(?m)^\s*(?:\*{3,}|-{3,}|_{3,})\s*$", "", content)
    content = re.sub(r"\n{3,}", "\n\n", content)
    return content.strip()


class OllamaClient:
    def __init__(self, base_url: str = OLLAMA_BASE_URL) -> None:
        self.base_url = base_url.rstrip("/")

    def chat(
        self,
        model: str,
        temperature: float,
        messages: list[dict[str, str]],
        role: str = "unknown",
        should_cancel: Callable[[], bool] | None = None,
    ) -> str:
        started_at = perf_counter()
        trace: dict[str, Any] = {
            "timestamp_utc": datetime.now(UTC).isoformat(),
            "model": model,
            "role": role,
            "temperature": temperature,
            "prompt_eval_count": None,
            "eval_count": None,
            "total_duration_ns": None,
            "load_duration_ns": None,
            "wall_time_seconds": None,
            "status": "started",
        }
        if should_cancel is not None and should_cancel():
            raise RunCancelled("Run stopped by user.")

        request_payload = {
            "model": model,
            "messages": messages,
            "stream": should_cancel is not None,
            "think": False,
            "options": {"temperature": temperature},
        }
        response: requests.Response | None = None
        try:
            response = requests.post(
                f"{self.base_url}/api/chat",
                json=request_payload,
                timeout=300,
                stream=should_cancel is not None,
            )
            if response.status_code == 400 and "think" in response.text.lower():
                response.close()
                request_payload.pop("think")
                response = requests.post(
                    f"{self.base_url}/api/chat",
                    json=request_payload,
                    timeout=300,
                    stream=should_cancel is not None,
                )
            response.raise_for_status()

            if should_cancel is not None:
                content_parts: list[str] = []
                payload: dict[str, Any] = {}
                for line in response.iter_lines(decode_unicode=True):
                    if should_cancel():
                        raise RunCancelled("Run stopped by user.")
                    if not line:
                        continue
                    payload = json.loads(line)
                    message = payload.get("message", {})
                    chunk = message.get("content", "")
                    if isinstance(chunk, str):
                        content_parts.append(chunk)
                content = "".join(content_parts)
            else:
                payload = response.json()
                message = payload.get("message", {})
                content = message.get("content", "")
            if not isinstance(content, str):
                raise RuntimeError("Ollama returned a non-text response.")
            for key in ("prompt_eval_count", "eval_count", "total_duration", "load_duration"):
                trace_key = f"{key}_ns" if key.endswith("duration") else key
                trace[trace_key] = payload.get(key)
            trace["status"] = "completed"
            return clean_model_output(content)
        except Exception as exc:
            trace["status"] = "cancelled" if isinstance(exc, RunCancelled) else "failed"
            trace["error_type"] = type(exc).__name__
            raise
        finally:
            if response is not None:
                response.close()
            trace["wall_time_seconds"] = round(perf_counter() - started_at, 6)
            self._write_trace(trace)

    @staticmethod
    def _write_trace(trace: dict[str, Any]) -> None:
        """Append a best-effort call record without affecting model output semantics."""
        try:
            path = Path(OLLAMA_TRACE_PATH)
            path.parent.mkdir(parents=True, exist_ok=True)
            with path.open("a", encoding="utf-8") as trace_file:
                trace_file.write(json.dumps(trace, ensure_ascii=True) + "\n")
        except OSError:
            # Evaluation logging must never make an interactive response fail.
            pass
