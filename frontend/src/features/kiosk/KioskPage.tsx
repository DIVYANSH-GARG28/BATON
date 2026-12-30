import { LogOut } from "lucide-react";
import { Link } from "react-router-dom";
import { useAuth } from "../../app/AuthContext";

export function KioskPage() {
  const { user, role, logout } = useAuth();

  return (
    <div className="min-h-screen bg-[#17242B] text-white p-6 flex flex-col justify-between">
      <header className="flex items-center justify-between border-b border-[#20323A] pb-4">
        <div>
          <h1 className="text-2xl font-bold tracking-tight">BATON KIOSK</h1>
          <p className="text-sm text-[#0E9F8A]">
            Operator: {user?.full_name} ({role})
          </p>
        </div>
        <div className="flex items-center gap-3">
          <Link
            to="/overview"
            className="rounded bg-[#20323A] px-4 py-3 text-base font-medium text-white"
          >
            Exit Kiosk
          </Link>
          <button
            type="button"
            onClick={logout}
            className="rounded bg-[#C84646] px-4 py-3 text-base font-medium text-white inline-flex items-center gap-2"
          >
            <LogOut className="h-5 w-5" />
            <span>End Session</span>
          </button>
        </div>
      </header>

      <main className="grid grid-cols-1 md:grid-cols-2 gap-6 my-auto py-8 max-w-4xl w-full mx-auto">
        <Link
          to="/handovers"
          className="rounded-lg bg-[#0E9F8A] p-8 text-center text-2xl font-semibold text-white shadow-sm"
        >
          Start Battery Handover
        </Link>
        <Link
          to="/reconciliation"
          className="rounded-lg bg-[#20323A] border border-slate-600 p-8 text-center text-2xl font-semibold text-white"
        >
          Station Reconciliation
        </Link>
      </main>

      <footer className="text-center text-xs text-slate-400">
        Shared station terminal • Always end session when stepping away
      </footer>
    </div>
  );
}
