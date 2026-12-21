import { useQuery } from "./api";

type Result = {
  variant: string;
  profiles: number;
  views: number;
  clicks: number;
  ctr: number;
};

export function Experiment() {
  const report = useQuery<Result[]>("/experiments/hybrid-v1?days=30");
  return (
    <details className="experiment">
      <summary>Ranking experiment · last 30 days</summary>
      <p>Demo traffic only. The two profiles cannot establish a winner.</p>
      {report.error ? (
        <p>Could not load exposure counts.</p>
      ) : !report.data ? (
        <p>Loading…</p>
      ) : !report.data.length ? (
        <p>Visit Discover to record views.</p>
      ) : (
        report.data.map((row) => (
          <p key={row.variant}>
            <b>{row.variant}</b> · {row.profiles} profile(s) · {row.views} views
            · {row.clicks} opens · {(row.ctr * 100).toFixed(1)}% opened
          </p>
        ))
      )}
    </details>
  );
}
