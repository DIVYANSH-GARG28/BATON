import { useMutation, useQuery, useQueryClient } from "@tanstack/react-query";
import { useState } from "react";
import { ApiError, apiFetch } from "../../api/client";
import { useAuth } from "../../app/AuthContext";
import { StatusBadge } from "../../design-system/StatusBadge";
import { ButtonLoader } from "../../design-system/Loaders";

interface GapItem {
  id: string;
  battery_id: string;
  gap_type: string;
  severity: string;
  status: string;
  detection_reason: string;
}

interface AgentRunResult {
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

export function InvestigationPage() {
  const { organizationId } = useAuth();
  const qc = useQueryClient();
  const [incidentId, setIncidentId] = useState("");
  const [runResult, setRunResult] = useState<AgentRunResult | null>(null);
  const [approvalStatus, setApprovalStatus] = useState<string | null>(null);
  const [detectMsg, setDetectMsg] = useState<string | null>(null);
  const [error, setError] = useState<string | null>(null);

  const incidentsQuery = useQuery({
    queryKey: ["incidents", organizationId],
    queryFn: () =>
      apiFetch<Array<{ id: string; incident_type: string; severity: string; status: string }>>(
        "/api/v1/incidents"
      ),
    enabled: Boolean(organizationId),
  });

  const approvalsQuery = useQuery({
    queryKey: ["approvals", organizationId],
    queryFn: () =>
      apiFetch<
        Array<{
          id: string;
          incident_id: string | null;
          action_type: string;
          payload_json: Record<string, unknown>;
          status: string;
          created_at: string;
        }>
      >("/api/v1/investigations/approvals"),
    enabled: Boolean(organizationId),
  });

  const gapsQuery = useQuery({
    queryKey: ["gaps", organizationId],
    queryFn: () => apiFetch<GapItem[]>("/api/v1/gaps"),
    enabled: Boolean(organizationId),
  });

  const detectMutation = useMutation({
    mutationFn: () => apiFetch<GapItem[]>("/api/v1/gaps/detect", { method: "POST" }),
    onSuccess: (data) => {
      setError(null);
      setDetectMsg(`Gap detection completed: ${data.length} new gap(s) detected.`);
      qc.invalidateQueries({ queryKey: ["gaps", organizationId] });
    },
    onError: (err) => setError(err instanceof ApiError ? err.message : "Gap detection failed"),
  });

  const aiRunMutation = useMutation({
    mutationFn: () =>
      apiFetch<AgentRunResult>(`/api/v1/investigations/incidents/${incidentId}/run`, {
        method: "POST",
      }),
    onSuccess: (data) => {
      setRunResult(data);
      setError(null);
    },
    onError: (err) => setError(err instanceof ApiError ? err.message : "AI investigation failed"),
  });

  const approvalMutation = useMutation({
    mutationFn: (vars: {
      id: string;
      decision: "APPROVED" | "REJECTED";
      action_type: string;
      payload_json: Record<string, unknown>;
    }) =>
      apiFetch<{ id: string; status: string }>(`/api/v1/investigations/approvals/${vars.id}/review`, {
        method: "POST",
        body: JSON.stringify({
          decision: vars.decision,
          expected_action_type: vars.action_type,
          expected_payload: vars.payload_json,
        }),
      }),
    onSuccess: (data) => {
      setApprovalStatus(`Approval ${data.id}: ${data.status}`);
      setError(null);
      qc.invalidateQueries({ queryKey: ["approvals", organizationId] });
    },
    onError: (err) => setError(err instanceof ApiError ? err.message : "Approval review failed"),
  });

  return (
    <div className="space-y-6">
      <div className="flex items-center justify-between">
        <div>
          <h1 className="text-xl font-semibold text-[#17242B]">Custody Gap &amp; AI Investigation</h1>
          <p className="text-sm text-[#627179]">
            Deterministic gap intelligence and bounded AI investigation. Verified facts are separated from AI inferences.
          </p>
        </div>
        <button
          type="button"
          disabled={detectMutation.isPending}
          onClick={() => detectMutation.mutate()}
          className="rounded bg-[#0E9F8A] hover:bg-[#08796C] text-white px-4 py-2 text-sm font-medium disabled:opacity-50"
        >
          {detectMutation.isPending ? <ButtonLoader label="Detecting..." /> : "Run Gap Detection"}
        </button>
      </div>

      {detectMsg && (
        <div className="rounded border border-[#0E9F8A]/30 bg-[#0E9F8A]/10 px-3 py-2 text-sm text-[#08796C]">
          {detectMsg}
        </div>
      )}

      {error && (
        <div role="alert" className="rounded border border-[#C84646]/30 bg-[#C84646]/10 px-3 py-2 text-sm text-[#C84646]">
          {error}
        </div>
      )}

      {/* AI Investigation Trigger */}
      <div className="bg-white border border-slate-200 rounded p-4 space-y-4">
        <h2 className="text-sm font-semibold">Agentic AI Investigation</h2>
        <div className="flex flex-col sm:flex-row gap-3">
          <select
            aria-label="Select Incident for AI Investigation"
            value={incidentId}
            onChange={(e) => setIncidentId(e.target.value)}
            className="flex-1 rounded border border-slate-300 px-3 py-2 text-sm"
          >
            <option value="">
              {incidentsQuery.isLoading ? "Loading incidents..." : "Select an incident..."}
            </option>
            {(incidentsQuery.data ?? []).map((inc) => (
              <option key={inc.id} value={inc.id}>
                {inc.incident_type} • {inc.severity} • {inc.status} ({inc.id.slice(0, 8)})
              </option>
            ))}
          </select>
          <button
            type="button"
            disabled={!incidentId || aiRunMutation.isPending}
            onClick={() => aiRunMutation.mutate()}
            className="rounded bg-[#17242B] text-white px-4 py-2 text-sm font-medium disabled:opacity-50"
          >
            {aiRunMutation.isPending ? "Running..." : "Trigger AI Investigation"}
          </button>
        </div>

        {runResult && (
          <div className="border-t border-slate-200 pt-4 space-y-3 text-sm">
            <div className="flex items-center justify-between">
              <span className="font-mono text-xs text-[#627179]">Run: {runResult.run_id}</span>
              <StatusBadge status={runResult.status} />
            </div>
            {runResult.error && <p className="text-xs text-[#C84646]">{runResult.error}</p>}
            {runResult.findings && (
              <div className="grid grid-cols-1 md:grid-cols-2 gap-3 text-xs">
                <div className="p-3 rounded bg-slate-50 border border-slate-200">
                  <div className="font-semibold mb-1">Verified Facts</div>
                  <ul className="list-disc pl-4 space-y-0.5">
                    {runResult.findings.verified_facts.map((f, i) => <li key={i}>{f}</li>)}
                  </ul>
                </div>
                <div className="p-3 rounded bg-slate-50 border border-slate-200">
                  <div className="font-semibold mb-1">Participant Claims</div>
                  <ul className="list-disc pl-4 space-y-0.5">
                    {runResult.findings.participant_claims.map((c, i) => <li key={i}>{c}</li>)}
                  </ul>
                </div>
                <div className="p-3 rounded bg-slate-50 border border-slate-200">
                  <div className="font-semibold mb-1">Available Evidence</div>
                  <ul className="list-disc pl-4 space-y-0.5">
                    {runResult.findings.available_evidence.map((e, i) => <li key={i}>{e}</li>)}
                  </ul>
                </div>
                <div className="p-3 rounded bg-slate-50 border border-slate-200">
                  <div className="font-semibold mb-1">Missing Evidence</div>
                  <ul className="list-disc pl-4 space-y-0.5">
                    {runResult.findings.missing_evidence.map((m, i) => <li key={i}>{m}</li>)}
                  </ul>
                </div>
                <div className="p-3 rounded bg-amber-50 border border-amber-200">
                  <div className="font-semibold mb-1">AI Inferences (Unverified)</div>
                  <ul className="list-disc pl-4 space-y-0.5">
                    {runResult.findings.inferences.map((inf, i) => <li key={i}>{inf}</li>)}
                  </ul>
                </div>
                <div className="p-3 rounded bg-slate-50 border border-slate-200">
                  <div className="font-semibold mb-1">Recommended Next Steps</div>
                  <ul className="list-disc pl-4 space-y-0.5">
                    {runResult.findings.recommended_next_steps.map((s, i) => <li key={i}>{s}</li>)}
                  </ul>
                </div>
                <div className="md:col-span-2 font-mono text-[11px] text-[#627179]">
                  Source Record IDs: {runResult.findings.source_record_ids.join(", ") || "None"}
                </div>
              </div>
            )}
          </div>
        )}
      </div>

      {/* Human Approval Review */}
      <div className="bg-white border border-slate-200 rounded p-4 space-y-3">
        <h2 className="text-sm font-semibold">Human Approval Gate</h2>
        {approvalStatus && <p className="text-xs font-mono text-[#08796C]">{approvalStatus}</p>}
        {(approvalsQuery.data ?? []).length === 0 ? (
          <p className="text-xs text-[#627179]">No approval requests pending.</p>
        ) : (
          <div className="divide-y divide-slate-100">
            {(approvalsQuery.data ?? []).map((req) => (
              <div key={req.id} className="py-3 flex flex-col sm:flex-row sm:items-center justify-between gap-2">
                <div>
                  <div className="font-mono text-xs font-semibold">{req.action_type}</div>
                  <div className="text-[11px] text-[#627179] font-mono">
                    Status: {req.status} • ID: {req.id.slice(0, 8)}
                  </div>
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
                      className="rounded bg-[#0E9F8A] text-white px-3 py-1.5 text-xs font-medium disabled:opacity-50"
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
                      className="rounded bg-[#C84646] text-white px-3 py-1.5 text-xs font-medium disabled:opacity-50"
                    >
                      {approvalMutation.isPending ? <ButtonLoader label="Rejecting..." /> : "Reject"}
                    </button>
                  </div>
                )}
              </div>
            ))}
          </div>
        )}
      </div>

      {/* Open Gaps */}
      <div className="bg-white border border-slate-200 rounded divide-y divide-slate-100">
        {(gapsQuery.data ?? []).length === 0 ? (
          <div className="p-6 text-sm text-[#627179]">No custody gaps recorded.</div>
        ) : (
          (gapsQuery.data ?? []).map((g) => (
            <div key={g.id} className="p-4 flex flex-col sm:flex-row sm:items-center justify-between gap-2">
              <div>
                <div className="font-mono text-sm font-medium">{g.gap_type}</div>
                <div className="text-xs text-[#627179]">{g.detection_reason}</div>
              </div>
              <div className="flex items-center gap-2">
                <StatusBadge status={g.severity} />
                <StatusBadge status={g.status} />
              </div>
            </div>
          ))
        )}
      </div>
    </div>
  );
}
