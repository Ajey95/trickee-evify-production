"use client";

import { useEffect, useRef, useState } from "react";
import Link from "next/link";
import { useRouter } from "next/navigation";
import { useAuth } from "@/components/AuthProvider";
import { fetcher, resetApiClientState } from "@/lib/api";
import { writeAuthSession } from "@/lib/auth-storage";

export default function EmiDemoLogin() {
  const router = useRouter();
  const { refreshUser } = useAuth();
  const [email, setEmail] = useState("emi.demo@showcase.example.com"),
    [password, setPassword] = useState("");
  const [error, setError] = useState(""),
    [busy, setBusy] = useState(false);
  const locked = useRef(false);
  const live = useRef(true);
  useEffect(() => {
    live.current = true;
    return () => {
      live.current = false;
    };
  }, []);
  if (
    (process.env.NODE_ENV === "production" && process.env.NEXT_PUBLIC_FOUNDER_DEMO !== "true") ||
    process.env.NEXT_PUBLIC_FINANCE_DEMO_LOGIN !== "true"
  )
    return (
      <main className="mx-auto max-w-lg p-8">
        <h1>Demo login unavailable</h1>
        <Link href="/login">Continue to Google sign-in</Link>
      </main>
    );
  return (
    <main className="grid min-h-screen place-items-center bg-bg-primary p-6 text-text-primary">
      <section className="w-full max-w-md rounded-2xl border border-bg-border bg-bg-card p-8">
        <p className="text-sm font-semibold text-accent-teal">TRICKEE · EMI</p>
        <h1 className="mt-3 text-3xl font-semibold">Finance demo login</h1>
        <p className="mt-3 text-sm text-text-dim">
          Explore the working finance dashboard, due-date alerts, calculation
          evidence, email preferences and CSV reports. Repayment examples are
          labelled demonstrations.
        </p>
        <form
          className="mt-6 space-y-4"
          onSubmit={async (e) => {
            e.preventDefault();
            if (locked.current) return;
            locked.current = true;
            setBusy(true);
            setError("");
            try {
              const result = await fetcher<{
                access_token: string;
                expires_in_seconds: number;
              }>("/auth/demo-finance-login", {
                method: "POST",
                body: JSON.stringify({ email, password }),
                cacheTtlMs: 0,
              });
              if (!live.current) return;
              if (!result.success)
                throw new Error(
                  result.error || "Could not sign in to the demo",
                );
              writeAuthSession();
              writeAuthSession(result.data);
              resetApiClientState();
              const user = await refreshUser();
              if (!user)
                throw new Error("Session could not be loaded. Sign in again.");
              if (live.current) {
                setPassword("");
                router.replace("/finance?partner_id=dealer-finance-demo");
              }
            } catch (error) {
              if (live.current)
                setError(
                  error instanceof Error
                    ? error.message
                    : "Demo sign-in failed",
                );
            } finally {
              locked.current = false;
              if (live.current) setBusy(false);
            }
          }}
        >
          <label className="block text-sm">
            Demo email
            <input
              required
              type="email"
              autoComplete="username"
              value={email}
              onChange={(e) => setEmail(e.target.value)}
              className="mt-2 w-full rounded-lg border border-bg-border bg-bg-primary px-3 py-3"
            />
          </label>
          <label className="block text-sm">
            Password
            <input
              required
              type="password"
              autoComplete="current-password"
              maxLength={256}
              value={password}
              onChange={(e) => setPassword(e.target.value)}
              className="mt-2 w-full rounded-lg border border-bg-border bg-bg-primary px-3 py-3"
            />
          </label>
          {error && (
            <p role="alert" className="text-sm text-accent-red">
              {error}
            </p>
          )}
          <button
            disabled={busy}
            type="submit"
            className="min-h-11 w-full rounded-lg bg-accent-teal px-4 py-3 font-semibold text-bg-primary disabled:opacity-50"
          >
            {busy ? "Signing in…" : "Sign in to EMI demo"}
          </button>
        </form>
        <p className="mt-5 text-xs text-text-dim">
          Isolated demonstration. This account has finance access to the demo
          companies, with no administrator or vehicle-control permissions.
        </p>
        <Link
          href="/login"
          className="mt-4 inline-block text-sm text-accent-teal underline"
        >
          Use your approved Google account instead
        </Link>
      </section>
    </main>
  );
}
