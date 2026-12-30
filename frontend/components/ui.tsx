import Link from "next/link";
import { STAGES } from "@/lib/api";
import { type State, STATE_WORDS } from "@/lib/pipeline";

export function PageHead({ title, children, actions }: { title: string; children?: React.ReactNode; actions?: React.ReactNode }) {
  return (
    <header className="flex flex-wrap items-end justify-between gap-x-8 gap-y-5 pt-2 pb-4 md:pt-6">
      <div className="max-w-[46rem]">
        <h1 className="headline">{title}</h1>
        {children && <p className="mt-3 max-w-[60ch] text-lg leading-relaxed text-soft">{children}</p>}
      </div>
      {actions && <div className="flex flex-wrap gap-2">{actions}</div>}
    </header>
  );
}

export function Panel({ title, more, children, className = "" }: { title?: string; more?: { href: string; label: string }; children: React.ReactNode; className?: string }) {
  return (
    <section className={`panel min-w-0 p-5 md:p-6 ${className}`}>
      {title && (
        <div className="mb-4 flex items-baseline justify-between gap-4">
          <h2 className="section-title">{title}</h2>
          {more && (
            <Link href={more.href} className="text-link shrink-0 text-sm text-soft hover:text-text">
              {more.label}
            </Link>
          )}
        </div>
      )}
      {children}
    </section>
  );
}

export function Loading({ label, className = "h-64" }: { label: string; className?: string }) {
  return (
    <div role="status" className={`panel ${className}`}>
      <span className="sr-only">Loading {label}</span>
    </div>
  );
}

export function Problem({ children }: { children: React.ReactNode }) {
  return (
    <p role="alert" className="rounded-xl border border-rose/50 p-4 break-words text-rose">
      {children}
    </p>
  );
}

const TONE: Record<State, string> = {
  done: "text-text",
  working: "text-ember",
  paused: "text-text",
  waiting: "text-soft",
  yours: "text-amber",
  stopped: "text-rose",
  planned: "text-soft",
  unknown: "text-soft",
};

const SHAPE: Record<State, string> = {
  done: "rounded-full bg-clay",
  working: "beam rounded-full",
  paused: "rounded-full border-[3px] border-clay",
  waiting: "rounded-full border-2 border-soft/50",
  yours: "rounded-full bg-amber ring-4 ring-amber/20",
  stopped: "rounded-[2px] bg-rose",
  planned: "rounded-full border-2 border-dashed border-soft/50",
  unknown: "rounded-[2px] border-2 border-soft/50",
};

/** The shape changes with the state too, so colour is never the only sign. */
export const StateDot = ({ state }: { state: State }) => <span aria-hidden className={`inline-block size-2.5 shrink-0 ${SHAPE[state]}`} />;

export function StateLabel({ state, children }: { state: State; children?: React.ReactNode }) {
  return (
    <span className={`inline-flex items-center gap-2 ${TONE[state]}`}>
      <StateDot state={state} />
      {children ?? STATE_WORDS[state]}
    </span>
  );
}

function stageState(stage: string): State {
  if (stage.startsWith("awaiting")) return "yours";
  if (stage === "failed" || stage === "cancelled") return "stopped";
  if (stage === "approved") return "done";
  return stage === "created" ? "waiting" : "working";
}

/** A paused production is not running, so it never gets the live beam. */
export function StageLabel({ stage, paused }: { stage: string; paused?: boolean | null }) {
  if (stage === "rendering" && paused) return <StateLabel state="paused" />;
  return <StateLabel state={stageState(stage)}>{STAGES[stage] ?? stage}</StateLabel>;
}

export function DemoBadge() {
  return (
    <span title="A real sample video made during development" className="inline-block rounded-md bg-raised px-1.5 py-0.5 align-middle font-sans text-xs font-medium text-soft">
      Demo
    </span>
  );
}

export function Segmented<T extends string>({ label, value, options, onChange }: { label: string; value: T; options: { value: T; label: React.ReactNode; count?: number }[]; onChange: (value: T) => void }) {
  return (
    <div role="group" aria-label={label} className="flex max-w-full gap-1 relative overflow-x-auto rounded-xl bg-panel p-1">
      {options.map((o) => (
        <button
          key={o.value}
          type="button"
          aria-pressed={o.value === value}
          onClick={() => onChange(o.value)}
          className="flex min-h-9 shrink-0 cursor-pointer items-center gap-2 rounded-lg px-3 text-sm font-medium text-soft transition-colors hover:text-text aria-pressed:bg-text aria-pressed:text-ink"
        >
          {o.label}
          {o.count !== undefined && <span className="tabular-nums opacity-70">{o.count}</span>}
        </button>
      ))}
    </div>
  );
}
