import { groupHistory } from "../lib/history";
import ThemeSwitch from "./ThemeSwitch";

function HistoryGroup({ title, items, activeId, onSelect, onRemove }) {
  if (!items.length) return null;
  return (
    <section className="history-group">
      <h2>{title}</h2>
      {items.map((item) => (
        <div className={item.id === activeId ? "history-item active" : "history-item"} key={item.id}>
          <button type="button" className="history-open" onClick={() => onSelect(item)} title={item.query}>
            <span>{item.query}</span>
            <small>{new Date(item.createdAt).toLocaleDateString()}</small>
          </button>
          <button type="button" className="history-remove" onClick={() => onRemove(item.id)} aria-label={`Remove ${item.query} from history`} title="Remove run">x</button>
        </div>
      ))}
    </section>
  );
}

export default function Sidebar({ history, activeId, onNewRun, onSelectHistory, onRemoveHistory, onClearHistory, settings, theme, onTheme, open, onClose }) {
  const groups = groupHistory(history);
  return (
    <aside className={open ? "sidebar drawer-open" : "sidebar"} aria-label="Run navigation">
      <div className="sidebar-head">
        <button className="new-run" type="button" onClick={onNewRun}>+ New run</button>
        <button className="drawer-close" type="button" aria-label="Close navigation" onClick={onClose}>x</button>
      </div>
      <nav className="history-list" aria-label="Saved runs">
        {history.length ? <div className="history-heading"><span>History</span><button type="button" onClick={onClearHistory}>Clear</button></div> : null}
        <HistoryGroup title="Today" items={groups.today} activeId={activeId} onSelect={onSelectHistory} onRemove={onRemoveHistory} />
        <HistoryGroup title="Previous 7 days" items={groups.recent} activeId={activeId} onSelect={onSelectHistory} onRemove={onRemoveHistory} />
        {!groups.today.length && !groups.recent.length ? <p className="sidebar-muted">Completed runs appear here.</p> : null}
      </nav>
      <div className="sidebar-bottom">
        <section className="settings-readonly">
          <div className="settings-title"><h2>Settings</h2><span>Read only</span></div>
          {settings ? <dl>
            <div><dt>Max iterations</dt><dd>{settings.max_iterations}</dd></div>
            <div><dt>Quality threshold</dt><dd>{settings.quality_threshold}</dd></div>
            <div><dt>Generator model</dt><dd>{settings.generator_model}</dd></div>
            <div><dt>Critic model</dt><dd>{settings.critic_model}</dd></div>
            <div><dt>Refiner model</dt><dd>{settings.refiner_model}</dd></div>
          </dl> : <p className="sidebar-muted">Loading settings...</p>}
        </section>
        <ThemeSwitch theme={theme} onChange={onTheme} />
      </div>
    </aside>
  );
}
