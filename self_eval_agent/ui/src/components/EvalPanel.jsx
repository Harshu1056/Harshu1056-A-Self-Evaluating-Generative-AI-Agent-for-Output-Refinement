import { useMemo, useState } from "react";
import { critiquesMatch, safeScore, scoreKeys } from "../lib/scores";
import Markdown from "./Markdown";
import ScoreBars from "./ScoreBars";

function FeedbackRows({ title, items, empty }) {
  return <section className="feedback-section"><h4>{title}</h4>{items?.length ? items.map((item, index) => <p key={index}>{item}</p>) : <p className="empty-feedback">{empty}</p>}</section>;
}

function concreteFeedback(critique, field) {
  return Array.isArray(critique?.[field])
    ? critique[field].filter((item) => typeof item === "string" && item.trim())
    : [];
}

export default function EvalPanel({ result, threshold, selectedTab, onSelectTab }) {
  const [refinedOpen, setRefinedOpen] = useState(false);
  const iterations = result?.iterations || [];
  const last = iterations.at(-1);
  const hasFinalCheck = result?.final_critique && !critiquesMatch(last?.critique, result.final_critique);
  const tabs = [
    ...iterations.map((item) => ({ id: `pass-${item.iteration_no}`, label: `Pass ${item.iteration_no}`, item })),
    ...(hasFinalCheck ? [{ id: "final", label: "Final check", item: { response: result.final_response, refined_response: result.final_response, critique: result.final_critique } }] : []),
    { id: "log", label: "Log" },
  ];
  const current = tabs.find((tab) => tab.id === selectedTab) || tabs[0];
  const currentCritique = current?.item?.critique;
  const hasImperfectScore = scoreKeys.some((key) => safeScore(currentCritique?.[key]) < 10);
  const issues = concreteFeedback(currentCritique, "issues_found");
  const suggestions = concreteFeedback(currentCritique, "suggestions");
  const rawCritiqueLog = useMemo(() => ({
    quality_approved: result?.quality_approved,
    iterations: iterations.map((item) => ({ iteration_no: item.iteration_no, critique: item.critique })),
    ...(hasFinalCheck ? { final_evaluation: result.final_critique } : {}),
  }), [hasFinalCheck, iterations, result]);

  return (
    <section className="eval-panel" id="evaluation-panel">
      <div className="eval-tabs" role="tablist" aria-label="Pipeline evaluation steps">
        {tabs.map((tab) => <button key={tab.id} type="button" role="tab" aria-selected={selectedTab === tab.id} className={selectedTab === tab.id ? "active" : ""} onClick={() => onSelectTab(tab.id)}>{tab.label}</button>)}
      </div>
      {current.id === "log" ? <div role="tabpanel" className="log-panel">
        <h3>Improvement log</h3>
        {result?.improvement_log?.length ? <ol>{result.improvement_log.map((entry, index) => <li key={index}>{entry}</li>)}</ol> : <p>No refinements were needed.</p>}
        <p className="stop-reason">{result?.stop_reason || "Pipeline completed."}</p>
        <details><summary>Raw critique JSON</summary><pre>{JSON.stringify(rawCritiqueLog, null, 2)}</pre></details>
      </div> : <div role="tabpanel" className="pass-panel">
        <h3>Response evaluated in this pass</h3>
        <div className="markdown-content"><Markdown>{current.item?.response}</Markdown></div>
        <button className="refined-toggle" type="button" onClick={() => setRefinedOpen((open) => !open)} aria-expanded={refinedOpen}>
          {refinedOpen ? "Hide refined response" : "Show refined response"}
        </button>
        {refinedOpen ? <div className="refined-response">{current.item?.refined_response === current.item?.response ? <p>No changes: this pass met the threshold.</p> : <Markdown>{current.item?.refined_response}</Markdown>}</div> : null}
        <ScoreBars critique={current.item?.critique} threshold={threshold} />
        <div className="feedback-grid">
          <FeedbackRows title="Issues found" items={issues} empty={hasImperfectScore ? "The critic did not return a concrete output-based issue for this pass." : "No issues found."} />
          <FeedbackRows title="Suggestions applied" items={suggestions} empty={hasImperfectScore ? "The critic did not return a concrete output-based suggestion for this pass." : "No suggestions needed."} />
        </div>
      </div>}
    </section>
  );
}
