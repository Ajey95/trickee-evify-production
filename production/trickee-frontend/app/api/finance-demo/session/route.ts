import { canChooseWorkspace } from "@/lib/workspaces";

const accounts = "https://trickee-backend-397358873357.asia-south1.run.app/api/v1";
const finance = "https://trickee-founder-web-pylmkxap6a-el.a.run.app/api/backend";
const email = "emi.demo@showcase.example.com";
const result = (body: object, status: number) => Response.json(body, {status, headers:{"Cache-Control":"private, no-store"}});

export async function POST(request: Request) {
  const authorization = request.headers.get("authorization");
  if (!authorization?.startsWith("Bearer ")) return result({error:"Please sign in to Trickee."},401);
  try {
    const me = await fetch(accounts + "/auth/me", {headers:{authorization}, cache:"no-store", signal:AbortSignal.timeout(15000)});
    if (!me.ok) return result({error:"Could not verify Trickee access."}, me.status === 401 || me.status === 403 ? me.status : 503);
    const {data:user} = await me.json();
    if (!user || user.is_active === false || !canChooseWorkspace(user)) return result({error:"Finance demo access is restricted."},403);
    const password = process.env.FINANCE_DEMO_PASSWORD;
    if (!password) return result({error:"Finance demo sign-in is unavailable."},503);
    const response = await fetch(finance + "/auth/demo-finance-login", {method:"POST",headers:{"Content-Type":"application/json"},body:JSON.stringify({email,password}),cache:"no-store",signal:AbortSignal.timeout(15000)});
    if (!response.ok) return result({error:"Finance demo sign-in is unavailable."},503);
    const {data} = await response.json();
    if (data?.user?.role !== "finance_partner" || data.user.email !== email || !data.access_token || !(data.expires_in_seconds > 0)) return result({error:"Finance access could not be verified."},503);
    return result({token:data.access_token,lifetime:data.expires_in_seconds},200);
  } catch { return result({error:"Could not reach the workspace service. Please retry."},503); }
}
