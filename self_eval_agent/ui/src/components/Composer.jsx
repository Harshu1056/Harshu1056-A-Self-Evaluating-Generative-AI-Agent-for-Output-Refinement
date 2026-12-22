import { useEffect, useRef } from "react";

const ACCEPTED_FILES = ".pdf,.docx,.xlsx,.xls,.csv,.txt,.md,.json,.pptx";

export default function Composer({ query, onQueryChange, onSend, onStop, isRunning, isStopping, documentContext, isReadingDocument, onFileChange, onRemoveFile }) {
  const textareaRef = useRef(null);

  useEffect(() => {
    const textarea = textareaRef.current;
    if (!textarea) return;
    textarea.style.height = "auto";
    textarea.style.height = `${Math.min(textarea.scrollHeight, 160)}px`;
  }, [query]);

  function handleKeyDown(event) {
    if (event.key !== "Enter" || event.shiftKey) return;
    event.preventDefault();
    if (isRunning) return;
    onSend();
  }

  return (
    <div className="composer-wrap">
      {documentContext || isReadingDocument ? (
        <div className="attachment-chip">
          <span className="attachment-icon" aria-hidden="true">+</span>
          {isReadingDocument ? <span>Reading file...</span> : <>
            <span>{documentContext.filename}</span>
            <small>{documentContext.file_type}, {documentContext.item_count} items{documentContext.truncated ? ", first 24,000 characters used" : ""}</small>
            <button type="button" onClick={onRemoveFile} aria-label="Remove attached file">x</button>
          </>}
        </div>
      ) : null}
      <div className="composer">
        <label className="icon-button attach-button" aria-label="Attach a file" title="Attach a file">
          +
          <input type="file" accept={ACCEPTED_FILES} onChange={onFileChange} />
        </label>
        <textarea
          ref={textareaRef}
          value={query}
          onChange={(event) => onQueryChange(event.target.value)}
          onKeyDown={handleKeyDown}
          placeholder="Ask anything"
          rows="1"
          aria-label="Message"
        />
        <button
          className={isRunning ? "start-button stop" : "start-button"}
          type="button"
          onClick={isRunning ? () => onStop() : () => onSend()}
          disabled={isStopping || (!isRunning && !query.trim())}
          aria-label={isRunning ? "Stop agent" : "Start agent"}
          title={isRunning ? "Stop agent" : "Start agent"}
        >
          {isStopping ? "Stopping..." : isRunning ? "Stop" : "Start"}
        </button>
      </div>
      <p className="composer-hint">Enter or Ctrl+Enter to send. Shift+Enter for a new line.</p>
    </div>
  );
}
