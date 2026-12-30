import { useQuery } from "@tanstack/react-query";
import { useParams } from "react-router-dom";
import { apiFetch } from "../../api/client";
import { StatusBadge } from "../../design-system/StatusBadge";

interface BatteryDetail {
  id: string;
  organization_id: string;
  serial_number: string;
  qr_code: string;
  battery_type: string;
  lifecycle_status: string;
  version: number;
  current_custody: {
    id: string;
    holder_type: string;
    holder_user_id: string | null;
    holder_station_id: string | null;
    accountable_org_id: string;
    fleet_id: string | null;
    vehicle_id: string | null;
    started_at: string;
  } | null;
}

export function BatteryDetailPage() {
  const { id } = useParams<{ id: string }>();

  const detailQuery = useQuery({
    queryKey: ["battery", id],
    queryFn: () => apiFetch<BatteryDetail>(`/api/v1/batteries/${id}`),
    enabled: Boolean(id),
  });

  const historyQuery = useQuery({
    queryKey: ["battery-history", id],
    queryFn: () =>
      apiFetch<{ events: Array<{ id: string; event_type: string; created_at: string }> }>(
        `/api/v1/batteries/${id}/custody-history`
      ),
    enabled: Boolean(id),
  });

  if (detailQuery.isLoading) return <div className="text-sm text-[#627179]">Loading battery...</div>;
  if (!detailQuery.data) return <div className="text-sm text-[#C84646]">Battery not found.</div>;

  const b = detailQuery.data;
  const c = b.current_custody;

  return (
    <div className="space-y-6">
      <div className="flex items-center justify-between">
        <div>
          <h1 className="text-xl font-semibold font-mono">{b.serial_number}</h1>
          <p className="text-xs text-[#627179] font-mono">QR: {b.qr_code} • Owner Org: {b.organization_id}</p>
        </div>
        <StatusBadge status={b.lifecycle_status} />
      </div>

      <div className="bg-white border border-slate-200 rounded p-4 space-y-2">
        <h2 className="text-sm font-semibold">Current Recorded Custody</h2>
        {c ? (
          <div className="grid grid-cols-1 sm:grid-cols-2 gap-3 text-sm">
            <div>
              <span className="text-xs text-[#627179] block">Physical Holder Type</span>
              <span className="font-mono font-medium">{c.holder_type}</span>
            </div>
            <div>
              <span className="text-xs text-[#627179] block">Holder ID</span>
              <span className="font-mono text-xs">{c.holder_user_id ?? c.holder_station_id}</span>
            </div>
            <div>
              <span className="text-xs text-[#627179] block">Accountable Organisation</span>
              <span className="font-mono text-xs">{c.accountable_org_id}</span>
            </div>
            <div>
              <span className="text-xs text-[#627179] block">Fleet / Vehicle Context</span>
              <span className="font-mono text-xs">{c.vehicle_id ?? "None"}</span>
            </div>
          </div>
        ) : (
          <p className="text-sm text-[#627179]">No active custody record assigned.</p>
        )}
      </div>

      <div className="bg-white border border-slate-200 rounded p-4">
        <h2 className="text-sm font-semibold mb-3">Append-Only Custody Events</h2>
        {(historyQuery.data?.events ?? []).length === 0 ? (
          <p className="text-sm text-[#627179]">No custody events recorded.</p>
        ) : (
          <ul className="divide-y divide-slate-100 text-sm">
            {(historyQuery.data?.events ?? []).map((ev) => (
              <li key={ev.id} className="py-2 flex justify-between">
                <span className="font-mono text-xs font-medium">{ev.event_type}</span>
                <span className="font-mono text-xs text-[#627179]">{ev.created_at}</span>
              </li>
            ))}
          </ul>
        )}
      </div>
    </div>
  );
}
