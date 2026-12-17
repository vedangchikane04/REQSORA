import { Link } from "react-router-dom";
import type { LucideIcon } from "lucide-react";
import { EmptyState } from "@/components/common/EmptyState";
import { Button } from "@/components/ui/button";

interface FutureModulePageProps {
  title: string;
  subtitle: string;
  icon: LucideIcon;
  description: string;
}

export function FutureModulePage({
  title,
  subtitle,
  icon,
  description,
}: FutureModulePageProps) {
  return (
    <div className="space-y-6">
      <div>
        <h1 className="text-2xl font-bold tracking-tight">{title}</h1>
        <p className="mt-0.5 text-sm text-muted-foreground">{subtitle}</p>
      </div>

      <EmptyState
        icon={icon}
        badge="Scheduled · Phase 2"
        title={`${title} Engine Not Enabled Yet`}
        description={description}
        action={
          <Link to="/app/projects">
            <Button variant="outline">Return to Active Projects</Button>
          </Link>
        }
      />
    </div>
  );
}
