import React from "react";
import type { LucideIcon } from "lucide-react";
import { Card } from "@/components/ui/card";

interface EmptyStateProps {
  icon: LucideIcon;
  title: string;
  description: string;
  badge?: string;
  action?: React.ReactNode;
}

export function EmptyState({ icon: Icon, title, description, badge, action }: EmptyStateProps) {
  return (
    <Card className="flex flex-col items-center justify-center border-dashed px-6 py-12 text-center">
      <div className="mb-3 flex h-11 w-11 items-center justify-center rounded-lg border border-border bg-muted/60 text-muted-foreground">
        <Icon className="h-5 w-5" />
      </div>
      {badge && (
        <span className="mb-2 rounded-full border border-border bg-muted px-2.5 py-0.5 text-[11px] font-medium uppercase tracking-wider text-muted-foreground">
          {badge}
        </span>
      )}
      <h3 className="text-base font-semibold text-foreground">{title}</h3>
      <p className="mt-1.5 max-w-md text-sm text-muted-foreground">{description}</p>
      {action && <div className="mt-5">{action}</div>}
    </Card>
  );
}
