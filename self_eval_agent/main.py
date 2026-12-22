from pipeline.orchestrator import PipelineOrchestrator
from utils.logger import Logger


def print_banner() -> None:
    banner = r"""
  ____       _  __   _____           _      _                    _
 / ___|  ___| |/ _| | ____|_ __   __| |    / \   __ _  ___ _ __ | |_
 \___ \ / _ \ | |_  |  _| | '_ \ / _` |   / _ \ / _` |/ _ \ '_ \| __|
  ___) |  __/ |  _| | |___| | | | (_| |  / ___ \ (_| |  __/ | | | |_
 |____/ \___|_|_|   |_____|_| |_|\__,_| /_/   \_\__, |\___|_| |_|\__|
                                                 |___/
"""
    print(banner)


def run_cli() -> None:
    logger = Logger()
    orchestrator = PipelineOrchestrator()
    print_banner()

    while True:
        try:
            query = input("\nEnter your query (or 'exit' to quit): ").strip()
            if query.lower() in {"exit", "quit"}:
                logger.log_success("Exiting Self-Evaluating AI Agent.")
                break
            if not query:
                logger.log_warning("Please enter a non-empty query.")
                continue

            result = orchestrator.run(query)
            logger.log_output("Initial Response", result.initial_response)

            for iteration in result.iterations:
                logger.log_step(f"Iteration {iteration['iteration_no']}")
                logger.log_score(iteration["critique"])
                logger.log_output("Refined Response", iteration["refined_response"])

            logger.log_success("Final Response")
            print(result.final_response)
            print(f"\nTotal iterations taken: {result.total_iterations}")
            print(f"Final overall score: {result.final_score}")
        except KeyboardInterrupt:
            print()
            logger.log_warning("Interrupted by user. Exiting gracefully.")
            break


if __name__ == "__main__":
    run_cli()
