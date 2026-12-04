const METRICS = [
  ['total_listings', 'Total listings'],
  ['cities', 'Cities'],
  ['categories', 'Categories'],
  ['sources', 'Sources'],
];

export default function SummaryMetrics({ summary }) {
  return (
    <dl className="metrics">
      {METRICS.map(([key, label]) => (
        <div className="surface" key={key}>
          <dt>{label}</dt>
          <dd>{summary[key].toLocaleString('en-IN')}</dd>
        </div>
      ))}
    </dl>
  );
}
