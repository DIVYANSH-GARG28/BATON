import { ShieldCheck } from "lucide-react";
import { Link } from "react-router-dom";

export function DemoArchitecturePage() {
  return (
    <div className="min-h-screen bg-[#F5F7F5] text-[#17242B]">
      <header className="bg-[#17242B] text-white border-b border-slate-800">
        <div className="max-w-4xl mx-auto px-4 py-4 flex items-center justify-between">
          <div className="flex items-center gap-2.5">
            <ShieldCheck className="h-5 w-5 text-[#0E9F8A]" />
            <span className="font-semibold text-sm">How BATON Works — Technical Architecture</span>
          </div>
          <Link to="/demo" className="text-xs text-slate-300 hover:text-white underline">
            Back to Demo Home
          </Link>
        </div>
      </header>

      <main className="max-w-4xl mx-auto px-4 py-8 space-y-6">
        <section className="bg-white border border-slate-200 rounded-lg p-6 space-y-3">
          <h1 className="text-xl font-bold">Core Design Principle</h1>
          <p className="text-sm text-[#17242B] font-medium bg-[#0E9F8A]/10 border border-[#0E9F8A]/30 rounded p-3">
            &ldquo;Deterministic backend rules establish authoritative system state. AI helps investigate exceptions. Humans retain control over consequential decisions.&rdquo;
          </p>
        </section>

        <section className="bg-white border border-slate-200 rounded-lg p-6 space-y-4">
          <h2 className="text-base font-semibold">System Stack</h2>
          <div className="grid grid-cols-1 sm:grid-cols-2 gap-3 text-xs">
            <div className="rounded border border-slate-200 p-3">
              <div className="font-semibold">Frontend</div>
              <div className="text-[#627179]">React + TypeScript + Vite + TanStack Query + IndexedDB offline queue</div>
            </div>
            <div className="rounded border border-slate-200 p-3">
              <div className="font-semibold">Backend</div>
              <div className="text-[#627179]">FastAPI modular monolith with RBAC &amp; tenant-scoped dependencies</div>
            </div>
            <div className="rounded border border-slate-200 p-3">
              <div className="font-semibold">Database</div>
              <div className="text-[#627179]">PostgreSQL 16 with row-level custody locking &amp; composite tenant constraints</div>
            </div>
            <div className="rounded border border-slate-200 p-3">
              <div className="font-semibold">AI &amp; Evidence</div>
              <div className="text-[#627179]">Bounded tool-calling investigation + SHA-256 evidence metadata &amp; storage adapter</div>
            </div>
          </div>
        </section>

        <section className="bg-white border border-slate-200 rounded-lg p-6 space-y-3 text-xs">
          <h2 className="text-base font-semibold">Verification Status</h2>
          <ul className="space-y-1.5">
            <li><span className="font-semibold text-[#08796C]">Implemented &amp; Verified:</span> Custody engine, handover state machine, RBAC, tenant isolation, deterministic gap detection, human approval gate, offline queue, PostgreSQL constraints.</li>
            <li><span className="font-semibold text-amber-700">Implemented, Not Live-Configured Here:</span> External LLM provider (returns AI_UNAVAILABLE when API key is unset) and live S3 object storage (uses local dev adapter in local/staging).</li>
          </ul>
        </section>
      </main>
    </div>
  );
}
