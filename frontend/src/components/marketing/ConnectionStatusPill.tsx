import { cn } from "@/lib/utils";
import type { ConnectionStatusLabel } from "@/lib/connection-status";

const PILL_STYLES: Record<
  ConnectionStatusLabel,
  { light: string; dark: string; dot: string }
> = {
  "Connected · Healthy": {
    light: "border-emerald-200 bg-emerald-50 text-emerald-700 dark:border-emerald-500/30 dark:bg-emerald-500/15 dark:text-emerald-300",
    dark: "border-emerald-500/30 bg-emerald-500/15 text-emerald-300",
    dot: "bg-emerald-400",
  },
  Connected: {
    light: "border-emerald-200/80 bg-emerald-50/70 text-emerald-700 dark:border-emerald-500/25 dark:bg-emerald-500/10 dark:text-emerald-300",
    dark: "border-emerald-500/25 bg-emerald-500/10 text-emerald-300",
    dot: "bg-emerald-400",
  },
  "Available to connect": {
    light: "border-blue-200 bg-blue-50 text-blue-700 dark:border-indigo-400/35 dark:bg-indigo-500/15 dark:text-indigo-200",
    dark: "border-indigo-400/35 bg-indigo-500/15 text-indigo-200",
    dot: "bg-indigo-400",
  },
  Connecting: {
    light: "border-blue-200 bg-blue-50 text-blue-700 dark:border-indigo-400/35 dark:bg-indigo-500/15 dark:text-indigo-200",
    dark: "border-indigo-400/35 bg-indigo-500/15 text-indigo-200",
    dot: "bg-indigo-400 reqsora-subtle-pulse",
  },
  Syncing: {
    light: "border-indigo-200 bg-indigo-50 text-indigo-700 dark:border-violet-400/35 dark:bg-violet-500/15 dark:text-violet-200",
    dark: "border-violet-400/35 bg-violet-500/15 text-violet-200",
    dot: "bg-violet-400 reqsora-subtle-pulse",
  },
  "Setup required": {
    light: "border-amber-200 bg-amber-50 text-amber-800 dark:border-amber-400/30 dark:bg-amber-500/10 dark:text-amber-200",
    dark: "border-amber-400/30 bg-amber-500/10 text-amber-200",
    dot: "bg-amber-400",
  },
  "Action required": {
    light: "border-red-200 bg-red-50 text-red-700 dark:border-rose-500/35 dark:bg-rose-500/15 dark:text-rose-200",
    dark: "border-rose-500/35 bg-rose-500/15 text-rose-200",
    dot: "bg-rose-400",
  },
  Disconnected: {
    light: "border-slate-200 bg-slate-100 text-slate-600 dark:border-white/15 dark:bg-white/5 dark:text-slate-300",
    dark: "border-white/15 bg-white/5 text-slate-300",
    dot: "bg-slate-400",
  },
};

export function ConnectionStatusPill({
  status,
  tone = "dark",
  className,
}: {
  status: ConnectionStatusLabel;
  tone?: "light" | "dark";
  className?: string;
}) {
  const style = PILL_STYLES[status];
  return (
    <span
      className={cn(
        "inline-flex items-center gap-1.5 rounded-full border px-2.5 py-0.5 text-[11px] font-medium tracking-tight",
        tone === "dark" ? style.dark : style.light,
        className
      )}
    >
      <span className={cn("h-1.5 w-1.5 rounded-full", style.dot)} aria-hidden="true" />
      {status}
    </span>
  );
}
