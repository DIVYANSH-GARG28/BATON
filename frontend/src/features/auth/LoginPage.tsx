import { zodResolver } from "@hookform/resolvers/zod";
import { ShieldCheck } from "lucide-react";
import { useEffect, useState } from "react";
import { useForm } from "react-hook-form";
import { useNavigate } from "react-router-dom";
import { z } from "zod";
import { ApiError } from "../../api/client";
import { useAuth } from "../../app/AuthContext";
import { ButtonLoader } from "../../design-system/Loaders";

const loginSchema = z.object({
  email: z.string().email("Enter a valid email address"),
  password: z.string().min(1, "Password is required"),
});

type LoginForm = z.infer<typeof loginSchema>;

export function LoginPage() {
  const { login } = useAuth();
  const navigate = useNavigate();
  const [serverError, setServerError] = useState<string | null>(null);

  // Warm the serverless backend while the user is on the login page
  useEffect(() => {
    fetch("/health").catch(() => {});
  }, []);

  const {
    register,
    handleSubmit,
    setValue,
    formState: { errors, isSubmitting },
  } = useForm<LoginForm>({
    resolver: zodResolver(loginSchema),
  });

  const onSubmit = async (data: LoginForm) => {
    setServerError(null);
    try {
      await login(data.email, data.password);
      navigate("/overview");
    } catch (err) {
      setServerError(err instanceof ApiError ? err.message : "Unable to sign in");
    }
  };

  return (
    <div className="min-h-screen flex items-center justify-center bg-[#17242B] px-4">
      <div className="w-full max-w-md bg-white rounded-lg border border-slate-200 p-6 md:p-8 shadow-sm">
        <div className="flex items-center gap-3 mb-6">
          <div className="h-10 w-10 rounded bg-[#0E9F8A]/10 text-[#0E9F8A] flex items-center justify-center">
            <ShieldCheck className="h-6 w-6" />
          </div>
          <div>
            <h1 className="text-xl font-semibold text-[#17242B]">BATON 2.0</h1>
            <p className="text-xs text-[#627179]">
              Battery Accountability &amp; Transfer Operations Network
            </p>
          </div>
        </div>

        {serverError && (
          <div
            role="alert"
            className="mb-4 rounded border border-[#C84646]/30 bg-[#C84646]/10 px-3 py-2 text-sm text-[#C84646]"
          >
            {serverError}
          </div>
        )}

        <form onSubmit={handleSubmit(onSubmit)} className="space-y-4">
          <div>
            <label htmlFor="email" className="block text-sm font-medium text-[#17242B] mb-1">
              Work Email
            </label>
            <input
              id="email"
              type="email"
              autoComplete="email"
              {...register("email")}
              className="w-full rounded border border-slate-300 px-3 py-2 text-sm focus:border-[#0E9F8A] focus:outline-none"
              placeholder="operator@company.in"
            />
            {errors.email && (
              <p className="mt-1 text-xs text-[#C84646]">{errors.email.message}</p>
            )}
          </div>

          <div>
            <label htmlFor="password" className="block text-sm font-medium text-[#17242B] mb-1">
              Password
            </label>
            <input
              id="password"
              type="password"
              autoComplete="current-password"
              {...register("password")}
              className="w-full rounded border border-slate-300 px-3 py-2 text-sm focus:border-[#0E9F8A] focus:outline-none"
            />
            {errors.password && (
              <p className="mt-1 text-xs text-[#C84646]">{errors.password.message}</p>
            )}
          </div>

          <button
            type="submit"
            disabled={isSubmitting}
            className="w-full rounded bg-[#0E9F8A] hover:bg-[#08796C] disabled:opacity-50 py-2.5 text-sm font-medium text-white transition-colors"
          >
            {isSubmitting ? <ButtonLoader label="Signing you in..." /> : "Sign in"}
          </button>

          <button
            type="button"
            onClick={() => navigate("/demo")}
            className="w-full rounded bg-[#17242B] hover:bg-[#20323A] py-2.5 text-sm font-medium text-white transition-colors"
          >
            Start Guided Demo (Judges)
          </button>

          <button
            type="button"
            onClick={() => {
              setValue("email", "demo@baton.in");
              setValue("password", "DemoPassword123!");
            }}
            className="w-full rounded border border-slate-300 bg-slate-50 hover:bg-slate-100 py-2 text-xs font-medium text-[#17242B]"
          >
            Fill Demo Account (Synthetic Staging Data)
          </button>
        </form>
      </div>
    </div>
  );
}
