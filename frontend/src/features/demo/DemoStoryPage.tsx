import { useMutation, useQuery, useQueryClient } from "@tanstack/react-query";
import { AlertTriangle, CheckCircle2, RotateCcw, ShieldCheck } from "lucide-react";
import { useState } from "react";
import { Link } from "react-router-dom";
import { ApiError, apiFetch } from "../../api/client";
import { useAuth } from "../../app/AuthContext";
import { ButtonLoader, PageSkeleton } from "../../design-system/Loaders";
import { StatusBadge } from "../../design-system/StatusBadge";

interface DemoSummary {
  scenario: {
    title: string;
    organization_id: string;
    battery_id: string;
    battery_serial: string;
    expected_station: string;
    observed_station: string;
    incident_id: string;
    gap_id: string;
    approval_id: string;
  };
}

interface BatteryDetail {
  id: string;
  serial_number: string;
  qr_code: string;
  battery_type: string;
  lifecycle_status: string;
  version: number;
}

interface CustodyEventItem {
  id: string;
  event_type: string;
  to_holder_type: string | null;
  created_at: string;
}

interface GapItem {
  id: string;
  battery_id: string;
  gap_type: string;
  severity: string;
  status: string;
  detection_reason: string;
  detected_at: string;
}

interface IncidentItem {
  id: string;
  incident_type: string;
  severity: string;
  status: string;
  description: string | null;
  resolution: string | null;
}

interface ApprovalItem {
  id: string;
  action_type: string;
  status: string;
  payload_json: Record<string, unknown>;
}

interface AiRunResult {
  run_id: string;
  status: string;
  error?: string;
  findings?: {
    verified_facts: string[];
    participant_claims: string[];
    available_evidence: string[];
    missing_evidence: string[];
    inferences: string[];
    recommended_next_steps: string[];
    source_record_ids: string[];
  };
}

