"use client";

import { useCallback, useEffect, useRef, useState } from "react";
import { api, type SignInSession } from "@/lib/api";
import { Button } from "@/components/ui/Button";

export function EmailOtpLogin({ disabled, onSession, onBusyChange }: {
  disabled: boolean;
  onSession: (session: SignInSession) => Promise<void>;
  onBusyChange: (busy: boolean) => void;
}) {
  const [email, setEmail] = useState("");
  const [code, setCode] = useState("");
  const [challenge, setChallenge] = useState<{ id: string; email: string; expires: number; resend: number } | null>(null);
  const [busy, setBusy] = useState(false);
  const [verified, setVerified] = useState(false);
  const [error, setError] = useState("");
  const [message, setMessage] = useState("");
  const [clock, setClock] = useState(0);
  const generation = useRef(0);
  const active = useRef(false);
  const pending = useRef<AbortController | null>(null);
  const codeInput = useRef<HTMLInputElement>(null);
  const cancelPending = useCallback(() => { generation.current++; pending.current?.abort(); }, []);

  useEffect(() => {
    active.current = true;
    return () => { active.current = false; cancelPending(); };
  }, [cancelPending]);
  useEffect(() => {
    if (!challenge || verified) return;
    codeInput.current?.focus();
    const timer = window.setInterval(() => setClock(Date.now()), 1000);
    return () => window.clearInterval(timer);
  }, [challenge, verified]);

  const changeBusy = (value: boolean) => { setBusy(value); onBusyChange(value); };
  const send = async () => {
    const current = ++generation.current;
    pending.current?.abort();
    const controller = new AbortController(); pending.current = controller;
    changeBusy(true); setError(""); setMessage("");
    const address = (challenge?.email || email).trim().toLowerCase();
    const requestedAt = Date.now();
    try {
      const result = await api.auth.requestEmailOtp(address, controller.signal);
      if (!active.current || current !== generation.current) return;
      if (!result.success) { setError(result.error || "Could not request a sign-in code."); return; }
      const now = Date.now(); setClock(now); setCode("");
      setChallenge({ id: result.data.challenge_id, email: address,
        expires: requestedAt + result.data.expires_in_seconds * 1000, resend: now + result.data.resend_after_seconds * 1000 });
      setMessage(result.data.message);
    } catch {
      if (active.current && current === generation.current) setError("Could not request a code. Please try again.");
    } finally {
      if (active.current && current === generation.current) changeBusy(false);
    }
  };
  const verify = async () => {
    if (!challenge) return;
    const current = ++generation.current;
    const controller = new AbortController(); pending.current?.abort(); pending.current = controller;
    changeBusy(true); setError("");
    try {
      const result = await api.auth.verifyEmailOtp(challenge.email, challenge.id, code, controller.signal);
      if (!active.current || current !== generation.current) return;
      if (!result.success || !result.data?.access_token) { setError(result.error || "The code could not be verified."); return; }
      setCode(""); setVerified(true); setMessage("Code verified.");
      await onSession(result.data);
    } catch {
      if (active.current && current === generation.current) setError("Could not verify the code. Please try again.");
    } finally {
      if (active.current && current === generation.current) changeBusy(false);
    }
  };
  const reset = () => {
    cancelPending(); changeBusy(false);
    setChallenge(null); setCode(""); setError(""); setMessage(""); setVerified(false);
  };
  const seconds = challenge ? Math.max(0, Math.ceil((challenge.expires - clock) / 1000)) : 0;
  const resend = challenge ? Math.max(0, Math.ceil((challenge.resend - clock) / 1000)) : 0;
  const inputClass = "mt-2 w-full rounded-lg border border-bg-border bg-bg-primary px-3 py-2.5 text-base text-text-primary";

  return <section className="mt-6 border-t border-white/10 pt-5" aria-label="Email code sign-in">
    <h3 className="text-sm font-semibold">Or sign in with an email code</h3>
    <p className="mt-2 text-xs leading-5 text-text-dim">For approved fleet and driver accounts. No Google account or password required. Administrator and Finance accounts continue to use Google.</p>
    <form className="mt-4 space-y-4" onSubmit={event => { event.preventDefault(); if (!busy && !disabled && !verified) void (challenge ? verify() : send()); }}>
      {!challenge ? <>
        <label className="block text-sm">Work email
          <input type="email" autoComplete="email" required maxLength={254} value={email} disabled={busy || disabled}
            onChange={event => setEmail(event.target.value)} className={inputClass} />
        </label>
        <Button type="submit" disabled={busy || disabled} className="w-full">{busy ? "Requesting code…" : "Send sign-in code"}</Button>
      </> : <>
        <p className="break-all text-sm text-text-dim">Code requested for {challenge.email}</p>
        <label className="block text-sm">6-digit sign-in code
          <input ref={codeInput} type="text" inputMode="numeric" autoComplete="one-time-code" required pattern="[0-9]{6}" maxLength={6}
            value={code} disabled={busy || disabled || verified} aria-describedby="otp-expiry"
            onChange={event => setCode(event.target.value.replace(/[^0-9]/g, "").slice(0, 6))} className={inputClass} />
        </label>
        <p id="otp-expiry" className="text-xs text-text-dim">{verified ? "Sign-in verified." : seconds ? `Expires in ${Math.floor(seconds / 60)}:${String(seconds % 60).padStart(2, "0")}. Only the latest code works.` : "Code expired. Request a new code."}</p>
        <Button type="submit" disabled={busy || disabled || verified || !seconds || code.length !== 6} className="w-full">{busy ? "Please wait…" : "Verify and sign in"}</Button>
        <div className="flex flex-wrap gap-4 text-sm">
          <button type="button" onClick={() => void send()} disabled={busy || disabled || verified || resend > 0} className="text-accent-teal disabled:opacity-50">{resend ? `Resend code in ${resend}s` : "Resend code"}</button>
          <button type="button" onClick={reset} disabled={disabled || verified} className="text-text-dim">Use a different email</button>
        </div>
      </>}
      {message && <p role="status" className="text-sm text-text-dim">{message}</p>}
      {error && <p role="alert" className="text-sm text-accent-red">{error}</p>}
    </form>
  </section>;
}
