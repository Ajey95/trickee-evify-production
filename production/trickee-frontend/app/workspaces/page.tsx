"use client";
import Link from "next/link";
import { useEffect } from "react";
import { useRouter } from "next/navigation";
import { useAuth } from "@/components/AuthProvider";
import { canChooseWorkspace, afterLogin, evifyChoiceKey } from "@/lib/workspaces";
import { ChartNoAxesCombined, Truck } from "lucide-react";

export default function Workspaces() {
  const {status, user, signOut} = useAuth();
  const router = useRouter();
  useEffect(() => {
    if (status === "unauthenticated") router.replace("/login");
    if (user && !canChooseWorkspace(user)) router.replace(afterLogin(user));
  }, [status,user,router]);
  if (!user || !canChooseWorkspace(user)) return <main className="p-8">Checking workspace access…</main>;
  const card = "group rounded-2xl border border-white/15 bg-[#101c24] p-7 text-left hover:border-accent-teal focus-visible:outline-accent-teal";
  return <main className="grid min-h-screen place-items-center bg-[#050b10] px-6 text-white">
    <section className="w-full max-w-3xl">
      <div className="mb-8 flex items-center justify-between"><span className="font-bold tracking-widest text-accent-teal">TRICKEE</span><button onClick={() => void signOut()}>Sign out</button></div>
      <h1 className="text-4xl font-semibold tracking-tight">Choose a workspace</h1>
      <p className="mt-3 text-text-dim">Signed in as {user.full_name || user.email}</p>
      <div className="mt-8 grid gap-4 sm:grid-cols-2">
        <button className={card} onClick={() => { sessionStorage.setItem(evifyChoiceKey(user.id), "1"); router.push("/fleet"); }}><Truck aria-hidden className="mb-5 text-accent-teal"/><strong className="block text-xl">Evify Fleet</strong><span className="mt-2 block text-sm text-text-dim">Vehicles, trips and fleet operations</span></button>
        <Link className={card} href="/finance-demo"><ChartNoAxesCombined aria-hidden className="mb-5 text-accent-teal"/><strong className="block text-xl">Finance Demo</strong><span className="mt-2 block text-sm text-text-dim">EMI portfolio, account forecasts and reports</span></Link>
      </div>
    </section>
  </main>;
}