export function DemoStoryPage() {
  const { organizationId } = useAuth();
  const qc = useQueryClient();
  const [actionMsg, setActionMsg] = useState<string | null>(null);
  const [errorMsg, setErrorMsg] = useState<string | null>(null);
  const [aiResult, setAiResult] = useState<AiRunResult | null>(null);

  const summaryQuery = useQuery({
    queryKey: ["demo-summary"],
    queryFn: () => apiFetch<DemoSummary>("/api/v1/demo/summary"),
  });

  const scenario = summaryQuery.data?.scenario;

  const batteryQuery = useQuery({
    queryKey: ["demo-battery", scenario?.battery_id],
    queryFn: () => apiFetch<BatteryDetail>(`/api/v1/batteries/${scenario!.battery_id}`),
    enabled: Boolean(scenario?.battery_id && organizationId),
  });

  const historyQuery = useQuery({
    queryKey: ["demo-history", scenario?.battery_id],
    queryFn: async () => {
      const res = await apiFetch<{ events: CustodyEventItem[] }>(
        `/api/v1/batteries/${scenario!.battery_id}/custody-history`
      );
      return res.events ?? [];
    },
    enabled: Boolean(scenario?.battery_id && organizationId),
  });

  const gapsQuery = useQuery({
    queryKey: ["gaps", organizationId],
    queryFn: () => apiFetch<GapItem[]>("/api/v1/gaps"),
    enabled: Boolean(organizationId),
  });

  const incidentsQuery = useQuery({
    queryKey: ["incidents", organizationId],
    queryFn: () => apiFetch<IncidentItem[]>("/api/v1/incidents"),
    enabled: Boolean(organizationId),
  });

  const approvalsQuery = useQuery({
    queryKey: ["approvals", organizationId],
    queryFn: () => apiFetch<ApprovalItem[]>("/api/v1/investigations/approvals"),
    enabled: Boolean(organizationId),
  });

  const detectMutation = useMutation({
    mutationFn: () => apiFetch<{ detected_count?: number; created_count?: number }>("/api/v1/gaps/detect", { method: "POST" }),
    onSuccess: (d) => {
      const count = d.detected_count ?? d.created_count ?? 0;
      setActionMsg(`Deterministic gap engine ran: ${count} active gap(s) verified.`);
      setErrorMsg(null);
      qc.invalidateQueries({ queryKey: ["gaps", organizationId] });
    },
    onError: (err) => setErrorMsg(err instanceof ApiError ? err.message : "Gap detection failed"),
  });

  const aiMutation = useMutation({
    mutationFn: () =>
      apiFetch<AiRunResult>(`/api/v1/investigations/incidents/${scenario!.incident_id}/run`, {
        method: "POST",
      }),
    onSuccess: (d) => {
      setAiResult(d);
      setErrorMsg(null);
      qc.invalidateQueries({ queryKey: ["approvals", organizationId] });
    },
    onError: (err) => setErrorMsg(err instanceof ApiError ? err.message : "AI investigation unavailable"),
  });

  const approvalMutation = useMutation({
    mutationFn: (vars: { id: string; decision: "APPROVED" | "REJECTED"; action_type: string; payload_json: Record<string, unknown> }) =>
      apiFetch<{ id: string; status: string }>(`/api/v1/investigations/approvals/${vars.id}/review`, {
        method: "POST",
        body: JSON.stringify({
          decision: vars.decision,
          expected_action_type: vars.action_type,
          expected_payload: vars.payload_json,
        }),
      }),
    onSuccess: (d) => {
      setActionMsg(`Approval ${d.status}: human decision recorded.`);
      setErrorMsg(null);
      qc.invalidateQueries({ queryKey: ["approvals", organizationId] });
    },
    onError: (err) => setErrorMsg(err instanceof ApiError ? err.message : "Approval review failed"),
  });

  const resetMutation = useMutation({
    mutationFn: () => apiFetch<DemoSummary>("/api/v1/demo/reset", { method: "POST" }),
    onSuccess: () => {
      setAiResult(null);
      setActionMsg("Demo scenario safely reset to initial state. Non-demo data untouched.");
      setErrorMsg(null);
      qc.invalidateQueries();
    },
    onError: (err) => setErrorMsg(err instanceof ApiError ? err.message : "Demo reset failed"),
  });

  if (summaryQuery.isLoading) {
    return <PageSkeleton rows={5} />;
  }

  const incident = (incidentsQuery.data ?? []).find((i) => i.id === scenario?.incident_id);
  const gap = (gapsQuery.data ?? []).find((g) => g.battery_id === scenario?.battery_id);

  return (
    <div className="min-h-screen bg-[#F5F7F5] text-[#17242B]">
      {/* Demo Control Center Header */}
      <header className="bg-[#17242B] text-white border-b border-slate-800 sticky top-0 z-10">
        <div className="max-w-5xl mx-auto px-4 py-3 flex flex-wrap items-center justify-between gap-3">
          <div className="flex items-center gap-2.5">
            <ShieldCheck className="h-5 w-5 text-[#0E9F8A]" />
            <span className="font-semibold text-sm">Where Did Battery BAT-MV-1003 Go?</span>
            <span className="rounded bg-[#F2B544]/20 text-[#F2B544] px-2 py-0.5 text-[11px] font-medium">
              DEMO DATA
            </span>
          </div>
          <div className="flex items-center gap-2">
            <button
              type="button"
              disabled={resetMutation.isPending}
              onClick={() => resetMutation.mutate()}
              className="inline-flex items-center gap-1.5 rounded border border-slate-600 bg-slate-800 hover:bg-slate-700 px-3 py-1.5 text-xs font-medium text-white disabled:opacity-50"
            >
              {resetMutation.isPending ? (
                <ButtonLoader label="Resetting..." />
              ) : (
                <>
                  <RotateCcw className="h-3.5 w-3.5" />
                  Reset Demo Scenario
                </>
              )}
            </button>
            <Link to="/demo" className="rounded border border-slate-600 px-3 py-1.5 text-xs text-slate-200 hover:text-white">
              Demo Home
            </Link>
            <Link to="/batteries" className="rounded bg-[#0E9F8A] hover:bg-[#08796C] px-3 py-1.5 text-xs font-medium text-white">
              Open Full App
            </Link>
          </div>
        </div>
      </header>

      <main className="max-w-5xl mx-auto px-4 py-6 space-y-6">
        {actionMsg && (
          <div className="rounded border border-[#0E9F8A]/30 bg-[#0E9F8A]/10 px-4 py-2.5 text-sm text-[#08796C]">
            {actionMsg}
          </div>
        )}
        {errorMsg && (
          <div role="alert" className="rounded border border-[#C84646]/30 bg-[#C84646]/10 px-4 py-2.5 text-sm text-[#C84646]">
            {errorMsg}
          </div>
        )}

        {/* Step 1: Battery Overview */}
        <section className="bg-white border border-slate-200 rounded-lg p-5 space-y-3">
          <div className="text-xs font-mono text-[#08796C]">STEP 1 — BATTERY OVERVIEW</div>
          <div className="flex flex-wrap items-center justify-between gap-2">
            <h2 className="text-lg font-semibold">
              {batteryQuery.data?.serial_number ?? "BAT-MV-1003"}
            </h2>
            <StatusBadge status={batteryQuery.data?.lifecycle_status ?? "ACTIVE"} />
          </div>
          <div className="grid grid-cols-1 sm:grid-cols-3 gap-3 text-xs">
            <div className="rounded bg-[#F5F7F5] p-3">
              <div className="text-[#627179]">Owner Organization</div>
              <div className="font-semibold mt-0.5">MetroVolt Energy [DEMO DATA]</div>
            </div>
            <div className="rounded bg-[#F5F7F5] p-3">
              <div className="text-[#627179]">Current Authoritative Custodian</div>
              <div className="font-semibold mt-0.5">{scenario?.expected_station}</div>
            </div>
            <div className="rounded bg-[#F5F7F5] p-3">
              <div className="text-[#627179]">Battery Type</div>
              <div className="font-semibold mt-0.5">{batteryQuery.data?.battery_type ?? "LFP-48V-30Ah"}</div>
            </div>
          </div>
          <p className="text-xs text-[#627179]">
            Ownership, accountable organization, and physical holder are tracked separately so partner operations never blur responsibility.
          </p>
        </section>

        {/* Step 2: Custody History */}
        <section className="bg-white border border-slate-200 rounded-lg p-5 space-y-3">
          <div className="text-xs font-mono text-[#08796C]">STEP 2 — CUSTODY HISTORY</div>
          <h2 className="text-base font-semibold">Authoritative Event Timeline</h2>
          {(historyQuery.data ?? []).length === 0 ? (
            <p className="text-xs text-[#627179]">Loading custody events...</p>
          ) : (
            <ul className="space-y-2 text-xs">
              {(historyQuery.data ?? []).map((ev) => (
                <li key={ev.id} className="flex items-center justify-between border-b border-slate-100 pb-2">
                  <span className="font-mono font-medium">{ev.event_type}</span>
                  <span className="text-[#627179]">
                    {new Date(ev.created_at).toLocaleString()}
                  </span>
                </li>
              ))}
            </ul>
          )}
        </section>

        {/* Step 3: Reconciliation */}
        <section className="bg-white border border-slate-200 rounded-lg p-5 space-y-3">
          <div className="text-xs font-mono text-[#08796C]">STEP 3 — RECONCILIATION</div>
          <div className="flex items-center gap-2 text-amber-700 font-semibold text-sm">
            <AlertTriangle className="h-4 w-4" />
            Physical Mismatch Detected (Custody NOT automatically altered)
          </div>
          <div className="grid grid-cols-1 sm:grid-cols-2 gap-3 text-xs">
            <div className="rounded border border-slate-200 p-3">
              <div className="text-[#627179]">Expected (Authoritative Custody)</div>
              <div className="font-semibold mt-0.5">{scenario?.expected_station}</div>
            </div>
            <div className="rounded border border-amber-300 bg-amber-50 p-3">
              <div className="text-amber-800">Observed (Physical Station Scan)</div>
              <div className="font-semibold mt-0.5 text-amber-900">{scenario?.observed_station}</div>
            </div>
          </div>
          <p className="text-xs text-[#627179]">
            BATON detected that the observed physical location does not match the authoritative custody record.
          </p>
        </section>

        {/* Step 4: Deterministic Gap Detection */}
        <section className="bg-white border border-slate-200 rounded-lg p-5 space-y-3">
          <div className="flex items-center justify-between">
            <div>
              <div className="text-xs font-mono text-[#08796C]">STEP 4 — CUSTODY GAP DETECTION</div>
              <h2 className="text-base font-semibold">Deterministic Rules Engine</h2>
            </div>
            <button
              type="button"
              disabled={detectMutation.isPending}
              onClick={() => detectMutation.mutate()}
              className="rounded bg-[#0E9F8A] hover:bg-[#08796C] text-white px-4 py-2 text-xs font-medium disabled:opacity-50"
            >
              {detectMutation.isPending ? <ButtonLoader label="Detecting..." /> : "Run Gap Detection"}
            </button>
          </div>
          {gap ? (
            <div className="rounded border border-slate-200 bg-[#F5F7F5] p-3 text-xs space-y-1">
              <div className="flex items-center justify-between">
                <span className="font-mono font-semibold">{gap.gap_type}</span>
                <StatusBadge status={gap.severity} />
              </div>
              <p className="text-[#17242B]">{gap.detection_reason}</p>
            </div>
          ) : (
            <p className="text-xs text-[#627179]">Click Run Gap Detection to evaluate recorded operational facts.</p>
          )}
          <p className="text-xs text-[#627179]">
            The rules engine identifies inconsistencies using recorded operational facts. It does not rely on an LLM to decide whether a custody gap exists.
          </p>
        </section>

        {/* Step 5 & 6: Incident & AI Investigation */}
        <section className="bg-white border border-slate-200 rounded-lg p-5 space-y-4">
          <div className="flex items-center justify-between">
            <div>
              <div className="text-xs font-mono text-[#08796C]">STEP 5 &amp; 6 — INCIDENT &amp; AI INVESTIGATION</div>
              <h2 className="text-base font-semibold">
                {incident?.incident_type ?? "RECONCILIATION_MISMATCH"} ({incident?.status ?? "OPEN"})
              </h2>
            </div>
            <button
              type="button"
              disabled={aiMutation.isPending || !scenario?.incident_id}
              onClick={() => aiMutation.mutate()}
              className="rounded bg-[#17242B] hover:bg-[#20323A] text-white px-4 py-2 text-xs font-medium disabled:opacity-50"
            >
              {aiMutation.isPending ? <ButtonLoader label="Investigating..." /> : "Run AI Investigation"}
            </button>
          </div>

          {aiResult && (
            <div className="rounded border border-slate-200 p-4 space-y-2 text-xs">
              <div className="flex items-center justify-between">
                <span className="font-mono">AI Run Status</span>
                <StatusBadge status={aiResult.status} />
              </div>
              {aiResult.error && (
                <p className="text-[#C84646]">
                  {aiResult.error} (Live LLM provider is not configured in this environment; persisted investigation records remain available.)
                </p>
              )}
              {aiResult.findings && (
                <div className="grid grid-cols-1 md:grid-cols-2 gap-2 pt-2">
                  <div className="bg-slate-50 p-2.5 rounded">
                    <div className="font-semibold">Verified Facts</div>
                    <ul className="list-disc pl-4">{aiResult.findings.verified_facts.map((f, i) => <li key={i}>{f}</li>)}</ul>
                  </div>
                  <div className="bg-amber-50 p-2.5 rounded">
                    <div className="font-semibold">AI Inferences (Unverified)</div>
                    <ul className="list-disc pl-4">{aiResult.findings.inferences.map((f, i) => <li key={i}>{f}</li>)}</ul>
                  </div>
                </div>
              )}
            </div>
          )}
        </section>

        {/* Step 7 & 8: Human Review & Final Outcome */}
        <section className="bg-white border border-slate-200 rounded-lg p-5 space-y-3">
          <div className="text-xs font-mono text-[#08796C]">STEP 7 &amp; 8 — HUMAN APPROVAL &amp; OUTCOME</div>
          <h2 className="text-base font-semibold">Authorized Human Decision Gate</h2>
          <p className="text-xs text-[#627179]">
            AI assists investigation. Authorized humans remain responsible for operational decisions.
          </p>
          {(approvalsQuery.data ?? []).map((req) => (
            <div key={req.id} className="rounded border border-slate-200 p-3 flex flex-wrap items-center justify-between gap-2 text-xs">
              <div>
                <div className="font-mono font-semibold">{req.action_type}</div>
                <div className="text-[#627179]">Status: {req.status}</div>
              </div>
              {req.status === "PENDING" && (
                <div className="flex gap-2">
                  <button
                    type="button"
                    disabled={approvalMutation.isPending}
                    onClick={() =>
                      approvalMutation.mutate({
                        id: req.id,
                        decision: "APPROVED",
                        action_type: req.action_type,
                        payload_json: req.payload_json,
                      })
                    }
                    className="rounded bg-[#0E9F8A] text-white px-3 py-1.5 font-medium disabled:opacity-50"
                  >
                    {approvalMutation.isPending ? <ButtonLoader label="Approving..." /> : "Approve"}
                  </button>
                  <button
                    type="button"
                    disabled={approvalMutation.isPending}
                    onClick={() =>
                      approvalMutation.mutate({
                        id: req.id,
                        decision: "REJECTED",
                        action_type: req.action_type,
                        payload_json: req.payload_json,
                      })
                    }
                    className="rounded bg-[#C84646] text-white px-3 py-1.5 font-medium disabled:opacity-50"
                  >
                    {approvalMutation.isPending ? <ButtonLoader label="Rejecting..." /> : "Reject"}
                  </button>
                </div>
              )}
            </div>
          ))}
          <div className="flex items-center gap-2 pt-2 text-xs font-medium text-[#17242B]">
            <CheckCircle2 className="h-4 w-4 text-[#0E9F8A]" />
            Current Incident Outcome: {incident?.status ?? "OPEN (Unresolved until authorized human action)"}
          </div>
        </section>
      </main>
    </div>
  );
}
