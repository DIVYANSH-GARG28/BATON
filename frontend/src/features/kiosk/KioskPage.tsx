import { LogOut } from "lucide-react";
import { Link, Outlet } from "react-router-dom";
import { useAuth } from "../../app/AuthContext";

export function KioskLayout() {
  const { user, role, logout } = useAuth();

  return (
    <div className="min-h-screen bg-[#17242B] text-white p-4 md:p-6 flex flex-col justify-between">
      <header className="flex items-center justify-between border-b border-[#20323A] pb-4">
        <div>
          <Link to="/kiosk" className="text-2xl font-bold tracking-tight text-white">
            BATON KIOSK
          </Link>
          <p className="text-sm text-[#0E9F8A]">
            Operator: {user?.full_name} ({role})
          </p>
        </div>
        <div className="flex items-center gap-3">
          <Link
            to="/overview"
            className="rounded bg-[#20323A] px-4 py-3 text-sm md:text-base font-medium text-white"
          >
            Exit Kiosk
          </Link>
          <button
            type="button"
            onClick={logout}
            className="rounded bg-[#C84646] px-4 py-3 text-sm md:text-base font-medium text-white inline-flex items-center gap-2"
          >
            <LogOut className="h-5 w-5" />
            <span>End Session</span>
          </button>
        </div>
      </header>

      <main className="my-auto py-6 max-w-4xl w-full mx-auto">
        <div className="bg-white text-[#17242B] rounded-lg p-4 md:p-6">
          <Outlet />
        </div>
      </main>

      <footer className="text-center text-xs text-slate-400">
        Shared station terminal • Always end session when stepping away
      </footer>
    </div>
  );
}

export function KioskPage() {
  return (
    <div className="grid grid-cols-1 md:grid-cols-2 gap-6 py-4">
      <Link
        to="/kiosk/handover"
        className="rounded-lg bg-[#0E9F8A] p-8 text-center text-2xl font-semibold text-white shadow-sm"
      >
        Start Battery Handover
      </Link>
      <Link
        to="/kiosk/reconciliation"
        className="rounded-lg bg-[#20323A] p-8 text-center text-2xl font-semibold text-white"
      >
        Station Reconciliation
      </Link>
    </div>
  );
}
