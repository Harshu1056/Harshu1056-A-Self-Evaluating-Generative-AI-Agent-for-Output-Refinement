export const scoreKeys = [
  "accuracy_score",
  "consistency_score",
  "completeness_score",
  "clarity_score",
  "hallucination_score",
];

export function safeScore(value) {
  const numeric = Number(value);
  return Number.isFinite(numeric) ? Math.min(10, Math.max(0, numeric)) : 0;
}

export function calculateOverallScore(critique) {
  if (!critique) {
    return 0;
  }

  return scoreKeys.reduce((total, key) => total + safeScore(critique[key]), 0) / scoreKeys.length;
}

export function formatScore(value, digits = 1) {
  return safeScore(value).toFixed(digits);
}

export function formatLabel(key) {
  const labels = {
    accuracy_score: "Accuracy",
    consistency_score: "Consistency",
    completeness_score: "Completeness",
    clarity_score: "Clarity",
    hallucination_score: "Hallucination-free",
  };
  return labels[key] || key.replaceAll("_", " ");
}

export function scoreColor(value, threshold) {
  const score = safeScore(value);
  if (score >= threshold) return "good";
  if (score >= threshold - 1) return "warn";
  return "bad";
}

export function critiquesMatch(first, second) {
  if (!first || !second) return false;
  return scoreKeys.every((key) => safeScore(first[key]) === safeScore(second[key]));
}
