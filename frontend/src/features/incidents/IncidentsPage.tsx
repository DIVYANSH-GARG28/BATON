import { useMutation, useQuery, useQueryClient } from "@tanstack/react-query";
import { useState } from "react";
import { ApiError, apiFetch } from "../../api/client";
import { useAuth } from "../../app/AuthContext";
import { StatusBadge } from "../../design-system/StatusBadge";
import { ButtonLoader } from "../../design-system/Loaders";

interface IncidentItem {
  id: string;
  battery_id: string;
  incident_type: string;
  severity: string;
  status: string;
  detected_source: string;
  resolution: string | null;
}

interface EvidenceOut {
  id: string;
  file_name: string;
  content_type: string;
  size_bytes: number;
  checksum_sha256: string;
}

export function IncidentsPage() {
  const { organizationId } = useAuth();
  const qc = useQueryClient();
  const [batteryId, setBatteryId] = useState("");
  const [incidentType, setIncidentType] = useState("MISSING_BATTERY");
  const [severity, setSeverity] = useState("HIGH");
  const [evFileName, setEvFileName] = useState("");
  const [evContent, setEvContent] = useState("");
  const [evEntityId, setEvEntityId] = useState("");
  const [uploadedEv, setUploadedEv] = useState<EvidenceOut | null>(null);
  const [error, setError] = useState<string | null>(null);

  const incidentsQuery = useQuery({
    queryKey: ["incidents", organizationId],
    queryFn: () => apiFetch<IncidentItem[]>("/api/v1/incidents"),
    enabled: Boolean(organizationId),
  });

  const evidenceQuery = useQuery({
    queryKey: ["evidence", organizationId],
    queryFn: () => apiFetch<EvidenceOut[]>("/api/v1/evidence"),
    enabled: Boolean(organizationId),
  });

  const batteriesQuery = useQuery({
    queryKey: ["batteries", organizationId],
    queryFn: () =>
      apiFetch<Array<{ id: string; serial_number: string; qr_code: string }>>("/api/v1/batteries"),
    enabled: Boolean(organizationId),
  });

  const createMutation = useMutation({
    mutationFn: () =>
      apiFetch<IncidentItem>("/api/v1/incidents", {
        method: "POST",
        body: JSON.stringify({
          battery_id: batteryId,
          incident_type: incidentType,
          severity,
        }),
      }),
    onSuccess: () => {
      setBatteryId("");
      setError(null);
      qc.invalidateQueries({ queryKey: ["incidents", organizationId] });
    },
    onError: (err) => setError(err instanceof ApiError ? err.message : "Failed to create incident"),
  });

  const uploadEvidenceMutation = useMutation({
    mutationFn: () =>
      apiFetch<EvidenceOut>("/api/v1/evidence", {
        method: "POST",
        body: JSON.stringify({
          file_name: evFileName,
          content_type: "text/plain",
          content_utf8: evContent,
          entity_type: evEntityId ? "INCIDENT" : null,
          entity_id: evEntityId || null,
        }),
      }),
    onSuccess: (data) => {
      setUploadedEv(data);
      setEvFileName("");
      setEvContent("");
      setError(null);
      qc.invalidateQueries({ queryKey: ["evidence", organizationId] });
    },
    onError: (err) => setError(err instanceof ApiError ? err.message : "Evidence upload failed"),
  });

  return (
    <div className="space-y-6">
      <div>
        <h1 className="text-xl font-semibold text-[#17242B]">Incidents &amp; Evidence</h1>
        <p className="text-sm text-[#627179]">
          Track missing batteries, damage disputes, and attach verified evidence (photographs/notes do not prove physical possession).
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
        className="bg-white border border-slate-200 rounded p-4 grid grid-cols-1 sm:grid-cols-4 gap-3 items-end"
      >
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
          <label className="block text-xs font-medium text-[#627179] mb-1">Type</label>
          <select
            value={incidentType}
            onChange={(e) => setIncidentType(e.target.value)}
            className="w-full rounded border border-slate-300 px-3 py-2 text-sm"
          >
            <option value="MISSING_BATTERY">MISSING_BATTERY</option>
            <option value="DAMAGE_DISPUTE">DAMAGE_DISPUTE</option>
            <option value="CUSTODY_DISPUTE">CUSTODY_DISPUTE</option>
            <option value="RECONCILIATION_MISMATCH">RECONCILIATION_MISMATCH</option>
          </select>
        </div>
        <div>
          <label className="block text-xs font-medium text-[#627179] mb-1">Severity</label>
          <select
            value={severity}
            onChange={(e) => setSeverity(e.target.value)}
            className="w-full rounded border border-slate-300 px-3 py-2 text-sm"
          >
            <option value="LOW">LOW</option>
            <option value="MEDIUM">MEDIUM</option>
            <option value="HIGH">HIGH</option>
            <option value="CRITICAL">CRITICAL</option>
          </select>
        </div>
        <button
          type="submit"
          disabled={createMutation.isPending}
          className="rounded bg-[#0E9F8A] hover:bg-[#08796C] text-white py-2 px-4 text-sm font-medium disabled:opacity-50"
        >
          {createMutation.isPending ? <ButtonLoader label="Reporting..." /> : "Report Incident"}
        </button>
      </form>

      {/* Evidence Upload */}
      <form
        onSubmit={(e) => {
          e.preventDefault();
          uploadEvidenceMutation.mutate();
        }}
        className="bg-white border border-slate-200 rounded p-4 space-y-3"
      >
        <h2 className="text-sm font-semibold">Upload Evidence</h2>
        <div className="grid grid-cols-1 sm:grid-cols-3 gap-3">
          <input
            required
            aria-label="Evidence File Name"
            value={evFileName}
            onChange={(e) => setEvFileName(e.target.value)}
            placeholder="inspection_note.txt"
            className="rounded border border-slate-300 px-3 py-2 text-sm font-mono"
          />
          <input
            aria-label="Incident UUID (optional)"
            value={evEntityId}
            onChange={(e) => setEvEntityId(e.target.value)}
            placeholder="Incident UUID (optional)"
            className="rounded border border-slate-300 px-3 py-2 text-sm font-mono"
          />
          <input
            required
            aria-label="Evidence Content"
            value={evContent}
            onChange={(e) => setEvContent(e.target.value)}
            placeholder="Observation details..."
            className="rounded border border-slate-300 px-3 py-2 text-sm"
          />
        </div>
        <button
          type="submit"
          disabled={uploadEvidenceMutation.isPending}
          className="rounded bg-[#17242B] text-white px-4 py-2 text-sm font-medium disabled:opacity-50"
        >
          {uploadEvidenceMutation.isPending ? <ButtonLoader label="Uploading..." /> : "Upload Evidence"}
        </button>
        {uploadedEv && (
          <div className="text-xs font-mono text-[#08796C]">
            Uploaded {uploadedEv.file_name} • SHA-256: {uploadedEv.checksum_sha256.slice(0, 16)}...
          </div>
        )}
      </form>

      <div className="bg-white border border-slate-200 rounded divide-y divide-slate-100">
        {(incidentsQuery.data ?? []).length === 0 ? (
          <div className="p-6 text-sm text-[#627179]">No incidents recorded.</div>
        ) : (
          (incidentsQuery.data ?? []).map((inc) => (
            <div key={inc.id} className="p-4 flex flex-col sm:flex-row sm:items-center justify-between gap-2">
              <div>
                <div className="font-mono text-sm font-medium">{inc.incident_type}</div>
                <div className="font-mono text-xs text-[#627179]">ID: {inc.id} • Battery: {inc.battery_id}</div>
              </div>
              <div className="flex items-center gap-2">
                <StatusBadge status={inc.severity} />
                <StatusBadge status={inc.status} />
              </div>
            </div>
          ))
        )}
      </div>
    </div>
  );
}
