import json
import re

from pydantic import BaseModel, Field

SCORE_FIELDS = (
    "accuracy_score",
    "consistency_score",
    "completeness_score",
    "clarity_score",
    "hallucination_score",
)
REQUIRED_CRITIQUE_FIELDS = SCORE_FIELDS + ("overall_score", "refinement_needed")
EMPTY_LIST_VALUES = {
    "none",
    "n/a",
    "no issue",
    "no issues",
    "no issues found",
    "no suggestion",
    "no suggestions",
    "no suggestions provided",
}
SCORE_DERIVED_FEEDBACK_PATTERNS = (
    r"\bthe critic rated\b",
    r"\bscore(?:s)?\s*(?:is|are|was|were|of|:|=|\d)",
    r"\brating\s*(?:is|was|of|:|=|\d)",
    r"\broom for improvement\b",
    r"^improve .+ and verify the response against the original request before finalizing\.$",
)


class CritiqueResult(BaseModel):
    accuracy_score: float = Field(default=5.0, ge=0.0, le=10.0)
    consistency_score: float = Field(default=5.0, ge=0.0, le=10.0)
    completeness_score: float = Field(default=5.0, ge=0.0, le=10.0)
    clarity_score: float = Field(default=5.0, ge=0.0, le=10.0)
    hallucination_score: float = Field(default=5.0, ge=0.0, le=10.0)
    issues_found: list[str] = Field(default_factory=list)
    suggestions: list[str] = Field(default_factory=list)
    overall_score: float = Field(default=5.0, ge=0.0, le=10.0)
    refinement_needed: bool = True


def calculate_overall_score(critique: CritiqueResult) -> float:
    """Use the five visible dimension scores as the single source of truth."""
    total = sum(float(getattr(critique, field)) for field in SCORE_FIELDS)
    return round(total / len(SCORE_FIELDS), 2)


def meets_quality_threshold(critique: CritiqueResult, threshold: float) -> bool:
    """An answer passes when its 0-10 average reaches the configured threshold."""
    return calculate_overall_score(critique) >= threshold


def meets_acceptance_criteria(
    critique: CritiqueResult,
    threshold: float,
    minimum_dimension_gate_enabled: bool = False,
    minimum_dimension_score: float = 0.0,
) -> bool:
    """Apply the configured average threshold and optional per-dimension safety gate."""
    if not meets_quality_threshold(critique, threshold):
        return False
    if not minimum_dimension_gate_enabled:
        return True
    return all(float(getattr(critique, field)) >= minimum_dimension_score for field in SCORE_FIELDS)


def normalize_feedback_items(items: list[str]) -> list[str]:
    """Keep response-specific feedback and discard placeholders or score summaries."""
    return [
        item.strip()
        for item in items
        if (
            item.strip()
            and item.strip().lower() not in EMPTY_LIST_VALUES
            and not any(
                re.search(pattern, item.strip(), re.IGNORECASE)
                for pattern in SCORE_DERIVED_FEEDBACK_PATTERNS
            )
        )
    ]


def _extract_json_block(raw_text: str) -> str:
    code_block_match = re.search(r"```(?:json)?\s*(\{.*?\})\s*```", raw_text, re.DOTALL)
    if code_block_match:
        return code_block_match.group(1)

    object_match = re.search(r"\{.*\}", raw_text, re.DOTALL)
    if object_match:
        return object_match.group(0)

    return raw_text


def parse_feedback_json(raw_text: str) -> tuple[list[str], list[str]]:
    """Parse a critic's feedback-only JSON response without inventing feedback."""
    try:
        parsed = json.loads(_extract_json_block(raw_text))
        if not isinstance(parsed, dict):
            return [], []

        issues = parsed.get("issues_found", [])
        suggestions = parsed.get("suggestions", [])
        if not isinstance(issues, list) or not isinstance(suggestions, list):
            return [], []
        if not all(isinstance(item, str) for item in issues + suggestions):
            return [], []
        return normalize_feedback_items(issues), normalize_feedback_items(suggestions)
    except Exception:
        return [], []


def parse_critique_json(raw_text: str) -> CritiqueResult:
    try:
        json_text = _extract_json_block(raw_text)
        parsed = json.loads(json_text)
        if not isinstance(parsed, dict):
            raise ValueError("Critique JSON must be an object.")
        missing_fields = [field for field in REQUIRED_CRITIQUE_FIELDS if field not in parsed]
        if missing_fields:
            raise ValueError(f"Missing critique fields: {', '.join(missing_fields)}")

        score_values = [parsed[field] for field in SCORE_FIELDS + ("overall_score",)]
        if any(isinstance(value, bool) or not isinstance(value, (int, float)) for value in score_values):
            raise ValueError("Critique scores must be numeric.")

        # Models occasionally return a consistent 0-100 rubric despite a 0-10 prompt.
        # Rescale only when all numeric score fields fit that rubric; mixed scales are invalid.
        if any(float(value) > 10.0 for value in score_values):
            if not all(0.0 <= float(value) <= 100.0 for value in score_values):
                raise ValueError("Critique scores are outside supported ranges.")
            parsed = dict(parsed)
            for field in SCORE_FIELDS + ("overall_score",):
                parsed[field] = float(parsed[field]) / 10.0
        critique = CritiqueResult(**parsed)
    except Exception:
        critique = CritiqueResult(overall_score=5.0, refinement_needed=True)

    critique.overall_score = calculate_overall_score(critique)
    critique.issues_found = normalize_feedback_items(critique.issues_found)
    critique.suggestions = normalize_feedback_items(critique.suggestions)
    return critique
