import { useState } from "react";
import { useForm } from "react-hook-form";
import { zodResolver } from "@hookform/resolvers/zod";
import { Link, useNavigate } from "react-router-dom";
import { z } from "zod";
import { toast } from "sonner";
import { ReqsoraMark } from "@/components/common/ReqsoraLogo";
import { Button } from "@/components/ui/button";
import { Card, CardContent, CardDescription, CardHeader, CardTitle } from "@/components/ui/card";
import { Input } from "@/components/ui/input";
import { Label } from "@/components/ui/label";
import { useAuth } from "@/context/AuthContext";
import { getApiErrorMessage } from "@/lib/api-client";

const registerSchema = z.object({
  full_name: z.string().min(2, "Full name must be at least 2 characters."),
  email: z.string().email("Enter a valid work email address."),
  organization_name: z
    .string()
    .min(2, "Organization name must be at least 2 characters.")
    .max(150),
  password: z.string().min(8, "Password must be at least 8 characters."),
});

type RegisterFormValues = z.infer<typeof registerSchema>;

export function RegisterPage() {
  const { register: registerAccount } = useAuth();
  const navigate = useNavigate();
  const [serverError, setServerError] = useState<string | null>(null);

  const {
    register,
    handleSubmit,
    formState: { errors, isSubmitting },
  } = useForm<RegisterFormValues>({
    resolver: zodResolver(registerSchema),
  });

  const onSubmit = async (values: RegisterFormValues) => {
    setServerError(null);
    try {
      await registerAccount(values);
      toast.success("Account and organization workspace created.");
      navigate("/app", { replace: true });
    } catch (err) {
      const msg = getApiErrorMessage(err, "Unable to create account.");
      setServerError(msg);
      toast.error(msg);
    }
  };

  return (
    <div className="flex min-h-[calc(100vh-10rem)] items-center justify-center bg-[radial-gradient(ellipse_at_top,_rgba(99,102,241,0.22),_transparent_60%),#070512] px-4 py-14 text-slate-100">
      <Card className="reqsora-panel-enter w-full max-w-md rounded-2xl border-white/[0.12] bg-[#0e0b1e] text-slate-100 shadow-2xl">
        <CardHeader className="space-y-2.5">
          <ReqsoraMark className="h-10 w-10 shadow-[0_0_24px_-6px_rgba(99,102,241,0.65)]" />
          <CardTitle className="text-xl font-semibold text-white">
            Create your REQSORA workspace
          </CardTitle>
          <CardDescription className="text-slate-400">
            Register your account and provision a tenant-isolated organization workspace.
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
              <Label htmlFor="full_name" className="text-slate-300">
                Full Name
              </Label>
              <Input
                id="full_name"
                placeholder="Alex Morgan"
                className="border-white/15 bg-[#080614] text-white placeholder:text-slate-500 focus-visible:ring-indigo-500"
                {...register("full_name")}
              />
              {errors.full_name && (
                <p className="text-xs text-rose-300">{errors.full_name.message}</p>
              )}
            </div>

            <div className="space-y-1.5">
              <Label htmlFor="organization_name" className="text-slate-300">
                Organization Name
              </Label>
              <Input
                id="organization_name"
                placeholder="Acme Software Engineering"
                className="border-white/15 bg-[#080614] text-white placeholder:text-slate-500 focus-visible:ring-indigo-500"
                {...register("organization_name")}
              />
              {errors.organization_name && (
                <p className="text-xs text-rose-300">{errors.organization_name.message}</p>
              )}
            </div>

            <div className="space-y-1.5">
              <Label htmlFor="email" className="text-slate-300">
                Work Email
              </Label>
              <Input
                id="email"
                type="email"
                autoComplete="email"
                placeholder="alex@company.com"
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
                autoComplete="new-password"
                placeholder="Minimum 8 characters"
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
              {isSubmitting ? "Creating workspace..." : "Create Account"}
            </Button>
          </form>

          <p className="mt-5 text-center text-sm text-slate-400">
            Already have an account?{" "}
            <Link to="/login" className="font-medium text-indigo-300 hover:text-indigo-200 hover:underline">
              Sign in
            </Link>
          </p>
        </CardContent>
      </Card>
    </div>
  );
}
