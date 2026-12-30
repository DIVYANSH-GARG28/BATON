import { useAuth } from "../../app/AuthContext";
import { useOfflineSync } from "../../app/OfflineSyncContext";
import { StatusBadge } from "../../design-system/StatusBadge";

export function SettingsPage() {
  const { user, organizationId, role, logout } = useAuth();
  const { isOnline, operations, lastSyncedAt, syncing, syncNow } = useOfflineSync();

  return (
    <div className="space-y-6">
      <div>
        <h1 className="text-xl font-semibold text-[#17242B]">Session &amp; Settings</h1>
        <p className="text-sm text-[#627179]">Active operator identity and organisation context.</p>
      </div>

      <div className="bg-white border border-slate-200 rounded p-4 space-y-3 text-sm">
        <div>
          <span className="text-xs text-[#627179] block">Operator</span>
          <span className="font-medium">{user?.full_name} ({user?.email})</span>
        </div>
        <div>
          <span className="text-xs text-[#627179] block">Active Organisation</span>
          <span className="font-mono text-xs">{organizationId ?? "None"}</span>
        </div>
        <div>
          <span className="text-xs text-[#627179] block">Role</span>
          <span className="font-mono text-xs">{role ?? "None"}</span>
        </div>
        <button
          type="button"
          onClick={logout}
          className="rounded bg-[#C84646] text-white px-4 py-2 text-sm font-medium"
        >
          Sign Out
        </button>
      </div>

      <div className="bg-white border border-slate-200 rounded p-4 space-y-3 text-sm">
        <div className="flex items-center justify-between">
          <div>
            <h2 className="font-semibold">Offline Operation Queue</h2>
            <p className="text-xs text-[#627179]">
              Status: {isOnline ? "Online" : "Offline"} • Last Sync: {lastSyncedAt ?? "Never"}
            </p>
          </div>
          <button
            type="button"
            disabled={!isOnline || syncing}
            onClick={() => void syncNow()}
            className="rounded bg-[#0E9F8A] text-white px-3 py-1.5 text-xs font-medium disabled:opacity-50"
          >
            {syncing ? "Syncing..." : "Sync Now"}
          </button>
        </div>

        {operations.length === 0 ? (
          <p className="text-xs text-[#627179]">No queued offline operations.</p>
        ) : (
          <ul className="divide-y divide-slate-100">
            {operations.map((op) => (
              <li key={op.id} className="py-2 flex items-center justify-between gap-2">
                <div>
                  <div className="font-mono text-xs font-medium">{op.operationType}</div>
                  <div className="text-[11px] text-[#627179]">
                    Pending server confirmation • Not yet authoritative
                  </div>
                  {op.lastError && <div className="text-[11px] text-[#C84646]">{op.lastError}</div>}
                </div>
                <StatusBadge status={op.status} />
              </li>
            ))}
          </ul>
        )}
      </div>
    </div>
  );
}
