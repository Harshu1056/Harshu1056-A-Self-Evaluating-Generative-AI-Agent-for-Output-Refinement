import { calculateOverallScore, formatLabel, formatScore, scoreColor, scoreKeys } from "../lib/scores";

export default function ScoreBars({ critique, threshold }) {
  const score = calculateOverallScore(critique);
  const safeThreshold = Number.isFinite(Number(threshold)) ? Number(threshold) : 7.5;
  const marker = Math.min(100, Math.max(0, safeThreshold * 10));
  return (
    <section className="score-bars" aria-label="Critique scores">
      {scoreKeys.map((key) => {
        const value = critique?.[key];
        const width = Math.min(100, Math.max(0, Number(value) || 0));
        return <div className="score-bar-row" key={key}>
          <span>{formatLabel(key)}</span>
          <div className="score-bar-track">
            <i className="threshold-mark" style={{ left: `${marker}%` }} aria-hidden="true" />
            <i className={`score-bar-fill ${scoreColor(value, threshold)}`} style={{ width: `${width * 10}%` }} aria-hidden="true" />
          </div>
          <strong>{formatScore(value)}</strong>
        </div>;
      })}
      <p className="score-average">Average {formatScore(score, 2)}. Vertical mark is the {formatScore(safeThreshold, 1)} threshold.</p>
    </section>
  );
}
