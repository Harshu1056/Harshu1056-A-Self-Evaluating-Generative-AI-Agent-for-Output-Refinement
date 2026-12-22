import { useState } from "react";
import Markdown from "./Markdown";
import PipelineSteps from "./PipelineSteps";
import EvalPanel from "./EvalPanel";

function UserMessage({ run }) {
  if (!run) return null;
  return <article className="chat-message user-message">
    <div className="user-bubble">
      <span>{run.query}</span>
      {run.documentContext ? <small>{run.documentContext.filename}, {run.documentContext.item_count} items</small> : null}
    </div>
  </article>;
}

function AssistantMessage({ run, runStatus, isRunning, outcome, onCopy, onRegenerate, threshold }) {
  const [expanded, setExpanded] = useState(true);
  const [selectedTab, setSelectedTab] = useState("pass-1");
  if (!run) return null;
  const result = run.result;
  const answer = result?.iterations?.at(-1)?.refined_response || result?.final_response;

  return <article className="chat-message assistant-message">
    <div className="assistant-avatar" aria-hidden="true">SE</div>
    <div className="assistant-content">
      {isRunning ? <div className="assistant-status" aria-live="polite"><i /> <span>{runStatus?.stage || "Starting pipeline"}{runStatus?.iteration ? ` · Iteration ${runStatus.iteration}` : ""}</span></div> : null}
      {outcome === "cancelled" ? <p className="stopped-note">Run stopped.</p> : null}
      {outcome === "failed" ? <p className="inline-error">{run.error || "The pipeline could not complete."}</p> : null}
      {result ? <>
        <div className="answer markdown-content"><Markdown>{answer}</Markdown></div>
        <div className="message-actions">
          <button type="button" className="icon-button action-button" onClick={onCopy} aria-label="Copy answer" title="Copy answer">⧉</button>
          <button type="button" className="icon-button action-button" onClick={onRegenerate} aria-label="Regenerate answer" title="Regenerate answer">↻</button>
        </div>
        <PipelineSteps result={result} selectedTab={selectedTab} onSelectTab={setSelectedTab} expanded={expanded} onToggle={() => setExpanded((value) => !value)} />
        {expanded ? <EvalPanel result={result} threshold={threshold} selectedTab={selectedTab} onSelectTab={setSelectedTab} /> : null}
      </> : null}
    </div>
  </article>;
}

export default function Message(props) {
  return <>
    <UserMessage run={props.run} />
    <AssistantMessage {...props} />
  </>;
}
