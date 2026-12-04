export default function StatusPanel({ title, children, onRetry, isError = false }) {
  return (
    <section className="surface status" role={isError ? 'alert' : 'status'}>
      <h2>{title}</h2>
      {children && <p>{children}</p>}
      {onRetry && (
        <button type="button" onClick={onRetry}>
          Retry
        </button>
      )}
    </section>
  );
}
