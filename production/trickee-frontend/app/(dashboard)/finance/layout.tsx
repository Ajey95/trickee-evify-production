"use client";
import { RoleGuard } from "@/components/layout/RoleGuard";
import { FinanceWorkspace } from "@/components/finance/FinanceWorkspace";
export default function FinanceLayout({children}:{children:React.ReactNode}) {
  return <RoleGuard allowedRoles={["finance_partner","trickee_admin","fleet_operator"]}><FinanceWorkspace>{children}</FinanceWorkspace></RoleGuard>;
}
