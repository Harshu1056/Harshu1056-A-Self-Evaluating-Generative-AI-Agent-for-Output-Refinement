const HISTORY_KEY = "self-eval-agent-history";
const THEME_KEY = "self-eval-agent-theme";
const ACTIVE_RUN_KEY = "self-eval-agent-active-run";

export function loadHistory() {
  try {
    const parsed = JSON.parse(localStorage.getItem(HISTORY_KEY) || "[]");
    return Array.isArray(parsed) ? parsed.slice(0, 20) : [];
  } catch {
    return [];
  }
}

export function saveHistory(history) {
  localStorage.setItem(HISTORY_KEY, JSON.stringify(history.slice(0, 20)));
}

export function makeHistoryItem({ query, documentContext, result }) {
  return {
    id: `${Date.now()}-${Math.random().toString(36).slice(2, 8)}`,
    query,
    documentContext: documentContext
      ? {
          filename: documentContext.filename,
          file_type: documentContext.file_type,
          item_count: documentContext.item_count,
          truncated: documentContext.truncated,
        }
      : null,
    result,
    createdAt: new Date().toISOString(),
  };
}

export function loadTheme() {
  return localStorage.getItem(THEME_KEY) === "bw" ? "bw" : "indigo";
}

export function saveTheme(theme) {
  localStorage.setItem(THEME_KEY, theme);
}

export function saveActiveRun(run) {
  sessionStorage.setItem(ACTIVE_RUN_KEY, JSON.stringify(run));
}

export function loadActiveRun() {
  try {
    return JSON.parse(sessionStorage.getItem(ACTIVE_RUN_KEY) || "null");
  } catch {
    return null;
  }
}

export function clearActiveRun() {
  sessionStorage.removeItem(ACTIVE_RUN_KEY);
}

export function groupHistory(history) {
  const now = new Date();
  const todayStart = new Date(now.getFullYear(), now.getMonth(), now.getDate()).getTime();
  const weekStart = todayStart - 6 * 24 * 60 * 60 * 1000;
  return {
    today: history.filter((item) => new Date(item.createdAt).getTime() >= todayStart),
    recent: history.filter((item) => {
      const time = new Date(item.createdAt).getTime();
      return time < todayStart && time >= weekStart;
    }),
  };
}
