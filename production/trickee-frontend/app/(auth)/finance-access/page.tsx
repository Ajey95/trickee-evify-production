"use client";
import {useState} from "react";
import Link from "next/link";
import {useRouter} from "next/navigation";
import {GoogleSignInButton} from "@/components/GoogleSignInButton";
import {useAuth} from "@/components/AuthProvider";
import {api,resetApiClientState} from "@/lib/api";
import {writeAuthSession} from "@/lib/auth-storage";
import {homeForRole} from "@/lib/roles";
import {inputClass} from "@/components/finance/FinanceWorkspace";
export default function FinanceAccess(){
 const [name,setName]=useState("");const [company,setCompany]=useState("");const [message,setMessage]=useState("");const [busy,setBusy]=useState(false);
 const {refreshUser}=useAuth();const router=useRouter();
 async function credential(idToken:string){
  setBusy(true);setMessage("");
  try{
   const result=await api.auth.googleLogin(idToken,{full_name:name.trim()||undefined,company:company.trim(),requested_role:"finance_partner"});
   if(!result.success){setMessage(result.error||"Your access request is waiting for admin approval.");return;}
   writeAuthSession(result.data);resetApiClientState();const user=await refreshUser();
   if(user)router.replace(homeForRole(user.role));else setMessage("Your account is waiting for admin approval.");
  }catch(e){setMessage(e instanceof Error?e.message:"Could not sign in.");}finally{setBusy(false);}
 }
 return <main className="grid min-h-screen place-items-center bg-bg-primary px-5 py-12 text-text-primary"><section className="w-full max-w-md rounded-2xl border border-bg-border bg-bg-card p-8"><h1 className="text-3xl font-semibold">Finance partner access</h1><p className="mt-3 text-sm leading-6 text-text-dim">Continue with Google. An administrator approves your account and assigns your company before you can view its finance records.</p><label className="mt-6 block text-sm">Your name<input className={inputClass+" mt-2"} maxLength={255} value={name} onChange={e=>setName(e.target.value)}/></label><label className="my-4 block text-sm">Finance company<input className={inputClass+" mt-2"} maxLength={255} value={company} onChange={e=>setCompany(e.target.value)}/></label>{message&&<p role="status" className="mb-4 text-sm text-accent-amber">{message}</p>}<GoogleSignInButton onCredential={credential} onError={setMessage} disabled={busy||!company.trim()}/><Link className="mt-6 block text-sm text-text-dim" href="/login">Back to sign in</Link></section></main>;
}
