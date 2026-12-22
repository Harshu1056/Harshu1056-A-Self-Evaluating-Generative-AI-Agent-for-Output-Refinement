import { calculateOverallScore, critiquesMatch, formatScore } from "../lib/scores";

export default function PipelineSteps({ result, selectedTab, onSelectTab, expanded, onToggle }) {
  const iterations = result?.iterations || [];
  const lastCritique = iterations.at(-1)?.critique;
  const hasFinalCheck = result?.final_critique && !critiquesMatch(lastCritique, result.final_critique);
  const finalCritique = hasFinalCheck ? result.final_critique : lastCritique || result?.final_critique;
  const refinements = iterations.filter((item) => item.critique?.refinement_needed).length;
  const panelId = "evaluation-panel";

  return (
    <section className="pipeline-view" aria-label="Self-evaluation pipeline">
      <div className="stepper-row">
        <button type="button" className={selectedTab === "pass-1" ? "pipeline-chip active" : "pipeline-chip"} onClick={() => onSelectTab("pass-1")}>
          <b>✓</b> Generate
        </button>
        {iterations.map((item) => <span className="pipeline-set" key={item.iteration_no}>
          <button
            type="button"
            className={selectedTab === `pass-${item.iteration_no}` ? "pipeline-chip active" : "pipeline-chip"}
            onClick={() => onSelectTab(`pass-${item.iteration_no}`)}
          >
            <b>✓</b> Pass {item.iteration_no} · {formatScore(calculateOverallScore(item.critique))}
          </button>
          {item.critique?.refinement_needed ? <button type="button" className="pipeline-chip refine" onClick={() => onSelectTab(`pass-${item.iteration_no}`)}>✓ Refine</button> : null}
        </span>)}
        {hasFinalCheck ? <button type="button" className={selectedTab === "final" ? "pipeline-chip active" : "pipeline-chip"} onClick={() => onSelectTab("final")}><b>✓</b> Final check · {formatScore(calculateOverallScore(finalCritique))}</button> : null}
      </div>
      <button className="evaluation-toggle" type="button" onClick={onToggle} aria-expanded={expanded} aria-controls={panelId}>
        Score {formatScore(calculateOverallScore(finalCritique), 2)} · {refinements} refinements, {Number(result?.duration_seconds || 0).toFixed(0)}s <span aria-hidden="true">{expanded ? "⌃" : "⌄"}</span>
      </button>
    </section>
  );
}
