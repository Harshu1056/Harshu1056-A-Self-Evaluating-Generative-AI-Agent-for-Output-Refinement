export default function ThemeSwitch({ theme, onChange }) {
  return (
    <div className="theme-switch" aria-label="Theme">
      <button type="button" className={theme === "indigo" ? "active" : ""} onClick={() => onChange("indigo")}>Indigo</button>
      <button type="button" className={theme === "bw" ? "active" : ""} onClick={() => onChange("bw")}>Black &amp; white</button>
    </div>
  );
}
