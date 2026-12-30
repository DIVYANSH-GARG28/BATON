import { useMutation, useQuery } from "@tanstack/react-query";
import { useState } from "react";
import { ApiError, apiFetch } from "../../api/client";
import { useAuth } from "../../app/AuthContext";
import { ButtonLoader } from "../../design-system/Loaders";
import { StatusBadge } from "../../design-system/StatusBadge";

interface HandoverOut {
  id: string;
  battery_id: string;
  status: string;
  risk_level: string;
  risk_score: number;
}

export function HandoversPage() {
  const { organizationId, user } = useAuth();
  const [batteryId, setBatteryId] = useState("");
  const [holderType, setHolderType] = useState<"PERSON" | "STATION">("PERSON");
  const [holderId, setHolderId] = useState("");
  const [handover, setHandover] = useState<HandoverOut | null>(null);
  const [signalType, setSignalType] = useState("OTP_CONFIRMATION");
  const [error, setError] = useState<string | null>(null);

  const batteriesQuery = useQuery({
    queryKey: ["batteries", organizationId],
    queryFn: () =>
      apiFetch<Array<{ id: string; serial_number: string; qr_code: string }>>("/api/v1/batteries"),
    enabled: Boolean(organizationId),
  });

  const createMutation = useMutation({
    mutationFn: () =>
      apiFetch<HandoverOut>("/api/v1/handovers", {
        method: "POST",
        body: JSON.stringify({
          battery_id: batteryId,
          proposed_holder_type: holderType,
          proposed_holder_user_id: holderType === "PERSON" ? holderId : null,
          proposed_holder_station_id: holderType === "STATION" ? holderId : null,
          idempotency_key: `web-${crypto.randomUUID()}`,
        }),
      }),
    onSuccess: (data) => {
      setHandover(data);
      setError(null);
    },
    onError: (err) => setError(err instanceof ApiError ? err.message : "Failed to initiate handover"),
  });

  const ackMutation = useMutation({
    mutationFn: () =>
      apiFetch<HandoverOut>(`/api/v1/handovers/${handover?.id}/acknowledge`, {
        method: "POST",
        body: JSON.stringify({}),
      }),
    onSuccess: (data) => {
      setHandover(data);
      setError(null);
    },
    onError: (err) => setError(err instanceof ApiError ? err.message : "Acknowledgement failed"),
  });

  const signalMutation = useMutation({
    mutationFn: () =>
      apiFetch(`/api/v1/handovers/${handover?.id}/signals`, {
        method: "POST",
        body: JSON.stringify({ signal_type: signalType, result: "PASS" }),
      }),
    onSuccess: () => setError(null),
    onError: (err) => setError(err instanceof ApiError ? err.message : "Signal failed"),
  });

  const acceptMutation = useMutation({
    mutationFn: () =>
      apiFetch<HandoverOut>(`/api/v1/handovers/${handover?.id}/accept`, { method: "POST" }),
    onSuccess: (data) => {
      setHandover(data);
      setError(null);
    },
    onError: (err) => setError(err instanceof ApiError ? err.message : "Acceptance failed"),
  });

  const refuseMutation = useMutation({
    mutationFn: () =>
      apiFetch<HandoverOut>(`/api/v1/handovers/${handover?.id}/refuse`, { method: "POST" }),
    onSuccess: (data) => {
      setHandover(data);
      setError(null);
    },
    onError: (err) => setError(err instanceof ApiError ? err.message : "Refusal failed"),
  });

  return (
    <div className="space-y-6">
      <div>
        <h1 className="text-xl font-semibold text-[#17242B]">Handover Workflow</h1>
        <p className="text-sm text-[#627179]">
          Initiate transfers, collect explicit sender/receiver acknowledgements, and complete risk-based verification.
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
          createMutation.mutate();
        }}
        className="bg-white border border-slate-200 rounded p-4 space-y-4"
      >
        <div className="grid grid-cols-1 sm:grid-cols-3 gap-3">
          <div>
            <label className="block text-xs font-medium text-[#627179] mb-1">Battery</label>
            <select
              required
              value={batteryId}
              onChange={(e) => setBatteryId(e.target.value)}
              className="w-full rounded border border-slate-300 px-3 py-2 text-sm font-mono"
            >
              <option value="">Select a battery...</option>
              {(batteriesQuery.data ?? []).map((b) => (
                <option key={b.id} value={b.id}>
                  {b.serial_number} ({b.qr_code})
                </option>
              ))}
            </select>
          </div>
          <div>
            <label className="block text-xs font-medium text-[#627179] mb-1">Destination Type</label>
            <select
              value={holderType}
              onChange={(e) => setHolderType(e.target.value as "PERSON" | "STATION")}
              className="w-full rounded border border-slate-300 px-3 py-2 text-sm"
            >
              <option value="PERSON">PERSON</option>
              <option value="STATION">STATION</option>
            </select>
          </div>
          <div>
            <label className="block text-xs font-medium text-[#627179] mb-1">
              Destination Holder UUID{" "}
              {holderType === "PERSON" && user && (
                <button
                  type="button"
                  onClick={() => setHolderId(user.id)}
                  className="text-[#0E9F8A] underline ml-1"
                >
                  (Use my ID)
                </button>
              )}
            </label>
            <input
              required
              value={holderId}
              onChange={(e) => setHolderId(e.target.value)}
              placeholder="User or Station UUID"
              className="w-full rounded border border-slate-300 px-3 py-2 text-sm font-mono"
            />
          </div>
        </div>
        <button
          type="submit"
          disabled={createMutation.isPending}
          className="rounded bg-[#0E9F8A] hover:bg-[#08796C] text-white py-2.5 px-4 text-sm font-medium disabled:opacity-50"
        >
          {createMutation.isPending ? <ButtonLoader label="Processing handover..." /> : "Initiate Handover"}
        </button>
      </form>

      {handover && (
        <div className="bg-white border border-slate-200 rounded p-4 space-y-4">
          <div className="flex items-center justify-between">
            <div className="font-mono text-xs text-[#627179]">Handover {handover.id}</div>
            <div className="flex items-center gap-2">
              <StatusBadge status={handover.risk_level} />
              <StatusBadge status={handover.status} />
            </div>
          </div>

          <div className="flex flex-wrap items-center gap-2">
            <select
              aria-label="Verification Signal Type"
              value={signalType}
              onChange={(e) => setSignalType(e.target.value)}
              className="rounded border border-slate-300 px-3 py-2 text-sm"
            >
              <option value="OTP_CONFIRMATION">OTP_CONFIRMATION</option>
              <option value="STATION_KIOSK_CHECK">STATION_KIOSK_CHECK</option>
              <option value="PHOTO_EVIDENCE">PHOTO_EVIDENCE</option>
            </select>
            <button
              type="button"
              onClick={() => signalMutation.mutate()}
              className="rounded border border-slate-300 px-3 py-2 text-sm font-medium"
            >
              Attach Signal
            </button>
          </div>

          <div className="flex flex-wrap gap-2">
            <button
              type="button"
              disabled={ackMutation.isPending}
              onClick={() => ackMutation.mutate()}
              className="rounded bg-[#17242B] text-white px-4 py-2 text-sm font-medium disabled:opacity-50"
            >
              {ackMutation.isPending ? <ButtonLoader label="Acknowledging..." /> : 'Acknowledge'}
            </button>
            <button
              type="button"
              disabled={acceptMutation.isPending}
              onClick={() => acceptMutation.mutate()}
              className="rounded bg-[#0E9F8A] text-white px-4 py-2 text-sm font-medium disabled:opacity-50"
            >
              {acceptMutation.isPending ? <ButtonLoader label="Accepting..." /> : 'Accept Handover'}
            </button>
            <button
              type="button"
              disabled={refuseMutation.isPending}
              onClick={() => refuseMutation.mutate()}
              className="rounded bg-[#C84646] text-white px-4 py-2 text-sm font-medium disabled:opacity-50"
            >
              {refuseMutation.isPending ? <ButtonLoader label="Refusing..." /> : 'Refuse'}
            </button>
          </div>
        </div>
      )}
    </div>
  );
}
