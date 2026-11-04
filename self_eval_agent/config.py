import os
from pathlib import Path

from dotenv import load_dotenv

load_dotenv()

OLLAMA_BASE_URL = os.getenv("OLLAMA_BASE_URL", "http://127.0.0.1:11434")
OLLAMA_MODEL = os.getenv("OLLAMA_MODEL", "gemma3:4b")
GENERATOR_MODEL = os.getenv("GENERATOR_MODEL", OLLAMA_MODEL)
CRITIC_MODEL = os.getenv("CRITIC_MODEL", OLLAMA_MODEL)
REFINER_MODEL = os.getenv("REFINER_MODEL", OLLAMA_MODEL)
GENERATOR_TEMPERATURE = 0.7
CRITIC_TEMPERATURE = 0.3
REFINER_TEMPERATURE = 0.5
MAX_ITERATIONS = 5
QUALITY_THRESHOLD = 7.5

# Evaluation ablations. Both preserve the pre-revision acceptance behaviour by default.
RETURN_BEST_SO_FAR = os.getenv("RETURN_BEST_SO_FAR", "false").strip().lower() == "true"
MINIMUM_DIMENSION_GATE_ENABLED = (
    os.getenv("MINIMUM_DIMENSION_GATE_ENABLED", "false").strip().lower() == "true"
)
MINIMUM_DIMENSION_SCORE = float(os.getenv("MINIMUM_DIMENSION_SCORE", "0"))

# Each local model call appends one machine-readable record for evaluation.
OLLAMA_TRACE_PATH = Path(
    os.getenv("OLLAMA_TRACE_PATH", str(Path(__file__).parent / "logs" / "ollama_calls.jsonl"))
)
