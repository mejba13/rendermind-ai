import Link from "next/link";
import { STAGES } from "@/lib/api";
import { type State, STATE_WORDS } from "@/lib/pipeline";

export function PageHead({ title, children, actions }: { title: string; children?: React.ReactNode; actions?: React.ReactNode }) {
  return (
    <header className="studio-head panel relative isolate flex flex-wrap items-center justify-between gap-4 overflow-hidden p-5 md:px-7 md:py-6">
      <svg
        aria-hidden
        viewBox="0 0 540 156"
        preserveAspectRatio="none"
        className="pointer-events-none absolute inset-y-0 right-0 -z-10 h-full w-[55%] opacity-35 [mask-image:linear-gradient(90deg,transparent,black)] max-sm:opacity-15"
        fill="none"
      >
        {Array.from({ length: 24 }, (_, i) => (
          <path
            key={i}
            d={`M0 ${160 - i * 3} C220 ${180 - i * 7} 285 ${-120 + i * 14} 540 ${130 - i * 7}`}
            stroke={i < 12 ? "#ae85f8" : "#ff8641"}
            strokeWidth=".85"
          />
        ))}
      </svg>
      <div className="min-w-0 flex-[1_1_22rem]">
        <h1 className="text-3xl font-semibold tracking-tight sm:text-4xl">{title}</h1>
        {children && <p className="mt-2 max-w-[60ch] text-base leading-relaxed text-soft">{children}</p>}
      </div>
      {actions && <div className="flex max-w-full flex-wrap items-center gap-2 [&_label]:max-w-full [&_select]:max-w-full">{actions}</div>}
    </header>
  );
}

export function Panel({
  title,
  more,
  children,
  className = "",
}: {
  title?: string;
  more?: { href: string; label: string };
  children: React.ReactNode;
  className?: string;
}) {
  return (
    <section className={`panel min-w-0 p-5 md:p-6 ${className}`}>
      {title && (
        <div className="mb-5 flex flex-wrap items-center justify-between gap-2 border-b border-line/60 pb-4">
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
  done: "text-leaf",
  working: "text-ember",
  paused: "text-text",
  waiting: "text-soft",
  yours: "text-amber",
  stopped: "text-rose",
  planned: "text-soft",
  unknown: "text-soft",
};

const SHAPE: Record<State, string> = {
  done: "rounded-full bg-leaf",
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
    <span className={`inline-flex items-center gap-2 text-sm font-medium ${TONE[state]}`}>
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
    <span
      title="A real sample video made during development"
      className="inline-block rounded-md bg-raised px-1.5 py-0.5 align-middle font-sans text-xs font-medium text-soft"
    >
      Demo
    </span>
  );
}

export function Segmented<T extends string>({
  label,
  value,
  options,
  onChange,
}: {
  label: string;
  value: T;
  options: { value: T; label: React.ReactNode; count?: number }[];
  onChange: (value: T) => void;
}) {
  const longList = options.length > 4 && options.every((option) => typeof option.label === "string");
  return (
    <>
      {longList && (
        <select className="field w-full sm:w-auto lg:hidden" aria-label={label} value={value} onChange={(e) => onChange(e.target.value as T)}>
          {options.map((option) => (
            <option key={option.value} value={option.value}>
              {option.label}
              {option.count === undefined ? "" : ` (${option.count})`}
            </option>
          ))}
        </select>
      )}
      <div
        role="group"
        aria-label={label}
        className={`relative ${longList ? "hidden lg:flex" : "flex"} max-w-full gap-1 overflow-x-auto rounded-xl border border-line/60 bg-ink/60 p-1 [scrollbar-width:thin]`}
      >
        {options.map((o) => (
          <button
            key={o.value}
            type="button"
            aria-pressed={o.value === value}
            onClick={() => onChange(o.value)}
            className="flex min-h-9 shrink-0 cursor-pointer items-center gap-2 rounded-lg px-3 text-sm font-medium text-soft transition-colors hover:text-text aria-pressed:bg-ember/15 aria-pressed:text-ember"
          >
            {o.label}
            {o.count !== undefined && <span className="rounded-md bg-white/5 px-1.5 text-xs tabular-nums">{o.count}</span>}
          </button>
        ))}
      </div>
    </>
  );
}
