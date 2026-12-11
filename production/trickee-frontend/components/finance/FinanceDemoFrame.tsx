"use client";
import Link from "next/link";
import { useCallback, useEffect, useRef, useState } from "react";
import { useRouter } from "next/navigation";
import { useAuth } from "@/components/AuthProvider";
import { api } from "@/lib/api";
import { readAccessToken } from "@/lib/auth-storage";
import { afterLogin, canChooseWorkspace, financeOrigin } from "@/lib/workspaces";

export function FinanceDemoFrame({separateLogin = false}: {separateLogin?: boolean}) {
  const {user,status,signOut} = useAuth();
  const router = useRouter();
  const frame = useRef<HTMLIFrameElement>(null);
  const [attempt,retry] = useState(0);
  const [error,setError] = useState("");
  const [ready,setReady] = useState(false);
  useEffect(() => {
    if (separateLogin && user) void signOut();
    if (!separateLogin && status === "unauthenticated") router.replace("/login");
    if (!separateLogin && user && !canChooseWorkspace(user)) router.replace(afterLogin(user));
  },[separateLogin,user,status,signOut,router]);
  const allowed = separateLogin ? status === "unauthenticated" : status === "authenticated" && canChooseWorkspace(user);
  const launch = useCallback(async (target: Window, active: () => boolean) => {
    if (separateLogin) { target.postMessage({type:"finance-login"},financeOrigin); return; }
    const profile = await api.auth.me();
    if (!profile.success || !readAccessToken()) throw new Error("Your Trickee session has expired. Sign in again.");
    const response = await fetch("/api/finance-demo/session",{method:"POST",headers:{Authorization:"Bearer " + readAccessToken()},cache:"no-store"});
    const session = await response.json();
    if (!response.ok) throw new Error(session.error || "Finance demo sign-in failed.");
    if (active()) target.postMessage({type:"finance-session",token:session.token,lifetime:session.lifetime},financeOrigin);
  },[separateLogin]);
  useEffect(() => {
    if (!allowed) return;
    let active = true;
    let started = false;
    const timeout = window.setTimeout(() => setError("The finance workspace took too long to respond."),30000);
    const handle = (e: MessageEvent) => {
      if (started || e.origin !== financeOrigin || e.source !== frame.current?.contentWindow || e.data !== "finance-ready") return;
      started = true;
      const target = frame.current!.contentWindow!;
      void launch(target,() => active).then(() => { if (active) setReady(true); }).catch(err => { if (active) setError(err.message); }).finally(() => clearTimeout(timeout));
    };
    window.addEventListener("message",handle);
    frame.current!.src = financeOrigin + "/workspace-entry";
    return () => { active = false; clearTimeout(timeout); window.removeEventListener("message",handle); };
  },[allowed,attempt,launch]);
  return <main className="flex h-dvh flex-col bg-[#071016] text-white">
    <header className="flex items-center justify-between gap-5 border-b border-white/10 px-5 py-3 text-sm"><span><b className="tracking-wider text-accent-teal">TRICKEE</b> &nbsp; Finance Demo</span>
    <Link href={separateLogin ? "/login" : "/workspaces"}>{separateLogin ? "Main sign-in" : "Switch workspace"}</Link></header>
    {error ? <div className="m-auto p-6" role="alert">{error} <button className="ml-3 underline" onClick={() => {setError("");setReady(false);retry(n=>n+1);}}>Retry</button></div> :
    <>{!ready && <p className="px-5 py-2 text-sm" role="status">Opening finance workspace…</p>}
    {allowed && <iframe title="Trickee EMI finance workspace" className="min-h-0 w-full flex-1 border-0" ref={frame} referrerPolicy="no-referrer"/>}</>}
  </main>;
}
