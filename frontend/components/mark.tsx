export function Mark({ className = "size-7" }: { className?: string }) {
  return (
    <svg viewBox="0 0 28 28" aria-hidden className={`shrink-0 ${className}`}>
      <path d="M4 6.5A2.5 2.5 0 0 1 6.5 4H14v20H6.5A2.5 2.5 0 0 1 4 21.5z" fill="var(--color-text)" />
      <path d="M16.5 6.2 25 14l-8.5 7.8z" fill="var(--color-ember)" />
    </svg>
  );
}
