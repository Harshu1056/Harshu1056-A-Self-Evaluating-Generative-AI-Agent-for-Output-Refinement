from dataclasses import dataclass, field
from time import perf_counter
from typing import Any, Callable

from agents.critic import CriticAgent
from agents.generator import GeneratorAgent
from agents.refiner import RefinerAgent
from config import (
    MAX_ITERATIONS,
    MINIMUM_DIMENSION_GATE_ENABLED,
    MINIMUM_DIMENSION_SCORE,
    QUALITY_THRESHOLD,
    RETURN_BEST_SO_FAR,
)
from utils.logger import Logger
from utils.ollama_client import RunCancelled
from utils.scorer import SCORE_FIELDS, meets_acceptance_criteria


@dataclass
class PipelineResult:
    user_query: str
    initial_response: str
    iterations: list[dict[str, Any]]
    final_response: str
    total_iterations: int
    final_score: float
    final_critique: dict[str, Any]
    quality_approved: bool
    improvement_log: list[str] = field(default_factory=list)
    stop_reason: str = ""
    duration_seconds: float = 0.0


class PipelineOrchestrator:
    def __init__(
        self,
        generator_model: str | None = None,
        critic_model: str | None = None,
        refiner_model: str | None = None,
    ) -> None:
        self.generator = GeneratorAgent(generator_model)
        self.critic = CriticAgent(critic_model)
        self.refiner = RefinerAgent(refiner_model)
        self.logger = Logger()

    def run(
        self,
        user_query: str,
        status_callback: Callable[[str, int], None] | None = None,
        should_cancel: Callable[[], bool] | None = None,
    ) -> PipelineResult:
        started_at = perf_counter()

        def update_status(stage: str, iteration: int = 0) -> None:
            if status_callback is not None:
                status_callback(stage, iteration)

        def ensure_not_cancelled() -> None:
            if should_cancel is not None and should_cancel():
                raise RunCancelled("Run stopped by user.")

        self.logger.log_step("PipelineOrchestrator.run")
        ensure_not_cancelled()
        update_status("Generating the initial response")
        initial_response = self.generator.generate(user_query, should_cancel=should_cancel)
        current_response = initial_response
        iterations: list[dict[str, Any]] = []
        improvement_log: list[str] = []
        final_score = 0.0
        final_critique: dict[str, Any] = {}
        quality_approved = False
        stop_reason = ""
        best_response = current_response
        best_score = float("-inf")
        best_critique: dict[str, Any] = {}

        for iteration_no in range(1, MAX_ITERATIONS + 1):
            ensure_not_cancelled()
            update_status("Critiquing the response", iteration_no)
            critique = self.critic.critique(
                user_query,
                current_response,
                should_cancel=should_cancel,
            )
            final_score = critique.overall_score
            if critique.overall_score > best_score:
                best_response = current_response
                best_score = critique.overall_score
                best_critique = critique.model_dump()

            if meets_acceptance_criteria(
                critique,
                QUALITY_THRESHOLD,
                MINIMUM_DIMENSION_GATE_ENABLED,
                MINIMUM_DIMENSION_SCORE,
            ):
                quality_approved = True
                final_critique = critique.model_dump()
                stop_reason = (
                    f"Average quality score reached the {QUALITY_THRESHOLD:.1f} / 10 threshold. "
                    f"Final average: {critique.overall_score:.2f} / 10."
                )
                improvement_log.append(stop_reason)
                iterations.append(
                    {
                        "iteration_no": iteration_no,
                        "response": current_response,
                        "critique": critique.model_dump(),
                        "refined_response": current_response,
                    }
                )
                break

            update_status("Refining the response", iteration_no)
            refined_response = self.refiner.refine(
                user_query,
                current_response,
                critique,
                should_cancel=should_cancel,
            )

            iterations.append(
                {
                    "iteration_no": iteration_no,
                    "response": current_response,
                    "critique": critique.model_dump(),
                    "refined_response": refined_response,
                }
            )
            improvement_log.append(
                f"Iteration {iteration_no}: addressed {len(critique.issues_found)} issues and "
                f"applied {len(critique.suggestions)} suggestions."
            )
            current_response = refined_response
        else:
            ensure_not_cancelled()
            update_status("Checking the final response", MAX_ITERATIONS)
            critique = self.critic.critique(
                user_query,
                current_response,
                should_cancel=should_cancel,
            )
            final_score = critique.overall_score
            final_critique = critique.model_dump()
            if critique.overall_score > best_score:
                best_response = current_response
                best_score = critique.overall_score
                best_critique = critique.model_dump()
            quality_approved = meets_acceptance_criteria(
                critique,
                QUALITY_THRESHOLD,
                MINIMUM_DIMENSION_GATE_ENABLED,
                MINIMUM_DIMENSION_SCORE,
            )
            if RETURN_BEST_SO_FAR and best_critique:
                current_response = best_response
                final_score = best_score
                final_critique = best_critique
                quality_approved = best_score >= QUALITY_THRESHOLD and (
                    not MINIMUM_DIMENSION_GATE_ENABLED
                    or all(
                        float(best_critique[field]) >= MINIMUM_DIMENSION_SCORE
                        for field in SCORE_FIELDS
                    )
                )
            if quality_approved:
                stop_reason = (
                    f"Average quality score reached the {QUALITY_THRESHOLD:.1f} / 10 threshold "
                    f"after {MAX_ITERATIONS} iterations. Final average: {final_score:.2f} / 10."
                )
            else:
                stop_reason = (
                    f"Safety cap reached after {MAX_ITERATIONS} iterations. The quality target was not met: "
                    f"the average score must be at least {QUALITY_THRESHOLD:.1f} / 10; "
                    f"final average is {final_score:.2f} / 10."
                )
            if RETURN_BEST_SO_FAR:
                stop_reason += " Return-best-so-far mode selected the highest-scoring evaluated candidate."
            improvement_log.append(stop_reason)

        update_status("Finalizing results", len(iterations))

        return PipelineResult(
            user_query=user_query,
            initial_response=initial_response,
            iterations=iterations,
            final_response=current_response,
            total_iterations=len(iterations),
            final_score=final_score,
            final_critique=final_critique,
            quality_approved=quality_approved,
            improvement_log=improvement_log,
            stop_reason=stop_reason,
            duration_seconds=round(perf_counter() - started_at, 2),
        )
