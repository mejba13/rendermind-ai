"use client";

import { useState } from "react";

export function CancelButton({ onCancel }: { onCancel: () => Promise<void> }) {
  const [asking, setAsking] = useState(false);
  const [busy, setBusy] = useState(false);

  if (!asking) {
    return (
      <button className="button -ml-4 text-soft lg:ml-0 hover:bg-raised hover:text-text" onClick={() => setAsking(true)}>
        Cancel production
      </button>
    );
  }
  return (
    <div role="group" aria-label="Confirm cancel" className="flex flex-wrap items-center gap-2">
      <span className="text-sm text-soft">Stop now? Your storyboard and finished scenes are kept.</span>
      <button
        className="button border border-rose/60 text-rose hover:bg-rose/10"
        disabled={busy}
        onClick={async () => {
          setBusy(true);
          await onCancel();
          setBusy(false);
          setAsking(false);
        }}
      >
        {busy ? "Stopping…" : "Yes, cancel"}
      </button>
      <button autoFocus className="button-quiet" onClick={() => setAsking(false)}>
        Keep going
      </button>
    </div>
  );
}
