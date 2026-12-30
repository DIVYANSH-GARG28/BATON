import { AlertTriangle, CheckCircle2, Clock, ShieldAlert, XCircle } from "lucide-react";

const TONE_MAP: Record<string, { bg: string; text: string; Icon: typeof CheckCircle2 }> = {
  ACTIVE: { bg: "bg-[#198754]/10 border-[#198754]/30", text: "text-[#198754]", Icon: CheckCircle2 },
  ACCEPTED: { bg: "bg-[#198754]/10 border-[#198754]/30", text: "text-[#198754]", Icon: CheckCircle2 },
  MATCHED: { bg: "bg-[#198754]/10 border-[#198754]/30", text: "text-[#198754]", Icon: CheckCircle2 },
  RESOLVED: { bg: "bg-[#198754]/10 border-[#198754]/30", text: "text-[#198754]", Icon: CheckCircle2 },
  LOW: { bg: "bg-[#198754]/10 border-[#198754]/30", text: "text-[#198754]", Icon: CheckCircle2 },
  PENDING: { bg: "bg-[#D99022]/10 border-[#D99022]/30", text: "text-[#D99022]", Icon: Clock },
  MEDIUM: { bg: "bg-[#D99022]/10 border-[#D99022]/30", text: "text-[#D99022]", Icon: AlertTriangle },
  OPEN: { bg: "bg-[#D99022]/10 border-[#D99022]/30", text: "text-[#D99022]", Icon: AlertTriangle },
  HIGH: { bg: "bg-[#C84646]/10 border-[#C84646]/30", text: "text-[#C84646]", Icon: ShieldAlert },
  CRITICAL: { bg: "bg-[#C84646]/15 border-[#C84646]/40", text: "text-[#C84646]", Icon: XCircle },
  BLOCKED: { bg: "bg-[#C84646]/15 border-[#C84646]/40", text: "text-[#C84646]", Icon: XCircle },
  MISMATCH: { bg: "bg-[#C84646]/15 border-[#C84646]/40", text: "text-[#C84646]", Icon: XCircle },
};

export function StatusBadge({ status }: { status: string }) {
  const cfg = TONE_MAP[status] ?? {
    bg: "bg-[#627179]/10 border-[#627179]/30",
    text: "text-[#627179]",
    Icon: Clock,
  };
  const Icon = cfg.Icon;
  return (
    <span
      className={`inline-flex items-center gap-1.5 rounded border px-2 py-0.5 text-xs font-medium ${cfg.bg} ${cfg.text}`}
    >
      <Icon className="h-3.5 w-3.5 shrink-0" aria-hidden="true" />
      <span>{status}</span>
    </span>
  );
}
