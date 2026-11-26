"use client";
import { useState,useEffect } from "react";
import Link from "next/link";
import { useRouter } from "next/navigation";
import { ShieldCheck,ArrowRight } from "lucide-react";
import { createClient,isSupabaseConfigured } from "@/utils/supabase/client";
import { writePendingAccessRequest } from "@/lib/pending-access";
import { useAuth } from "@/components/AuthProvider";
import { homeForRole } from "@/lib/roles";
import { inputClass } from "@/components/finance/FinanceWorkspace";

export default function FinanceAccess(){
  const [name,setName]=useState(""),[company,setCompany]=useState(""),[error,setError]=useState(""),[busy,setBusy]=useState(false);
  const {user,status}=useAuth();const router=useRouter();
  useEffect(()=>{if(user&&status==='authenticated')router.replace(homeForRole(user.role));},[user,status,router]);
  async function signIn(e:React.FormEvent){
    e.preventDefault();setBusy(true);setError("");
    try{
      if(!isSupabaseConfigured)throw new Error("Google sign-in is not configured for this environment.");
      writePendingAccessRequest({full_name:name,company,requested_role:'finance_partner'});
      const {error}=await createClient().auth.signInWithOAuth({provider:'google',options:{redirectTo:`${window.location.origin}/auth/callback?next=/login`,queryParams:{prompt:'select_account'}}});
      if(error)throw error;
    }catch(e){setError(e instanceof Error?e.message:'Could not start Google sign-in');setBusy(false);}
  }
  return <main className="grid min-h-screen place-items-center bg-bg-primary px-5 py-12 text-text-primary"><section className="w-full max-w-md rounded-2xl border border-bg-border bg-bg-card p-8"><ShieldCheck size={32} className="mb-6 text-accent-teal"/><h1 className="text-3xl font-semibold tracking-tight">Your finance workspace</h1><p className="mt-3 text-sm leading-6 text-text-dim">Sign in with Google to request access. A Trickee administrator will approve your account and assign your company before portfolio data becomes available.</p><form onSubmit={signIn} className="mt-7 space-y-4"><label className="block text-sm">Your name<input required maxLength={255} className={inputClass+' mt-2'} value={name} onChange={e=>setName(e.target.value)}/></label><label className="block text-sm">Finance company<input required maxLength={255} className={inputClass+' mt-2'} value={company} onChange={e=>setCompany(e.target.value)}/></label>{error&&<p role="alert" className="text-sm text-accent-amber">{error}</p>}<button disabled={busy} className="flex w-full items-center justify-center gap-2 rounded-lg bg-accent-teal py-3 text-sm font-semibold text-bg-primary disabled:opacity-50">{busy?'Opening Google…':'Continue with Google'}<ArrowRight size={16}/></button></form><Link className="mt-6 block text-sm text-text-dim" href="/login">Back to sign in</Link></section></main>;
}
