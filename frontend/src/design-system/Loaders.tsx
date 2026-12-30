import { BatteryCharging, Loader2 } from "lucide-react";

export function ButtonLoader({ label }: { label: string }) {
  return (
    <span className="inline-flex items-center justify-center gap-2" role="status" aria-live="polite">
      <Loader2 className="h-4 w-4 animate-spin motion-reduce:animate-none" aria-hidden="true" />
      <span>{label}</span>
    </span>
  );
}

export function InlineLoader({ label = "Loading..." }: { label?: string }) {
  return (
    <div
      className="inline-flex items-center gap-2 text-sm text-[#627179]"
      role="status"
      aria-live="polite"
    >
      <Loader2
        className="h-4 w-4 animate-spin motion-reduce:animate-none text-[#0E9F8A]"
        aria-hidden="true"
      />
      <span>{label}</span>
    </div>
  );
}

export function FullPageLoader({ label = "Loading BATON 2.0..." }: { label?: string }) {
  return (
    <div
      className="min-h-screen flex flex-col items-center justify-center bg-[#F5F7F5] text-[#17242B] p-6"
      role="status"
      aria-live="polite"
    >
      <div className="h-12 w-12 rounded-lg bg-[#17242B] text-[#0E9F8A] flex items-center justify-center mb-3 animate-pulse motion-reduce:animate-none">
        <BatteryCharging className="h-6 w-6" aria-hidden="true" />
      </div>
      <div className="text-sm font-medium">{label}</div>
    </div>
  );
}

export function PageSkeleton({ rows = 4 }: { rows?: number }) {
  return (
    <div className="space-y-3 p-4" role="status" aria-label="Loading content">
      {Array.from({ length: rows }).map((_, i) => (
        <div
          key={i}
          className="h-10 rounded bg-slate-200/70 animate-pulse motion-reduce:animate-none"
        />
      ))}
    </div>
  );
}

export function LoadingOverlay({ label = "Processing..." }: { label?: string }) {
  return (
    <div
      className="fixed inset-0 bg-[#17242B]/30 flex items-center justify-center z-50"
      role="status"
      aria-live="polite"
    >
      <div className="bg-white rounded-lg border border-slate-200 px-5 py-3 shadow-sm">
        <InlineLoader label={label} />
      </div>
    </div>
  );
}
