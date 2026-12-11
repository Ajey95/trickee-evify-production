"use client";
import React, { useState } from "react";
import { useAuth } from "@/components/AuthProvider";
import { useFinance } from "@/components/finance/FinanceWorkspace";
import { ProductSession } from "./ProductSession";
import { PartnerSummary } from "@/product/Sharing";
import { RecordForm, policyFields, serviceFields } from "@/product/Programmes";
import {
  localDay,
  query,
  keySegment,
  parseReview,
  type Data,
} from "@/product/model";
import { Facts, useUI, useCommands } from "@/product/ui";
function Review({
  handle,
  partner,
  month,
  ready,
}: {
  handle: string;
  partner: string;
  month: string;
  ready: boolean;
}) {
  const { Field, Section, Button, Status, Text } = useUI(),
    [proposal, setProposal] = useState(""),
    [ref, setRef] = useState(""),
    [error, setError] = useState("");
  const [packet, setPacket] = useState<ReturnType<typeof parseReview> | null>(
      null
    ),
    [receipt, setReceipt] = useState<Data | null>(null);
  const cmd = useCommands(handle + month);
  const inspect = () => {
    try {
      setPacket(parseReview(proposal.trim(), partner, month));
      setError("");
    } catch (e) {
      setError((e as Error).message);
      setPacket(null);
    }
  };
  const review = async (transition: "reject" | "review") => {
    if (!packet) return;
    const { partner_id, ...body } = packet;
    const r = await cmd.send<Data>(
      query(
        "/admin/finance/programmes/" + keySegment(handle) + "/credit-cases",
        { partner_id }
      ),
      "POST",
      { ...body, transition, registry_reference: ref.trim() || null }
    );
    if (r) {
      setReceipt(r);
      setPacket(null);
      setRef("");
      setProposal("");
    }
  };
  return (
    <Section title="Internal credit review">
      <fieldset
        disabled={cmd.busy || !ready}
        className="contents"
        aria-label="Credit review controls"
      >
        <Text>
          Use the review reference supplied by the driver for this company and
          reporting month. Only the server can confirm that the case, consent
          and evidence are still current.
        </Text>
        <Field
          label="Driver-supplied review reference"
          secret
          value={proposal}
          onChange={(v) => {
            setProposal(v);
            setPacket(null);
            setReceipt(null);
          }}
        />
        <Button
          label="Inspect review reference"
          disabled={!proposal || cmd.busy}
          onPress={inspect}
        />
        <Status>{error || cmd.message}</Status>
        {packet && (
          <>
            <Facts data={packet} />
            <Field
              label="Independent registry reference (optional)"
              value={ref}
              onChange={setRef}
            />
            <Button
              label="Record internal review"
              disabled={cmd.busy || cmd.conflict}
              onPress={() => review("review")}
            />
            <Button
              label="Reject case"
              disabled={cmd.busy || cmd.conflict}
              onPress={() => review("reject")}
            />
          </>
        )}
        {cmd.conflict && (
          <>
            <Text>
              Ask the driver to reopen the case and supply its current review
              reference.
            </Text>
            <Button
              label="Use a fresh review reference"
              onPress={() => {
                setProposal("");
                setPacket(null);
                setRef("");
                cmd.clearConflict();
              }}
            />
          </>
        )}
        {receipt && <Facts data={receipt} />}
        <Text>External issuance and sale are blocked.</Text>
      </fieldset>
    </Section>
  );
}
function Controls({ partner, month,asOf }: { partner: string; month: string;asOf?:string }) {
  const { user } = useAuth(),
    { Section, Field, Choose } = useUI();
  const [currency, setCurrency] = useState("INR"),
    [handle, setHandle] = useState(""),
    [ready, setReady] = useState(false),
    [asset, setAsset] = useState(""),
    [mode, setMode] = useState("Shared work plan");
  const admin = user?.role === "trickee_admin";
  const opts = [
    "Shared work plan",
    "Shared programmes",
    ...(admin ? ["Service administration", "Programme policy"] : []),
  ];
  return (
    <>
      <Choose
        label="View"
        value={mode}
        options={opts}
        onChange={(v) => {
          setMode(v);
          setHandle("");
          setReady(false);
          setAsset("");
        }}
      />
      {mode === "Shared work plan" && (
        <>
          <Choose
            label="Planning currency"
            value={currency}
            onChange={setCurrency}
            options={["INR", "USD", "EUR", "GBP"]}
          />
          <PartnerSummary
            key={currency}
            partner={partner}
            asOf={asOf}
            month={month}
            currency={currency}
            programme={false}
            admin={admin}
          />
        </>
      )}
      {mode === "Shared programmes" && (
        <>
          <PartnerSummary
            partner={partner}
            asOf={asOf}
            month={month}
            currency={currency}
            programme
            admin={admin}
            onGrant={(handle, ready) => {
              setHandle(handle);
              setReady(ready);
            }}
          />
          {admin && handle && (
            <Review
              key={handle}
              handle={handle}
              partner={partner}
              month={month}
              ready={ready}
            />
          )}
        </>
      )}
      {admin &&
        (mode === "Programme policy" || mode === "Service administration") && (
          <Section title={mode}>
            <Field label="Finance asset ID" value={asset} onChange={setAsset} />
            {/^[a-zA-Z0-9_-]{1,80}$/.test(asset) &&
              (mode === "Programme policy" ? (
                <RecordForm
                  key={asset + "policy"}
                  name="Publish prospective demo policy"
                  path="/admin/finance/programmes/policies"
                  fixed={{
                    partner_id: partner,
                    asset_id: asset,
                    provenance: "synthetic_demo_assumptions",
                  }}
                  fields={policyFields}
                  updated={() => {}}
                  policy
                />
              ) : (
                <RecordForm
                  key={asset + "service"}
                  name="Record audited service"
                  path={query("/admin/finance/programmes/services", {
                    partner_id: partner,
                  })}
                  fixed={{ asset_id: asset }}
                  fields={serviceFields}
                  updated={() => {}}
                />
              ))}
          </Section>
        )}
    </>
  );
}
function SharedWorkspace() {
  const { partnerId, partner,asOf } = useFinance(),
    { Section, Field, Button } = useUI();
  const initial = (asOf||partner?.history?.start||localDay(partner?.timezone || "UTC")).slice(0, 7) + "-01";
  const [month, setMonth] = useState(initial),
    [entry, setEntry] = useState(initial);
  return (
    <Section title="Driver-shared summaries">
      <Field
        label="Reporting month (first date)"
        kind="date"
        value={entry}
        onChange={setEntry}
      />
      <Button
        label="Open reporting month"
        disabled={!/^\d{4}-(0[1-9]|1[0-2])-01$/.test(entry)}
        onPress={() => setMonth(entry)}
      />
      {entry === month && (
        <Controls key={partnerId + month} partner={partnerId} month={month} asOf={asOf}/>
      )}
    </Section>
  );
}
export default function PartnerPage() {
  return (
    <ProductSession roles={["trickee_admin", "finance_partner", "fleet_operator"]}>
      <SharedWorkspace />
    </ProductSession>
  );
}
