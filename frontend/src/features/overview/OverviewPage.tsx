import { useQuery } from "@tanstack/react-query";
import { Link } from "react-router-dom";
import { apiFetch } from "../../api/client";
import { useAuth } from "../../app/AuthContext";
import { StatusBadge } from "../../design-system/StatusBadge";

export function OverviewPage() {
  const { organizationId } = useAuth();

  const batteriesQuery = useQuery({
    queryKey: ["batteries", organizationId],
    queryFn: () => apiFetch<Array<{ id: string; serial_number: string; lifecycle_status: string }>>("/api/v1/batteries"),
    enabled: Boolean(organizationId),
  });

  const incidentsQuery = useQuery({
    queryKey: ["incidents", organizationId],
    queryFn: () => apiFetch<Array<{ id: string; incident_type: string; severity: string; status: string }>>("/api/v1/incidents"),
    enabled: Boolean(organizationId),
  });

  const gapsQuery = useQuery({
    queryKey: ["gaps", organizationId],
    queryFn: () => apiFetch<Array<{ id: string; gap_type: string; severity: string; status: string }>>("/api/v1/gaps"),
    enabled: Boolean(organizationId),
  });

  const batteries = batteriesQuery.data ?? [];
  const incidents = incidentsQuery.data ?? [];
  const gaps = gapsQuery.data ?? [];
  const openIncidents = incidents.filter((i) => i.status !== "RESOLVED" && i.status !== "CLOSED");
  const openGaps = gaps.filter((g) => g.status === "OPEN");

  return (
    <div className="space-y-6">
      <div>
        <h1 className="text-xl font-semibold text-[#17242B]">Operations Overview</h1>
        <p className="text-sm text-[#627179]">
          Live custody, incident, and gap status for the active organisation.
        </p>
      </div>

      <div className="grid grid-cols-1 sm:grid-cols-3 gap-4">
        <div className="bg-white border border-slate-200 rounded p-4">
          <div className="text-xs font-medium text-[#627179] uppercase">Registered Batteries</div>
          <div className="mt-1 text-2xl font-semibold font-mono">
            {batteriesQuery.isLoading ? "..." : batteries.length}
          </div>
          <Link to="/batteries" className="mt-2 inline-block text-xs text-[#0E9F8A] font-medium">
            View registry →
          </Link>
        </div>

        <div className="bg-white border border-slate-200 rounded p-4">
          <div className="text-xs font-medium text-[#627179] uppercase">Open Incidents</div>
          <div className="mt-1 text-2xl font-semibold font-mono">
            {incidentsQuery.isLoading ? "..." : openIncidents.length}
          </div>
          <Link to="/incidents" className="mt-2 inline-block text-xs text-[#0E9F8A] font-medium">
            Manage incidents →
          </Link>
        </div>

        <div className="bg-white border border-slate-200 rounded p-4">
          <div className="text-xs font-medium text-[#627179] uppercase">Open Custody Gaps</div>
          <div className="mt-1 text-2xl font-semibold font-mono">
            {gapsQuery.isLoading ? "..." : openGaps.length}
          </div>
          <Link to="/investigation" className="mt-2 inline-block text-xs text-[#0E9F8A] font-medium">
            Investigate gaps →
          </Link>
        </div>
      </div>

      <div className="bg-white border border-slate-200 rounded p-4">
        <h2 className="text-sm font-semibold text-[#17242B] mb-3">Open Custody Gaps</h2>
        {openGaps.length === 0 ? (
          <p className="text-sm text-[#627179]">No open custody gaps detected for this organisation.</p>
        ) : (
          <ul className="divide-y divide-slate-100">
            {openGaps.slice(0, 5).map((g) => (
              <li key={g.id} className="py-2.5 flex items-center justify-between gap-2 text-sm">
                <span className="font-mono text-xs">{g.gap_type}</span>
                <div className="flex items-center gap-2">
                  <StatusBadge status={g.severity} />
                  <StatusBadge status={g.status} />
                </div>
              </li>
            ))}
          </ul>
        )}
      </div>
    </div>
  );
}
