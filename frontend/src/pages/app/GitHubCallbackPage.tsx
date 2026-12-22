import { useEffect, useRef, useState } from "react";
import { Link, useNavigate, useSearchParams } from "react-router-dom";
import { AlertCircle, CheckCircle2, Loader2 } from "lucide-react";
import { useQueryClient } from "@tanstack/react-query";
import { Button } from "@/components/ui/button";
import { Card, CardContent, CardDescription, CardHeader, CardTitle } from "@/components/ui/card";
import { getApiErrorMessage } from "@/lib/api-client";
import { githubService } from "@/services/githubService";

export function GitHubCallbackPage() {
  const [searchParams] = useSearchParams();
  const navigate = useNavigate();
  const queryClient = useQueryClient();
  const startedRef = useRef(false);

  const [status, setStatus] = useState<"processing" | "success" | "error">("processing");
  const [message, setMessage] = useState("Finalizing GitHub App installation...");

  useEffect(() => {
    if (startedRef.current) return;
    startedRef.current = true;

    const rawInstId = searchParams.get("installation_id");
    const state = searchParams.get("state");
    const setupAction = searchParams.get("setup_action");
    const code = searchParams.get("code");

    if (!rawInstId || !state) {
      setStatus("error");
      setMessage("Missing installation_id or state parameter from GitHub callback.");
      return;
    }

    const installationId = Number(rawInstId);
    if (!Number.isInteger(installationId) || installationId <= 0) {
      setStatus("error");
      setMessage("Invalid GitHub installation_id received.");
      return;
    }

    githubService
      .completeCallback({
        installation_id: installationId,
        setup_action: setupAction,
        state,
        code,
      })
      .then((res) => {
        queryClient.invalidateQueries({ queryKey: ["github-status"] });
        queryClient.invalidateQueries({ queryKey: ["github-repositories"] });
        setStatus("success");
        setMessage(
          `Connected ${res.installation.account_login} with ${res.repositories.length} accessible repository(ies).`
        );
        setTimeout(() => navigate("/app/integrations", { replace: true }), 1200);
      })
      .catch((err) => {
        setStatus("error");
        setMessage(getApiErrorMessage(err, "Failed to verify GitHub App installation."));
      });
  }, [navigate, queryClient, searchParams]);

  return (
    <div className="mx-auto max-w-lg py-12">
      <Card>
        <CardHeader>
          <CardTitle className="flex items-center gap-2">
            {status === "processing" && <Loader2 className="h-5 w-5 animate-spin text-primary" />}
            {status === "success" && <CheckCircle2 className="h-5 w-5 text-emerald-600" />}
            {status === "error" && <AlertCircle className="h-5 w-5 text-destructive" />}
            GitHub App Authorization
          </CardTitle>
          <CardDescription>
            Completing secure installation handshake with REQSORA.
          </CardDescription>
        </CardHeader>
        <CardContent className="space-y-4">
          <p className="text-sm text-foreground">{message}</p>
          <Link to="/app/integrations">
            <Button variant={status === "error" ? "default" : "outline"}>
              Return to Integrations
            </Button>
          </Link>
        </CardContent>
      </Card>
    </div>
  );
}
