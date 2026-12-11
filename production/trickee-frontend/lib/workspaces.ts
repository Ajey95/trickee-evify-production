import type { User } from "@/types";
import { homeForRole } from "./roles";

export const financeOrigin = "https://trickee-finance-workspace.vercel.app";
export function canChooseWorkspace(user?: Pick<User, "role" | "email"> | null) {
  return user?.role === "trickee_admin" || (user?.role === "fleet_operator" && user.email.toLowerCase() === "983617reddy@gmail.com");
}
export function afterLogin(user: User) {
  return canChooseWorkspace(user) ? "/workspaces" : homeForRole(user.role);
}
export function evifyChoiceKey(userId: string) {
  return "trickee:evify-workspace:" + userId;
}
