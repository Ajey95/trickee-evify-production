"use client";
import { useAuth } from "@/components/AuthProvider";
import { useFinance } from "./FinanceWorkspace";
import { useDealer, ExportButton } from "./dealer";
import { ReportSettings } from "./ReportSettings";
import { ImportStatement } from "./FinanceAttention";

export function DealerReports() {
  const { partnerId, query } = useFinance();
  const { user } = useAuth();
  const { data } = useDealer();
  const reports = [
    {
      title: "Repayments",
      description: "Due dates, recorded payments and instalment balances.",
      path: `/finance/emi/export.csv?partner_id=${partnerId}`,
      name: "repayments.csv",
    },
    {
      title: "Vehicle portfolio",
      description: "All vehicles in the selected company and period.",
      path: `/finance/reports/showcase.csv?${query}`,
      name: "vehicle-portfolio.csv",
    },
    {
      title: "Vehicle data",
      description: "Vehicle history, coverage and source references.",
      path: `/finance/reports/showcase.json?${query}`,
      name: "vehicle-data.json",
    },
  ];
  return (
    <div className="f-page">
      <div className="f-page-head">
        <div>
          <h1>Reports & email</h1>
          <p>Your company reports and delivery preferences</p>
        </div>
      </div>
      <div className="f-reports">
        {reports.map((r) => (
          <section className="f-card f-report" key={r.title}>
            <h3>{r.title}</h3>
            <p>{r.description}</p>
            <ExportButton
              path={r.path}
              filename={r.name}
              label={
                r.name.endsWith(".csv") ? "Download CSV" : "Download report"
              }
            />
          </section>
        ))}
      </div>
      <ReportSettings />
      {user?.role === "trickee_admin" &&
        user.access_mode !== "read_only" &&
        data && (
          <section className="f-card">
            <h3>Repayment statements</h3>
            <ImportStatement
              revision={data.statement_revision}
              saved={() =>
                window.dispatchEvent(new Event("trickee:finance-refresh"))
              }
            />
          </section>
        )}
    </div>
  );
}
