export interface MetricCardValue {
  label: string;
  value: number;
  description: string;
  delta?: number;
  inverse?: boolean;
}

interface MetricCardsProps {
  metrics: MetricCardValue[];
}

export function MetricCards({ metrics }: MetricCardsProps) {
  return (
    <div className="metric-grid">
      {metrics.map((metric) => {
        const deltaGood = metric.delta !== undefined &&
          (metric.inverse ? metric.delta <= 0 : metric.delta >= 0);
        return (
          <article className="metric-card" key={metric.label}>
            <p>{metric.label}</p>
            <strong>{(metric.value * 100).toFixed(1)}%</strong>
            <span>{metric.description}</span>
            {metric.delta !== undefined && (
              <em className={deltaGood ? "delta-positive" : "delta-negative"}>
                {metric.delta >= 0 ? "+" : ""}
                {(metric.delta * 100).toFixed(1)} pp
              </em>
            )}
          </article>
        );
      })}
    </div>
  );
}
