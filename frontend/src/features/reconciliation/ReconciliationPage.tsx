import { useMutation, useQuery } from "@tanstack/react-query";
import { useState } from "react";
import { ApiError, apiFetch } from "../../api/client";
import { useAuth } from "../../app/AuthContext";
import { StatusBadge } from "../../design-system/StatusBadge";
import { ButtonLoader } from "../../design-system/Loaders";

interface ReconciliationResult {
  id: string;
  status: string;
  incident_id: string | null;
  gap_id: string | null;
}

export function ReconciliationPage() {
  const { organizationId } = useAuth();
  const [stationId, setStationId] = useState("");
  const [batteryId, setBatteryId] = useState("");
  const [condition, setCondition] = useState("GOOD");
  const [result, setResult] = useState<ReconciliationResult | null>(null);
  const [error, setError] = useState<string | null>(null);

  const batteriesQuery = useQuery({
    queryKey: ["batteries", organizationId],
    queryFn: () =>
      apiFetch<Array<{ id: string; serial_number: string; qr_code: string }>>("/api/v1/batteries"),
    enabled: Boolean(organizationId),
  });

  const stationsQuery = useQuery({
    queryKey: ["stations", organizationId],
    queryFn: () =>
      apiFetch<Array<{ id: string; code: string; name: string; city: string | null }>>(
        "/api/v1/stations"
      ),
    enabled: Boolean(organizationId),
  });

  const submitMutation = useMutation({
    mutationFn: () =>
      apiFetch<ReconciliationResult>("/api/v1/reconciliations", {
        method: "POST",
        body: JSON.stringify({
          station_id: stationId,
          battery_id: batteryId,
          observed_condition: condition,
        }),
      }),
    onSuccess: (data) => {
      setResult(data);
      setError(null);
    },
    onError: (err) => setError(err instanceof ApiError ? err.message : "Reconciliation failed"),
  });

  return (
    <div className="space-y-6">
      <div>
        <h1 className="text-xl font-semibold text-[#17242B]">Physical Reconciliation</h1>
        <p className="text-sm text-[#627179]">
          Record physical station observations. Mismatches trigger incidents and custody gaps without silently altering custody.
        </p>
      </div>

      {error && (
        <div role="alert" className="rounded border border-[#C84646]/30 bg-[#C84646]/10 px-3 py-2 text-sm text-[#C84646]">
          {error}
        </div>
      )}

      <form
        onSubmit={(e) => {
          e.preventDefault();
          submitMutation.mutate();
        }}
        className="bg-white border border-slate-200 rounded p-4 grid grid-cols-1 sm:grid-cols-4 gap-3 items-end"
      >
        <div>
          <label className="block text-xs font-medium text-[#627179] mb-1">Station</label>
          <select
            required
            aria-label="Station"
            value={stationId}
            onChange={(e) => setStationId(e.target.value)}
            className="w-full rounded border border-slate-300 px-3 py-2 text-sm"
          >
            <option value="">
              {stationsQuery.isLoading ? "Loading stations..." : "Select station..."}
            </option>
            {(stationsQuery.data ?? []).map((s) => (
              <option key={s.id} value={s.id}>
                {s.name} ({s.code}){s.city ? ` • ${s.city}` : ""}
              </option>
            ))}
          </select>
        </div>
        <div>
          <label className="block text-xs font-medium text-[#627179] mb-1">Battery</label>
          <select
            required
            value={batteryId}
            onChange={(e) => setBatteryId(e.target.value)}
            className="w-full rounded border border-slate-300 px-3 py-2 text-sm font-mono"
          >
            <option value="">Select battery...</option>
            {(batteriesQuery.data ?? []).map((b) => (
              <option key={b.id} value={b.id}>
                {b.serial_number} ({b.qr_code})
              </option>
            ))}
          </select>
        </div>
        <div>
          <label className="block text-xs font-medium text-[#627179] mb-1">Observed Condition</label>
          <select
            value={condition}
            onChange={(e) => setCondition(e.target.value)}
            className="w-full rounded border border-slate-300 px-3 py-2 text-sm"
          >
            <option value="GOOD">GOOD</option>
            <option value="DAMAGED">DAMAGED</option>
            <option value="MISSING">MISSING</option>
          </select>
        </div>
        <button
          type="submit"
          disabled={submitMutation.isPending}
          className="rounded bg-[#0E9F8A] hover:bg-[#08796C] text-white py-2 px-4 text-sm font-medium disabled:opacity-50"
        >
          {submitMutation.isPending ? <ButtonLoader label="Submitting..." /> : "Submit Observation"}
        </button>
      </form>

      {result && (
        <div className="bg-white border border-slate-200 rounded p-4 flex items-center justify-between">
          <div className="text-sm">
            <div className="font-mono text-xs text-[#627179]">Session {result.id}</div>
            {result.gap_id && (
              <div className="text-xs text-[#C84646] mt-1 font-mono">
                Gap Created: {result.gap_id}
              </div>
            )}
          </div>
          <StatusBadge status={result.status} />
        </div>
      )}
    </div>
  );
}
