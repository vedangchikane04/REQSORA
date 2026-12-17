import { Badge, type BadgeProps } from "@/components/ui/badge";
import { formatEnumLabel } from "@/lib/utils";

const STATUS_VARIANTS: Record<string, BadgeProps["variant"]> = {
  ACTIVE: "info",
  VERIFIED: "success",
  COMPLETED: "success",
  EVIDENCE_FOUND: "info",
  NEEDS_VERIFICATION: "warning",
  ON_HOLD: "warning",
  IN_PROGRESS: "default",
  PLANNING: "secondary",
  NOT_STARTED: "secondary",
  BLOCKED: "danger",
  CANCELLED: "danger",
  INCOMPLETE: "danger",
  UNCERTAIN: "warning",
  CRITICAL: "danger",
  HIGH: "warning",
  MEDIUM: "info",
  LOW: "secondary",
};

export function StatusBadge({ value }: { value: string }) {
  const variant = STATUS_VARIANTS[value] ?? "outline";
  return <Badge variant={variant}>{formatEnumLabel(value)}</Badge>;
}
