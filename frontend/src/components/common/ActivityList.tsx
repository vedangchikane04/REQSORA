import { History } from "lucide-react";
import { formatDateTime, formatEnumLabel } from "@/lib/utils";
import type { AuditLog } from "@/types/api";

export function ActivityList({
  activities,
  emptyMessage = "No recorded activity yet.",
}: {
  activities: AuditLog[];
  emptyMessage?: string;
}) {
  if (activities.length === 0) {
    return (
      <div className="flex flex-col items-center justify-center rounded-md border border-dashed border-border py-8 text-center">
        <History className="mb-2 h-5 w-5 text-muted-foreground" />
        <p className="text-sm text-muted-foreground">{emptyMessage}</p>
      </div>
    );
  }

  return (
    <ul className="divide-y divide-border">
      {activities.map((item) => {
        const metaTitle =
          (item.metadata?.name as string | undefined) ||
          (item.metadata?.title as string | undefined) ||
          (item.metadata?.requirement_code as string | undefined);
        return (
          <li key={item.id} className="flex items-start justify-between gap-4 py-3 first:pt-0 last:pb-0">
            <div className="min-w-0">
              <p className="text-sm font-medium text-foreground">
                {formatEnumLabel(item.action)}
                {metaTitle ? (
                  <span className="ml-1.5 font-normal text-muted-foreground">
                    · {metaTitle}
                  </span>
                ) : null}
              </p>
              <p className="mt-0.5 text-xs text-muted-foreground">
                {item.actor_name || item.actor_type} · {formatEnumLabel(item.entity_type)}
              </p>
            </div>
            <span className="shrink-0 text-xs text-muted-foreground">
              {formatDateTime(item.created_at)}
            </span>
          </li>
        );
      })}
    </ul>
  );
}
