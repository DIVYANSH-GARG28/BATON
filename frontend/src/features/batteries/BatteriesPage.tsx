import { useMutation, useQuery, useQueryClient } from "@tanstack/react-query";
import { useState } from "react";
import { Link } from "react-router-dom";
import { ApiError, apiFetch } from "../../api/client";
import { useAuth } from "../../app/AuthContext";
import { ButtonLoader, PageSkeleton } from "../../design-system/Loaders";
import { StatusBadge } from "../../design-system/StatusBadge";

interface BatteryItem {
  id: string;
  serial_number: string;
  qr_code: string;
  battery_type: string;
  lifecycle_status: string;
  version: number;
}

export function BatteriesPage() {
  const { organizationId } = useAuth();
  const qc = useQueryClient();
  const [search, setSearch] = useState("");
  const [serial, setSerial] = useState("");
  const [qrCode, setQrCode] = useState("");
  const [batteryType, setBatteryType] = useState("LFP_48V");
  const [error, setError] = useState<string | null>(null);

  const batteriesQuery = useQuery({
    queryKey: ["batteries", organizationId, search],
    queryFn: () =>
      apiFetch<BatteryItem[]>(
        `/api/v1/batteries${search ? `?search=${encodeURIComponent(search)}` : ""}`
      ),
    enabled: Boolean(organizationId),
  });

  const createMutation = useMutation({
    mutationFn: () =>
      apiFetch<BatteryItem>("/api/v1/batteries", {
        method: "POST",
        body: JSON.stringify({
          serial_number: serial,
          qr_code: qrCode,
          battery_type: batteryType,
        }),
      }),
    onSuccess: () => {
      setSerial("");
      setQrCode("");
      setError(null);
      qc.invalidateQueries({ queryKey: ["batteries", organizationId] });
    },
    onError: (err) => {
      setError(err instanceof ApiError ? err.message : "Failed to register battery");
    },
  });

  return (
    <div className="space-y-6">
      <div className="flex flex-col sm:flex-row sm:items-center sm:justify-between gap-3">
        <div>
          <h1 className="text-xl font-semibold text-[#17242B]">Battery Registry</h1>
          <p className="text-sm text-[#627179]">
            Authoritative battery identities. QR codes identify units; they do not prove possession.
          </p>
        </div>
        <input
          type="search"
          aria-label="Search batteries"
          value={search}
          onChange={(e) => setSearch(e.target.value)}
          placeholder="Search serial or QR..."
          className="rounded border border-slate-300 bg-white px-3 py-2 text-sm w-full sm:w-64"
        />
      </div>

      <form
        onSubmit={(e) => {
          e.preventDefault();
          createMutation.mutate();
        }}
        className="bg-white border border-slate-200 rounded p-4 grid grid-cols-1 sm:grid-cols-4 gap-3 items-end"
      >
        <div>
          <label className="block text-xs font-medium text-[#627179] mb-1">Serial Number</label>
          <input
            required
            value={serial}
            onChange={(e) => setSerial(e.target.value)}
            placeholder="BAT-IN-001"
            className="w-full rounded border border-slate-300 px-3 py-2 text-sm font-mono"
          />
        </div>
        <div>
          <label className="block text-xs font-medium text-[#627179] mb-1">QR Code</label>
          <input
            required
            value={qrCode}
            onChange={(e) => setQrCode(e.target.value)}
            placeholder="QR-BAT-001"
            className="w-full rounded border border-slate-300 px-3 py-2 text-sm font-mono"
          />
        </div>
        <div>
          <label className="block text-xs font-medium text-[#627179] mb-1">Battery Type</label>
          <input
            required
            value={batteryType}
            onChange={(e) => setBatteryType(e.target.value)}
            className="w-full rounded border border-slate-300 px-3 py-2 text-sm"
          />
        </div>
        <button
          type="submit"
          disabled={createMutation.isPending}
          className="rounded bg-[#0E9F8A] hover:bg-[#08796C] text-white py-2 px-4 text-sm font-medium disabled:opacity-50"
        >
          {createMutation.isPending ? <ButtonLoader label="Registering battery..." /> : "Register Battery"}
        </button>
        {error && <p className="sm:col-span-4 text-xs text-[#C84646]">{error}</p>}
      </form>

      <div className="bg-white border border-slate-200 rounded overflow-x-auto">
        {batteriesQuery.isLoading ? (
          <PageSkeleton rows={4} />
        ) : (batteriesQuery.data ?? []).length === 0 ? (
          <div className="p-6 text-sm text-[#627179]">No batteries registered in this organisation.</div>
        ) : (
          <table className="w-full text-left text-sm">
            <thead className="bg-slate-50 border-b border-slate-200 text-xs uppercase text-[#627179]">
              <tr>
                <th className="px-4 py-3">Serial</th>
                <th className="px-4 py-3">QR Code</th>
                <th className="px-4 py-3">Type</th>
                <th className="px-4 py-3">Lifecycle</th>
                <th className="px-4 py-3">Version</th>
              </tr>
            </thead>
            <tbody className="divide-y divide-slate-100">
              {(batteriesQuery.data ?? []).map((b) => (
                <tr key={b.id} className="hover:bg-slate-50">
                  <td className="px-4 py-3 font-mono font-medium">
                    <Link to={`/batteries/${b.id}`} className="text-[#0E9F8A] hover:underline">
                      {b.serial_number}
                    </Link>
                  </td>
                  <td className="px-4 py-3 font-mono text-xs">{b.qr_code}</td>
                  <td className="px-4 py-3">{b.battery_type}</td>
                  <td className="px-4 py-3">
                    <StatusBadge status={b.lifecycle_status} />
                  </td>
                  <td className="px-4 py-3 font-mono text-xs">v{b.version}</td>
                </tr>
              ))}
            </tbody>
          </table>
        )}
      </div>
    </div>
  );
}
