import { useEffect, useRef, useState } from "react";
import { Link, useNavigate, useSearchParams } from "react-router-dom";
import { AlertCircle, CheckCircle2, Loader2 } from "lucide-react";
import { useQueryClient } from "@tanstack/react-query";
import { Button } from "@/components/ui/button";
import { Card, CardContent, CardDescription, CardHeader, CardTitle } from "@/components/ui/card";
import { getApiErrorMessage } from "@/lib/api-client";
import { integrationsService } from "@/services/integrationsService";

export function OAuthProviderCallbackPage({
  provider,
}: {
  provider: "jira" | "slack" | "google-drive";
}) {
  const [searchParams] = useSearchParams();
  const navigate = useNavigate();
  const queryClient = useQueryClient();
  const startedRef = useRef(false);

  const [status, setStatus] = useState<"processing" | "success" | "error">("processing");
  const [message, setMessage] = useState(`Finalizing ${provider.toUpperCase()} authorization...`);

  useEffect(() => {
    if (startedRef.current) return;
    startedRef.current = true;

    const code = searchParams.get("code");
    const state = searchParams.get("state");
    const errParam = searchParams.get("error");

    if (errParam) {
      setStatus("error");
      setMessage(`Authorization cancelled or denied: ${errParam}`);
      return;
    }
    if (!code || !state) {
      setStatus("error");
      setMessage("Missing OAuth code or state parameter.");
      return;
    }

    const complete =
      provider === "jira"
        ? integrationsService.completeJiraCallback({ code, state })
        : provider === "slack"
          ? integrationsService.completeSlackCallback({ code, state })
          : integrationsService.completeDriveCallback({ code, state });

    complete
      .then(() => {
        queryClient.invalidateQueries({ queryKey: [`${provider}-status`] });
        queryClient.invalidateQueries({ queryKey: ["dashboard"] });
        setStatus("success");
        setMessage(`${provider.toUpperCase()} workspace connected successfully.`);
        setTimeout(() => navigate(`/app/integrations?tab=${provider}`, { replace: true }), 1000);
      })
      .catch((err) => {
        setStatus("error");
        setMessage(getApiErrorMessage(err, `Failed to complete ${provider} OAuth.`));
      });
  }, [navigate, provider, queryClient, searchParams]);

  return (
    <div className="mx-auto max-w-lg py-12">
      <Card>
        <CardHeader>
          <CardTitle className="flex items-center gap-2">
            {status === "processing" && <Loader2 className="h-5 w-5 animate-spin text-primary" />}
            {status === "success" && <CheckCircle2 className="h-5 w-5 text-emerald-600" />}
            {status === "error" && <AlertCircle className="h-5 w-5 text-destructive" />}
            {provider.toUpperCase()} Integration Authorization
          </CardTitle>
          <CardDescription>Completing OAuth 2.0 handshake with REQSORA.</CardDescription>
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
