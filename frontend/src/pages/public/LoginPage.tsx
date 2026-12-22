import { useState } from "react";
import { useForm } from "react-hook-form";
import { zodResolver } from "@hookform/resolvers/zod";
import { Link, useLocation, useNavigate } from "react-router-dom";
import { z } from "zod";
import { toast } from "sonner";
import { ReqsoraMark } from "@/components/common/ReqsoraLogo";
import { Button } from "@/components/ui/button";
import { Card, CardContent, CardDescription, CardHeader, CardTitle } from "@/components/ui/card";
import { Input } from "@/components/ui/input";
import { Label } from "@/components/ui/label";
import { useAuth } from "@/context/AuthContext";
import { getApiErrorMessage } from "@/lib/api-client";

const loginSchema = z.object({
  email: z.string().email("Enter a valid email address."),
  password: z.string().min(1, "Password is required."),
});

type LoginFormValues = z.infer<typeof loginSchema>;

export function LoginPage() {
  const { login } = useAuth();
  const navigate = useNavigate();
  const location = useLocation();
  const [serverError, setServerError] = useState<string | null>(null);

  const from = (location.state as { from?: { pathname?: string } } | null)?.from?.pathname || "/app";

  const {
    register,
    handleSubmit,
    formState: { errors, isSubmitting },
  } = useForm<LoginFormValues>({
    resolver: zodResolver(loginSchema),
  });

  const onSubmit = async (values: LoginFormValues) => {
    setServerError(null);
    try {
      await login(values);
      toast.success("Signed in to REQSORA.");
      navigate(from, { replace: true });
    } catch (err) {
      const msg = getApiErrorMessage(err, "Unable to sign in.");
      setServerError(msg);
      toast.error(msg);
    }
  };

  return (
    <div className="flex min-h-[calc(100vh-10rem)] items-center justify-center bg-[radial-gradient(ellipse_at_top,_rgba(99,102,241,0.22),_transparent_60%),#070512] px-4 py-14 text-slate-100">
      <Card className="reqsora-panel-enter w-full max-w-md rounded-2xl border-white/[0.12] bg-[#0e0b1e] text-slate-100 shadow-2xl">
        <CardHeader className="space-y-2.5">
          <ReqsoraMark className="h-10 w-10 shadow-[0_0_24px_-6px_rgba(99,102,241,0.65)]" />
          <CardTitle className="text-xl font-semibold text-white">Sign in to REQSORA</CardTitle>
          <CardDescription className="text-slate-400">
            Access your organization&apos;s projects, requirements, and delivery audit trail.
          </CardDescription>
        </CardHeader>
        <CardContent>
          <form onSubmit={handleSubmit(onSubmit)} className="space-y-4" noValidate>
            {serverError && (
              <div className="rounded-lg border border-rose-500/35 bg-rose-500/10 px-3 py-2 text-sm text-rose-200">
                {serverError}
              </div>
            )}

            <div className="space-y-1.5">
              <Label htmlFor="email" className="text-slate-300">
                Work Email
              </Label>
              <Input
                id="email"
                type="email"
                autoComplete="email"
                placeholder="name@company.com"
                className="border-white/15 bg-[#080614] text-white placeholder:text-slate-500 focus-visible:ring-indigo-500"
                {...register("email")}
              />
              {errors.email && (
                <p className="text-xs text-rose-300">{errors.email.message}</p>
              )}
            </div>

            <div className="space-y-1.5">
              <Label htmlFor="password" className="text-slate-300">
                Password
              </Label>
              <Input
                id="password"
                type="password"
                autoComplete="current-password"
                placeholder="••••••••"
                className="border-white/15 bg-[#080614] text-white placeholder:text-slate-500 focus-visible:ring-indigo-500"
                {...register("password")}
              />
              {errors.password && (
                <p className="text-xs text-rose-300">{errors.password.message}</p>
              )}
            </div>

            <Button
              type="submit"
              className="w-full rounded-full bg-indigo-600 text-white shadow-[0_0_28px_-4px_rgba(99,102,241,0.8)] hover:bg-indigo-500"
              disabled={isSubmitting}
            >
              {isSubmitting ? "Signing in..." : "Sign In"}
            </Button>
          </form>

          <p className="mt-5 text-center text-sm text-slate-400">
            Don&apos;t have an account?{" "}
            <Link to="/register" className="font-medium text-indigo-300 hover:text-indigo-200 hover:underline">
              Create your workspace
            </Link>
          </p>
        </CardContent>
      </Card>
    </div>
  );
}
