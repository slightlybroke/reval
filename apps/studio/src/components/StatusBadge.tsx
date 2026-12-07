import {
  AlertTriangle,
  Archive,
  CheckCircle2,
  Clock,
  GitFork,
  ShieldAlert,
  Wrench,
} from "lucide-react";

interface StatusStyle {
  bg: string;
  border: string;
  text: string;
  label: string;
  icon: typeof CheckCircle2;
}

const STYLES: Record<string, StatusStyle> = {
  verified: {
    bg: "bg-[#122D22]",
    border: "border-[#276B50]",
    text: "text-[#55E6A5]",
    label: "verified",
    icon: CheckCircle2,
  },
  available: {
    bg: "bg-[#122D22]",
    border: "border-[#276B50]",
    text: "text-[#55E6A5]",
    label: "available",
    icon: CheckCircle2,
  },
  remediated: {
    bg: "bg-[#122D22]",
    border: "border-[#276B50]",
    text: "text-[#55E6A5]",
    label: "remediated",
    icon: Wrench,
  },
  resolved: {
    bg: "bg-[#122D22]",
    border: "border-[#276B50]",
    text: "text-[#55E6A5]",
    label: "resolved",
    icon: CheckCircle2,
  },
  stale: {
    bg: "bg-[#2C2112]",
    border: "border-[#6F4E22]",
    text: "text-[#FFB66C]",
    label: "stale",
    icon: AlertTriangle,
  },
  disputed: {
    bg: "bg-[#2C2112]",
    border: "border-[#6F4E22]",
    text: "text-[#FFB66C]",
    label: "disputed",
    icon: GitFork,
  },
  needs_review: {
    bg: "bg-[#2C2112]",
    border: "border-[#6F4E22]",
    text: "text-[#FFB66C]",
    label: "needs_review",
    icon: Clock,
  },
  open: {
    bg: "bg-[#2C2112]",
    border: "border-[#6F4E22]",
    text: "text-[#FFB66C]",
    label: "open",
    icon: Clock,
  },
  remediation_required: {
    bg: "bg-[#311518]",
    border: "border-[#7A2D33]",
    text: "text-[#EF6767]",
    label: "remediation_required",
    icon: ShieldAlert,
  },
  invalid: {
    bg: "bg-[#311518]",
    border: "border-[#7A2D33]",
    text: "text-[#EF6767]",
    label: "invalid",
    icon: ShieldAlert,
  },
  unavailable: {
    bg: "bg-[#311518]",
    border: "border-[#7A2D33]",
    text: "text-[#EF6767]",
    label: "unavailable",
    icon: ShieldAlert,
  },
  superseded: {
    bg: "bg-[#16211D]",
    border: "border-[#2D423A]",
    text: "text-[#9AB4AA]",
    label: "superseded",
    icon: Archive,
  },
  archived: {
    bg: "bg-[#16211D]",
    border: "border-[#2D423A]",
    text: "text-[#9AB4AA]",
    label: "archived",
    icon: Archive,
  },
};

export function StatusBadge({ status }: { status: string }) {
  const cfg = STYLES[status] ?? {
    bg: "bg-[#16211D]",
    border: "border-[#2D423A]",
    text: "text-[#D4E4DD]",
    label: status,
    icon: Clock,
  };
  const Icon = cfg.icon;
  return (
    <span
      className={`inline-flex items-center gap-1.5 rounded-md border px-2 py-0.5 font-mono text-xs font-medium ${cfg.bg} ${cfg.border} ${cfg.text}`}
    >
      <Icon className="h-3.5 w-3.5 shrink-0" aria-hidden="true" />
      <span>{cfg.label}</span>
    </span>
  );
}
