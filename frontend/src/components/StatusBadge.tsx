interface StatusBadgeProps {
  status: string;
  compact?: boolean;
}

const positive = new Set(["COMPLETED", "SUCCEEDED", "HIGH", "STRUCTURED"]);
const caution = new Set(["PARTIAL", "DEGRADED", "HYBRID", "CLARIFICATION"]);
const danger = new Set(["FAILED", "NO_ANSWER"]);

export function StatusBadge({ status, compact = false }: StatusBadgeProps) {
  const tone = positive.has(status)
    ? "positive"
    : caution.has(status)
      ? "caution"
      : danger.has(status)
        ? "danger"
        : "neutral";
  return (
    <span className={`status-badge status-${tone}${compact ? " status-compact" : ""}`}>
      <span className="status-dot" aria-hidden="true" />
      {status}
    </span>
  );
}
