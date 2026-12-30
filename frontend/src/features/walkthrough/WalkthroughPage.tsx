import { useState } from "react";
import { Link } from "react-router-dom";
import { apiFetch } from "../../api/client";
import { StatusBadge } from "../../design-system/StatusBadge";

const STEPS = [
  {
    step: "1. Battery Registration",
    route: "/batteries",
    detail:
      "Register each battery with an organisation-unique serial number and QR code. QR codes identify units; they never prove physical possession.",
  },
  {
    step: "2. Atomic Custody & Handover",
    route: "/handovers",
    detail:
      "Either sender or receiver initiates a handover. PostgreSQL locks the battery row (SELECT FOR UPDATE), requires independent dual-party acknowledgements, and evaluates deterministic risk (LOW / MEDIUM / HIGH / CRITICAL).",
  },
  {
    step: "3. Incidents & SHA-256 Evidence",
    route: "/incidents",
    detail:
      "Log missing or damaged battery incidents and attach evidence. Files are SHA-256 checksummed server-side and never treated as proof of possession alone.",
  },
  {
    step: "4. Physical Reconciliation",
    route: "/reconciliation",
    detail:
      "Station operators record physical observations. Mismatches open an incident and RECONCILIATION_GAP without silently overwriting recorded custody.",
  },
  {
    step: "5. Gap Intelligence & Bounded AI",
    route: "/investigation",
    detail:
      "Deterministic rules detect ACKNOWLEDGMENT, IDENTITY, CONDITION, and RECONCILIATION gaps. AI investigations separate Verified Facts from Inferences and require independent human approval.",
  },
  {
    step: "6. Offline Queue & Kiosk Mode",
    route: "/kiosk",
    detail:
      "Field actions queue in IndexedDB (QUEUED → SYNCING → ACCEPTED / CONFLICT) without mutating custody offline. Shared stations use high-contrast Kiosk Mode.",
  },
];

export function WalkthroughPage() {
  const [health, setHealth] = useState<{ status: string; database: string } | null>(null);
  const [checking, setChecking] = useState(false);

  const checkHealth = async () => {
    setChecking(true);
    try {
      const res = await apiFetch<{ status: string; database: string }>("/health", {}, false);
      setHealth(res);
    } catch {
      setHealth({ status: "degraded", database: "unavailable" });
    } finally {
      setChecking(false);
    }
  };

  return (
    <div className="space-y-6">
      <div className="flex flex-col sm:flex-row sm:items-center justify-between gap-3">
        <div>
          <h1 className="text-xl font-semibold text-[#17242B]">How BATON 2.0 Works</h1>
          <p className="text-sm text-[#627179]">
            End-to-end data flow from battery registration to custody accountability and human-gated investigation.
          </p>
        </div>
        <button
          type="button"
          onClick={checkHealth}
          disabled={checking}
          className="rounded bg-[#0E9F8A] hover:bg-[#08796C] text-white px-4 py-2 text-sm font-medium disabled:opacity-50"
        >
          {checking ? "Checking..." : "Verify Live Backend (/health)"}
        </button>
      </div>

      {health && (
        <div className="bg-white border border-slate-200 rounded p-4 flex items-center justify-between text-sm">
          <span className="font-mono text-xs">
            Backend: {health.status} • PostgreSQL: {health.database}
          </span>
          <StatusBadge status={health.status === "ok" ? "ACTIVE" : "CRITICAL"} />
        </div>
      )}

      <div className="grid grid-cols-1 md:grid-cols-2 gap-4">
        {STEPS.map((s) => (
          <div key={s.step} className="bg-white border border-slate-200 rounded p-4 flex flex-col justify-between gap-3">
            <div>
              <h2 className="text-sm font-semibold text-[#17242B]">{s.step}</h2>
              <p className="mt-1 text-xs text-[#627179] leading-relaxed">{s.detail}</p>
            </div>
            <Link to={s.route} className="text-xs font-medium text-[#0E9F8A] hover:underline">
              Open {s.route} →
            </Link>
          </div>
        ))}
      </div>
    </div>
  );
}
