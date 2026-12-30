import { ArrowLeft, ArrowRight, CheckCircle2, ShieldCheck } from "lucide-react";
import { useState } from "react";
import { Link } from "react-router-dom";

const STEPS = [
  {
    title: "1. The Problem",
    summary:
      "In India's 2W/3W battery-swapping networks, batteries move daily between hubs, stations, drivers, and fleets. When a battery goes missing or arrives damaged, teams often rely on WhatsApp messages and paper registers—making it impossible to prove who was accountable.",
    visual: "Battery moves: Hub → Driver → Station → Dispute with no clear trail",
    term: "Accountable Organization",
    definition: "The organization responsible for the custody record at a given point in time.",
  },
  {
    title: "2. Battery and Custody",
    summary:
      "BATON separates who owns a battery from who is currently holding it. A battery owned by MetroVolt Energy can be held by a station or a driver, while every change is recorded as a permanent custody event.",
    visual: "Owner: MetroVolt Energy | Current Custodian: Connaught Place Swap Hub",
    term: "Custodian",
    definition: "The person or registered station currently recorded as physically holding the battery.",
  },
  {
    title: "3. Handover Verification",
    summary:
      "Custody never changes silently. A handover requires both the sender and receiver to acknowledge the transfer. High-risk transfers (such as cross-organization handovers or damage notes) require additional verification.",
    visual: "Handover Initiated → Sender Acknowledges → Receiver Acknowledges → Custody Updated",
    term: "Handover",
    definition: "A proposed transfer of custody between authorized parties.",
  },
  {
    title: "4. Custody Gap Detection",
    summary:
      "When a physical station check disagrees with the recorded custody—or a handover expires without acknowledgement—BATON's deterministic rules engine automatically flags a Custody Gap.",
    visual: "Expected: Connaught Place | Observed: Noida Sector 62 → RECONCILIATION_GAP",
    term: "Custody Gap",
    definition: "A detected inconsistency or missing link in the recorded custody trail.",
  },
  {
    title: "5. AI Investigation",
    summary:
      "When an incident is opened, BATON's bounded AI investigator gathers verified database records, compares participant claims, and lists missing evidence—without ever guessing or altering custody.",
    visual: "Verified Facts | Participant Claims | Missing Evidence | AI Inferences (labelled)",
    term: "AI Investigation",
    definition: "A bounded AI workflow that retrieves records, compares claims and identifies missing evidence.",
  },
  {
    title: "6. Human Approval",
    summary:
      "AI assists the investigation, but authorized humans remain in control. Any consequential action—such as adjusting custody or resolving an incident—requires explicit human approval.",
    visual: "AI Recommends Action → Independent Manager Reviews → Approve or Reject",
    term: "Human Approval",
    definition: "An authorized person's review before a restricted action proceeds.",
  },
  {
    title: "7. Business Impact",
    summary:
      "Faster dispute resolution, zero silent custody overwrites, clear accountability across partner fleets, and audit-ready evidence for every battery in the network.",
    visual: "From battery tracking to custody accountability.",
    term: "Reconciliation",
    definition: "Comparing expected custody with a physical observation.",
  },
];

export function DemoWalkthroughPage() {
  const [stepIdx, setStepIdx] = useState(0);
  const current = STEPS[stepIdx];

  return (
    <div className="min-h-screen bg-[#F5F7F5] text-[#17242B]">
      <header className="bg-[#17242B] text-white border-b border-slate-800">
        <div className="max-w-4xl mx-auto px-4 py-4 flex items-center justify-between">
          <div className="flex items-center gap-2.5">
            <ShieldCheck className="h-5 w-5 text-[#0E9F8A]" />
            <span className="font-semibold text-sm">Understand BATON in 5 Minutes</span>
          </div>
          <Link to="/demo" className="text-xs text-slate-300 hover:text-white underline">
            Back to Demo Home
          </Link>
        </div>
      </header>

      <main className="max-w-4xl mx-auto px-4 py-8 space-y-6">
        {/* Progress */}
        <div className="flex items-center gap-1.5">
          {STEPS.map((s, idx) => (
            <button
              key={s.title}
              type="button"
              onClick={() => setStepIdx(idx)}
              className={`h-2 flex-1 rounded-full transition-colors ${
                idx <= stepIdx ? "bg-[#0E9F8A]" : "bg-slate-200"
              }`}
              aria-label={`Go to ${s.title}`}
            />
          ))}
        </div>

        {/* Step Card */}
        <div className="bg-white border border-slate-200 rounded-lg p-6 md:p-8 space-y-5">
          <div className="text-xs font-mono text-[#08796C]">
            STEP {stepIdx + 1} OF {STEPS.length}
          </div>
          <h1 className="text-2xl font-bold text-[#17242B]">{current.title}</h1>
          <p className="text-sm md:text-base text-[#627179] leading-relaxed">
            {current.summary}
          </p>

          <div className="rounded border border-slate-200 bg-[#F5F7F5] p-4 font-mono text-xs text-[#17242B]">
            {current.visual}
          </div>

          <div className="rounded border border-[#0E9F8A]/30 bg-[#0E9F8A]/5 p-4 text-xs">
            <span className="font-semibold text-[#08796C]">{current.term}: </span>
            <span className="text-[#17242B]">{current.definition}</span>
          </div>

          <div className="flex items-center justify-between pt-2">
            <button
              type="button"
              disabled={stepIdx === 0}
              onClick={() => setStepIdx((i) => Math.max(0, i - 1))}
              className="inline-flex items-center gap-1.5 rounded border border-slate-300 bg-white px-4 py-2 text-sm font-medium text-[#17242B] disabled:opacity-40"
            >
              <ArrowLeft className="h-4 w-4" />
              Previous
            </button>

            {stepIdx < STEPS.length - 1 ? (
              <button
                type="button"
                onClick={() => setStepIdx((i) => Math.min(STEPS.length - 1, i + 1))}
                className="inline-flex items-center gap-1.5 rounded bg-[#0E9F8A] hover:bg-[#08796C] text-white px-4 py-2 text-sm font-medium"
              >
                Next
                <ArrowRight className="h-4 w-4" />
              </button>
            ) : (
              <Link
                to="/demo"
                className="inline-flex items-center gap-1.5 rounded bg-[#17242B] hover:bg-[#20323A] text-white px-4 py-2 text-sm font-medium"
              >
                <CheckCircle2 className="h-4 w-4" />
                Launch Live Demo
              </Link>
            )}
          </div>
        </div>
      </main>
    </div>
  );
}
