import React, { useState } from "react";
import {
  G,
  query,
  keySegment,
  reviewPacket,
  actionId,
  integer,
  nullable,
  type Data,
  type Fields,
  type History,
} from "./model";
import { useUI, useRead, useCommands, Notice, Facts } from "./ui";
import { Export, Sharing } from "./Sharing";
import type { Period } from "./Planning";
import { ProgrammeOverview } from "./ProgrammeOverview";

type FormField = [
  string,
  string,
  ("date" | "decimal" | "integer" | "text" | string[])?
];
export const serviceFields: FormField[] = [
  ["record_key", "Service record key"],
  ["expected_revision", "Current service revision", "integer"],
  ["serviced_on", "Service date", "date"],
  [
    "service_type",
    "Service type",
    ["routine", "commissioning", "odometer_observation"],
  ],
  ["odometer_km", "Odometer reading (km)", "decimal"],
  ["source", "Service evidence source"],
  ["is_void", "Void this record", ["no", "yes"]],
];
const meterFields: FormField[] = [
  ["trip_id", "Trip ID"],
  ["receipt_reference", "Exclusive meter receipt reference"],
  ["wall_kwh", "Whole meter reading (kWh)", "decimal"],
  ["expected_revision", "Current meter revision", "integer"],
  ["is_void", "Void this reading", ["no", "yes"]],
];
export const policyFields: FormField[] = [
  ["effective_at", "Effective timestamp with UTC offset"],
  ["vehicle_class", "Comparator vehicle", ["scooter", "car"]],
  ["fuel", "Comparator fuel", ["petrol", "diesel"]],
  ["km_per_litre", "Comparable km per litre", "decimal"],
  ["efficiency", "Charging efficiency (0 to 1)", "decimal"],
  ["award_points", "Award points", "integer"],
  ["badge_cost", "Badge cost in points", "integer"],
  ["service_days", "Service interval in days", "integer"],
  ["service_km", "Service interval in km", "integer"],
  ["comparator_reference", "Comparator source reference"],
];
export function RecordForm({
  name,
  path,
  fields,
  defaults = {},
  fixed,
  updated,
  policy = false,
}: {
  name: string;
  path: string;
  fields: FormField[];
  defaults?: Fields;
  fixed: Data;
  updated: () => void;
  policy?: boolean;
}) {
  const { Field, Choose, Button, Text, Status, Section } = useUI();
  const [form, set] = useState<Fields>(() =>
    Object.fromEntries(
      fields.map(([k, , kind]) => [
        k,
        defaults[k] ??
          (Array.isArray(kind)
            ? kind[0]
            : k === "expected_revision"
            ? "0"
            : k === "record_key"
            ? actionId()
            : ""),
      ])
    )
  );
  const cmd = useCommands(JSON.stringify([path, fixed])),
    [result, show] = useState<Data | null>(null);
  async function save() {
    try {
      const body: Data = { ...fixed };
      for (const [k, , kind] of fields) {
        const v = form[k];
        body[k] =
          kind === "integer"
            ? integer(v)
            : k === "is_void"
            ? v === "yes"
            : ["odometer_km", "registry_reference"].includes(k)
            ? nullable(v)
            : v;
      }
      const r = await cmd.send<Data>(path, "POST", body, { id: !policy });
      if (r) {
        show(r);
        if (typeof r.revision === "number")
          set((f) => ({ ...f, expected_revision: String(r.revision) }));
        updated();
      }
    } catch (e) {
      cmd.notify((e as Error).message);
    }
  }
  return (
    <Section title={name}>
      {fields.map(([k, label, kind]) =>
        Array.isArray(kind) ? (
          <Choose
            key={k}
            label={label}
            options={kind}
            value={form[k]}
            onChange={(v) => set((f) => ({ ...f, [k]: v }))}
          />
        ) : (
          <Field
            key={k}
            label={label}
            kind={kind}
            value={form[k]}
            onChange={(v) => set((f) => ({ ...f, [k]: v }))}
          />
        )
      )}
      <Button label={name} disabled={cmd.busy || cmd.conflict} onPress={save} />
      <Status>{cmd.message}</Status>
      {cmd.conflict && (
        <>
          <Text>
            Review the current history or independently supplied revision before
            retrying.
          </Text>
          <Button
            label="Refresh and review"
            onPress={() => {
              updated();
              show(null);
              cmd.clearConflict();
            }}
          />
        </>
      )}
      {result && <Facts data={result} />}
    </Section>
  );
}
function HistoryView({
  asset,
  domain,
  version,
  onRow,
}: {
  asset: string;
  domain: string;
  version: number;
  onRow?: (row: Data) => void;
}) {
  const { Section, Button, Text } = useUI(),
    [offset, page] = useState(0);
  const read = useRead<History>(
    query(G + "/history", { asset_id: asset, domain, offset, limit: 25 }),
    version
  );
  return (
    <Section title={domain + " history"}>
      <Notice read={read} />
      {read.data && (
        <>
          {read.data.entries.length === 0 && <Text>No entries recorded.</Text>}
          {read.data.entries.map((r) => (
            <Section key={String(r.id)}>
              <Facts data={r} />
              {onRow && (domain !== "rewards" || r.kind === "reserve") && (
                <Button
                  label={
                    "Select " +
                    (r.record_key || r.subject || r.id) +
                    " · " +
                    r.id
                  }
                  onPress={() => onRow(r)}
                />
              )}
            </Section>
          ))}
          {offset > 0 && (
            <Button
              label="Previous history page"
              onPress={() => page(Math.max(0, offset - 25))}
            />
          )}
          {read.data.next_offset != null && (
            <Button
              label="Next history page"
              onPress={() => page(read.data!.next_offset!)}
            />
          )}
        </>
      )}
    </Section>
  );
}
function Rewards({
  asset,
  data,
  updated,
  version,
}: {
  asset: string;
  data: Data;
  updated: () => void;
  version: number;
}) {
  const { Section, Button, Status, Text } = useUI(),
    cmd = useCommands(asset),
    [reservation, select] = useState(""),
    [last, setLast] = useState<Data | null>(null);
  async function action(op: "reserve" | "consume" | "release") {
    const path =
      op === "reserve"
        ? G + "/rewards/reserve"
        : G + "/rewards/" + keySegment(reservation) + "/" + op;
    const r = await cmd.send<Data>(
      path,
      "POST",
      op === "reserve"
        ? { asset_id: asset, benefit: "pilot_badge" }
        : { asset_id: asset }
    );
    if (r) {
      setLast(r);
      select(op === "reserve" ? String(r.id) : "");
      updated();
    }
  }
  return (
    <Section title="Reward wallet">
      <Facts data={data} />
      <Button
        label="Reserve pilot badge"
        disabled={!!reservation || cmd.busy || cmd.conflict}
        onPress={() => action("reserve")}
      />
      {!!reservation && (
        <>
          <Text>Selected server reservation · {reservation}</Text>
          {(["consume", "release"] as const).map((op) => (
            <Button
              key={op}
              label={
                op === "consume" ? "Consume reservation" : "Release reservation"
              }
              disabled={cmd.busy || cmd.conflict}
              onPress={() => action(op)}
            />
          ))}
        </>
      )}
      <Status>{cmd.message}</Status>
      {cmd.conflict && (
        <Button
          label="Refresh wallet and review history"
          onPress={() => {
            select("");
            setLast(null);
            cmd.clearConflict();
            updated();
          }}
        />
      )}
      {last && <Facts data={last} />}
      <HistoryView
        asset={asset}
        domain="rewards"
        version={version}
        onRow={(r) => {
          if (!cmd.busy) select(String(r.id));
        }}
      />
    </Section>
  );
}
function Services({
  asset,
  version,
  updated,
}: {
  asset: string;
  version: number;
  updated: () => void;
}) {
  const { Button } = useUI(),
    [row, select] = useState<Data | null>(null),
    [newEntry, startNew] = useState(0);
  const d: Fields = {};
  if (row) {
    for (const [k] of serviceFields) {
      d[k] =
        k === "expected_revision"
          ? String(row.revision)
          : k === "is_void"
          ? row.is_void
            ? "yes"
            : "no"
          : row[k] == null
          ? ""
          : String(row[k]);
    }
  }
  return (
    <>
      <Button
        label="New service entry"
        onPress={() => {
          select(null);
          startNew((n) => n + 1);
        }}
      />
      <RecordForm
        key={row ? String(row.id) : `new-${newEntry}`}
        name={row ? "Correct service record" : "Record service"}
        path={G + "/services"}
        fields={serviceFields}
        defaults={d}
        fixed={{ asset_id: asset }}
        updated={updated}
      />
      <HistoryView
        asset={asset}
        domain="services"
        version={version}
        onRow={select}
      />
    </>
  );
}
function Credit({
  period,
  version,
  updated,
}: {
  period: Period;
  version: number;
  updated: () => void;
}) {
  const { Field, Section, Button, Text } = useUI(),
    [entry, setEntry] = useState(""),
    [id, select] = useState("");
  const [showReference, show] = useState(false);
  const good = /^[A-Za-z0-9_-]{1,80}$/.test(entry);
  const read = useRead<Data>(
    id
      ? query(G + "/credit-cases/" + keySegment(id), {
          asset_id: period.asset.id,
        })
      : null,
    version,
    true
  );
  return (
    <Section title="Credit cases">
      <Text>
        External issuance and sale are blocked. Internal review creates no
        issued units.
      </Text>
      <Field
        label="Case ID"
        value={entry}
        onChange={(v) => {
          setEntry(v);
          select("");
          show(false);
        }}
      />
      <Button
        label="Open or create case"
        disabled={!good}
        onPress={() => select(entry)}
      />
      <Notice read={read} />
      {read.data && <Facts data={read.data} />}
      {read.data?.current_state === "submitted" &&
        read.data.month === period.month && (
          <>
            <Button
              label="Show review reference for copying"
              onPress={() => show(true)}
            />
            {showReference && (
              <Text>
                {reviewPacket(
                  {
                    partner: period.asset.partner_id,
                    asset: period.asset.id,
                    month: period.month,
                  },
                  read.data
                )}
              </Text>
            )}
          </>
        )}
      {id && (read.missing || read.data) && (
        <RecordForm
          key={id + "-" + (read.data?.revision ?? 0)}
          name="Record case transition"
          fields={[
            [
              "transition",
              "Driver transition",
              read.missing ? ["draft"] : ["draft", "submit"],
            ],
            ["evidence_reference", "Evidence reference"],
          ]}
          defaults={{
            evidence_reference: String(read.data?.evidence_reference ?? ""),
          }}
          path={G + "/credit-cases"}
          fixed={{
            asset_id: period.asset.id,
            case_id: id,
            month: read.data?.month ?? period.month,
            expected_revision: read.data?.revision ?? 0,
          }}
          updated={updated}
        />
      )}
      <HistoryView
        asset={period.asset.id}
        domain="credits"
        version={version}
        onRow={(r) => {
          setEntry(String(r.subject));
          select(String(r.subject));
        }}
      />
    </Section>
  );
}
export function Programmes({ period }: { period: Period }) {
  const { Section, Button, Text } = useUI(),
    [tab, tabTo] = useState("Evidence"),
    [version, bump] = useState(0);
  const asset = period.asset.id,
    params = { asset_id: asset, month: period.month },
    updated = () => bump((v) => v + 1);
  const summary = useRead<Data>(query(G + "/summary", {...params,...(period.asOf?{as_of:period.asOf}:{})}), version);
  const insurance = useRead<Data>(
    tab === "Evidence" ? query(G + "/insurance", params) : null,
    version
  );
  return (
    <Section title="Programmes">
      {period.asOf&&<Text>Historical accounting cutoff: {period.asOf}. Current safety holds are still rechecked and remain in force. Record administration shows currently known revisions.</Text>}
      <Text>
        Programme estimates and rewards cannot authorize driving or clear a
        vehicle hold.
      </Text>
      {["Evidence", "Rewards", "Service", "Carbon", "Credit", "Sharing"].map(
        (x) => (
          <Button key={x} label={x} onPress={() => tabTo(x)} />
        )
      )}
      {tab === "Sharing" ? (
        <Sharing asset={asset} programme />
      ) : (
        <>
          <Notice read={summary} />
          {tab === "Evidence" && (
            <>
              <Section title="Driving evidence and quality">
                {summary.data && (
                  <ProgrammeOverview kind="safety"
                    data={{
                      pending_trips: summary.data.pending_trips,
                      source_through: summary.data.source_through,
                      ...(summary.data.safety as Data),
                    }}
                  />
                )}
              </Section>
              <Section title="Insurance evidence">
                <Notice read={insurance} />
                {insurance.data && <ProgrammeOverview kind="insurance" data={insurance.data} />}
              </Section>
              <HistoryView asset={asset} version={version} domain="trips" />
            </>
          )}
          {tab === "Rewards" && (
            <Rewards
              asset={asset}
              data={(summary.data?.rewards as Data) ?? {}}
              updated={updated}
              version={version}
            />
          )}
          {tab === "Service" && (
            <>
              <Section title="Service due and vehicle condition">
                {summary.data && (
                  <ProgrammeOverview kind="maintenance" data={summary.data.maintenance as Data} />
                )}
              </Section>
              <Services asset={asset} updated={updated} version={version} />
            </>
          )}
          {tab === "Carbon" && (
            <>
              <Section title="Monthly carbon comparison">
                {summary.data && <ProgrammeOverview kind="carbon" data={summary.data.carbon as Data} />}
              </Section>
              <Export path={query(G + "/carbon/export", {...params,...(period.asOf?{as_of:period.asOf}:{})})} />
              <Text>
                A dedicated meter declaration allocates the entire reading
                exclusively to this trip.
              </Text>
              <RecordForm
                name="Record exclusive meter reading"
                fields={meterFields}
                path={G + "/carbon/meter"}
                fixed={{
                  asset_id: asset,
                  allocation: "entire_meter_reading_exclusively_for_this_trip",
                }}
                updated={updated}
              />
            </>
          )}
          {tab === "Credit" && (
            <Credit period={period} version={version} updated={updated} />
          )}
        </>
      )}
    </Section>
  );
}
