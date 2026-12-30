import { useQuery } from "@tanstack/react-query";
import { ArrowRight, BookOpen, Cpu, PlayCircle, ShieldCheck } from "lucide-react";
import { useState } from "react";
import { Link, useNavigate } from "react-router-dom";
import { apiFetch } from "../../api/client";
import { useAuth } from "../../app/AuthContext";
import { ButtonLoader } from "../../design-system/Loaders";

interface DemoSummary {
  is_demo_data: boolean;
  organizations: { id: string; name: string; role: string }[];
  personas: { email: string; name: string; role: string; password: string }[];
  scenario: {
    title: string;
    organization_id: string;
    battery_id: string;
    battery_serial: string;
    expected_station: string;
    observed_station: string;
  };
}

const WORKFLOW_STEPS = [
  "Battery Registered",
  "Custody Assigned",
  "Handover Initiated",
  "Participants Verify",
  "Custody Updated",
  "Discrepancy Detected",
  "Investigation",
  "Human Review",
];

export function DemoEntryPage() {
  const { login, user } = useAuth();
  const navigate = useNavigate();
  const [entering, setEntering] = useState(false);
  const [error, setError] = useState<string | null>(null);

  const summaryQuery = useQuery({
    queryKey: ["demo-summary"],
    queryFn: () => apiFetch<DemoSummary>("/api/v1/demo/summary"),
  });

  const handleEnterDemo = async (targetPath: string) => {
    setError(null);
    setEntering(true);
    try {
      if (!user) {
        await login("priya.singh@metrovolt.demo", "DemoUser@2026");
      }
      navigate(targetPath);
    } catch (err) {
      setError(err instanceof Error ? err.message : "Unable to enter demo environment");
    } finally {
      setEntering(false);
    }
  };

  return (
    <div className="min-h-screen bg-[#F5F7F5] text-[#17242B]">
      {/* Top Bar */}
      <header className="bg-[#17242B] text-white border-b border-slate-800">
        <div className="max-w-5xl mx-auto px-4 py-4 flex items-center justify-between">
          <div className="flex items-center gap-3">
            <div className="h-9 w-9 rounded bg-[#0E9F8A]/20 text-[#0E9F8A] flex items-center justify-center">
              <ShieldCheck className="h-5 w-5" />
            </div>
            <div>
              <div className="font-semibold text-base tracking-tight">BATON 2.0</div>
              <div className="text-[11px] text-slate-300">
                Battery Accountability &amp; Transfer Operations Network
              </div>
            </div>
          </div>
          <div className="flex items-center gap-3">
            <span className="rounded bg-[#F2B544]/20 text-[#F2B544] px-2.5 py-1 text-xs font-medium">
              DEMO DATA
            </span>
            <Link
              to="/login"
              className="text-xs text-slate-300 hover:text-white underline"
            >
              Operator Sign In
            </Link>
          </div>
        </div>
      </header>

      <main className="max-w-5xl mx-auto px-4 py-8 space-y-8">
        {/* Hero */}
        <section className="bg-white border border-slate-200 rounded-lg p-6 md:p-8 space-y-4">
          <div className="inline-block rounded bg-[#0E9F8A]/10 text-[#08796C] px-3 py-1 text-xs font-semibold">
            From battery tracking to custody accountability.
          </div>
          <h1 className="text-2xl md:text-3xl font-bold text-[#17242B]">
            Accountability for India&apos;s EV Battery-Swapping Ecosystem
          </h1>
          <p className="text-sm md:text-base text-[#627179] leading-relaxed max-w-3xl">
            In India&apos;s battery swapping ecosystem, batteries move between stations, drivers,
            fleets and operators. When a battery goes missing, gets damaged or is handed over
            incorrectly, organizations often struggle to establish who had custody, what happened
            and what evidence exists.
          </p>

          {error && (
            <div role="alert" className="rounded border border-[#C84646]/30 bg-[#C84646]/10 px-3 py-2 text-sm text-[#C84646]">
              {error}
            </div>
          )}

          <div className="flex flex-wrap gap-3 pt-2">
            <button
              type="button"
              disabled={entering}
              onClick={() => handleEnterDemo("/demo/story")}
              className="inline-flex items-center gap-2 rounded bg-[#0E9F8A] hover:bg-[#08796C] text-white px-5 py-2.5 text-sm font-medium disabled:opacity-50"
            >
              {entering ? (
                <ButtonLoader label="Entering Demo..." />
              ) : (
                <>
                  <PlayCircle className="h-4 w-4" />
                  Start Guided Story: Where Did BAT-MV-1003 Go?
                </>
              )}
            </button>
            <Link
              to="/demo/walkthrough"
              className="inline-flex items-center gap-2 rounded border border-slate-300 bg-white hover:bg-slate-50 text-[#17242B] px-4 py-2.5 text-sm font-medium"
            >
              <BookOpen className="h-4 w-4" />
              Understand BATON in 5 Minutes
            </Link>
            <Link
              to="/demo/architecture"
              className="inline-flex items-center gap-2 rounded border border-slate-300 bg-white hover:bg-slate-50 text-[#17242B] px-4 py-2.5 text-sm font-medium"
            >
              <Cpu className="h-4 w-4" />
              How BATON Works
            </Link>
          </div>
        </section>

        {/* Tracking vs Accountability */}
        <section className="grid grid-cols-1 md:grid-cols-2 gap-4">
          <div className="bg-white border border-slate-200 rounded-lg p-5 space-y-2">
            <div className="text-xs font-semibold uppercase tracking-wider text-[#627179]">
              Ordinary Battery Tracking
            </div>
            <p className="text-base font-semibold text-[#17242B]">
              &ldquo;Where is the battery expected to be?&rdquo;
            </p>
            <p className="text-sm text-[#627179]">
              Treats a QR scan or GPS ping as proof of possession. When a dispute happens,
              teams fall back to WhatsApp screenshots and paper registers.
            </p>
          </div>
          <div className="bg-white border-2 border-[#0E9F8A] rounded-lg p-5 space-y-2">
            <div className="text-xs font-semibold uppercase tracking-wider text-[#08796C]">
              BATON 2.0 Custody Accountability
            </div>
            <p className="text-base font-semibold text-[#17242B]">
              &ldquo;Who was accountable for it, what happened during its transfer, and what evidence supports the investigation?&rdquo;
            </p>
            <p className="text-sm text-[#627179]">
              Separates digital custody, verified handovers, deterministic gap detection,
              evidence-backed investigations, and human-controlled resolution.
            </p>
          </div>
        </section>

        {/* 8-Step Workflow */}
        <section className="bg-white border border-slate-200 rounded-lg p-6 space-y-4">
          <h2 className="text-sm font-semibold uppercase tracking-wider text-[#627179]">
            End-to-End Accountability Workflow
          </h2>
          <div className="grid grid-cols-2 sm:grid-cols-4 gap-3">
            {WORKFLOW_STEPS.map((step, idx) => (
              <div
                key={step}
                className="rounded border border-slate-200 bg-[#F5F7F5] p-3 flex items-center justify-between"
              >
                <div>
                  <div className="text-[11px] font-mono text-[#08796C]">STEP {idx + 1}</div>
                  <div className="text-xs font-semibold text-[#17242B]">{step}</div>
                </div>
                {idx < WORKFLOW_STEPS.length - 1 && (
                  <ArrowRight className="h-3.5 w-3.5 text-slate-400 hidden sm:block" />
                )}
              </div>
            ))}
          </div>
        </section>

        {/* Synthetic Dataset Preview */}
        {summaryQuery.data && (
          <section className="bg-white border border-slate-200 rounded-lg p-6 space-y-3">
            <div className="flex items-center justify-between">
              <h2 className="text-sm font-semibold text-[#17242B]">
                Isolated Synthetic Ecosystem (DEMO DATA)
              </h2>
              <span className="text-xs font-mono text-[#627179]">
                5 Batteries • 4 Stations • 3 Organizations
              </span>
            </div>
            <div className="grid grid-cols-1 md:grid-cols-3 gap-3">
              {summaryQuery.data.organizations.map((org) => (
                <div key={org.id} className="rounded border border-slate-200 p-3 text-xs">
                  <div className="font-semibold text-[#17242B]">{org.name}</div>
                  <div className="text-[#627179] mt-0.5">{org.role}</div>
                </div>
              ))}
            </div>
          </section>
        )}
      </main>
    </div>
  );
}
