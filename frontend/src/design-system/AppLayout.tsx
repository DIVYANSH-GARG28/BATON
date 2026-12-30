import {
  AlertOctagon,
  ArrowLeftRight,
  BatteryCharging,
  BookOpen,
  ClipboardCheck,
  LayoutDashboard,
  LogOut,
  Monitor,
  SearchCode,
  Settings,
} from "lucide-react";
import { Link, NavLink, Outlet } from "react-router-dom";
import { useAuth } from "../app/AuthContext";
import { useOfflineSync } from "../app/OfflineSyncContext";

const NAV_ITEMS = [
  { to: "/overview", label: "Overview", icon: LayoutDashboard },
  { to: "/batteries", label: "Batteries", icon: BatteryCharging },
  { to: "/handovers", label: "Handovers", icon: ArrowLeftRight },
  { to: "/incidents", label: "Incidents", icon: AlertOctagon },
  { to: "/reconciliation", label: "Reconciliation", icon: ClipboardCheck },
  { to: "/investigation", label: "Investigation", icon: SearchCode },
  { to: "/walkthrough", label: "Walkthrough", icon: BookOpen },
  { to: "/settings", label: "Settings", icon: Settings },
];

export function AppLayout() {
  const { user, role, logout, organizationId, selectOrganization } = useAuth();
  const { isOnline, operations } = useOfflineSync();
  const pendingCount = operations.filter((o) => o.status === "QUEUED" || o.status === "SYNCING").length;

  return (
    <div className="min-h-screen flex flex-col md:flex-row bg-[#F5F7F5] text-[#17242B]">
      {/* Desktop Sidebar */}
      <aside className="hidden md:flex md:w-64 md:flex-col bg-[#17242B] text-white shrink-0">
        <div className="px-5 py-4 border-b border-[#20323A] flex items-center justify-between">
          <div>
            <div className="font-semibold tracking-tight text-lg text-white">BATON 2.0</div>
            <div className="text-xs text-[#0E9F8A]">
              {isOnline ? "Online" : "Offline"} {pendingCount > 0 ? `• ${pendingCount} queued` : ""}
            </div>
          </div>
        </div>

        <nav className="flex-1 px-3 py-4 space-y-1" aria-label="Primary Navigation">
          {NAV_ITEMS.map((item) => {
            const Icon = item.icon;
            return (
              <NavLink
                key={item.to}
                to={item.to}
                className={({ isActive }) =>
                  `flex items-center gap-3 px-3 py-2.5 rounded text-sm font-medium transition-colors ${
                    isActive
                      ? "bg-[#0E9F8A] text-white"
                      : "text-slate-300 hover:bg-[#20323A] hover:text-white"
                  }`
                }
              >
                <Icon className="h-4 w-4 shrink-0" />
                <span>{item.label}</span>
              </NavLink>
            );
          })}
        </nav>

        <div className="p-4 border-t border-[#20323A] space-y-3">
          <Link
            to="/kiosk"
            className="flex items-center justify-center gap-2 w-full py-2 px-3 rounded bg-[#20323A] hover:bg-[#08796C] text-xs font-medium text-white"
          >
            <Monitor className="h-4 w-4" />
            <span>Switch to Kiosk Mode</span>
          </Link>

          {user && user.memberships.length > 1 && (
            <select
              aria-label="Select Organisation"
              value={organizationId ?? ""}
              onChange={(e) => selectOrganization(e.target.value)}
              className="w-full rounded bg-[#20323A] border border-slate-600 px-2 py-1.5 text-xs text-white"
            >
              {user.memberships
                .filter((m) => m.is_active)
                .map((m) => (
                  <option key={m.organization_id} value={m.organization_id}>
                    Org {m.organization_id.slice(0, 8)} ({m.role})
                  </option>
                ))}
            </select>
          )}

          <div className="flex items-center justify-between text-xs text-slate-300">
            <div className="truncate">
              <div className="font-medium text-white truncate">{user?.full_name}</div>
              <div className="text-[11px] text-slate-400">{role ?? "No Role"}</div>
            </div>
            <button
              type="button"
              onClick={logout}
              aria-label="Sign out"
              className="p-1.5 rounded hover:bg-[#20323A] text-slate-300 hover:text-white"
            >
              <LogOut className="h-4 w-4" />
            </button>
          </div>
        </div>
      </aside>

      {/* Mobile Top Bar */}
      <header className="md:hidden bg-[#17242B] text-white px-4 py-3 flex items-center justify-between">
        <div>
          <span className="font-semibold">BATON 2.0</span>
          <span className="ml-2 text-xs text-[#0E9F8A]">{role}</span>
        </div>
        <div className="flex items-center gap-2">
          <Link to="/kiosk" className="text-xs bg-[#20323A] px-2.5 py-1.5 rounded">
            Kiosk
          </Link>
          <button type="button" onClick={logout} aria-label="Sign out" className="p-1.5">
            <LogOut className="h-4 w-4" />
          </button>
        </div>
      </header>

      {/* Main Content */}
      <main className="flex-1 p-4 md:p-6 pb-20 md:pb-6 max-w-7xl w-full mx-auto">
        <Outlet />
      </main>

      {/* Mobile Bottom Nav */}
      <nav
        className="md:hidden fixed bottom-0 inset-x-0 bg-white border-t border-slate-200 flex justify-around py-2 z-20"
        aria-label="Mobile Navigation"
      >
        {NAV_ITEMS.slice(0, 5).map((item) => {
          const Icon = item.icon;
          return (
            <NavLink
              key={item.to}
              to={item.to}
              className={({ isActive }) =>
                `flex flex-col items-center gap-0.5 px-2 py-1 text-[11px] font-medium ${
                  isActive ? "text-[#0E9F8A]" : "text-[#627179]"
                }`
              }
            >
              <Icon className="h-5 w-5" />
              <span>{item.label}</span>
            </NavLink>
          );
        })}
      </nav>
    </div>
  );
}
