"use client";
import { useAuth } from "@/components/AuthProvider";
import { RoleGuard } from "@/components/layout/RoleGuard";
import { FinanceWorkspace } from "@/components/finance/FinanceWorkspace";
export default function FinanceLayout({children}:{children:React.ReactNode}) {
  const {user}=useAuth();
  return <RoleGuard allowedRoles={["finance_partner","trickee_admin","fleet_operator"]}><FinanceWorkspace key={`${user?.id}:${user?.role}:${user?.fleet_id}`}>{children}</FinanceWorkspace></RoleGuard>;
}
