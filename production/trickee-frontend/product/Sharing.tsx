import React, { useEffect, useRef, useState } from "react";
import {ProgrammeOverview} from "./ProgrammeOverview";
import {formatted,quantity,stateLabels} from "./presentation";
import {
  G,
  P,
  query,
  keySegment,
  sharedProjection,
  budgetFields,
  programmeFields,
  type Consent,
  type Data,
} from "./model";
import {
  useUI,
  useRead,
  useCommands,
  useClient,
  Notice,
  Facts,
  title,
} from "./ui";
export function Sharing({
  asset,
  programme,
}: {
  asset: string;
  programme: boolean;
}) {
  const { Section, Text, Status, Button } = useUI(),
    [version, refresh] = useState(0),
    [copy, setCopy] = useState(false);
  const path = (programme ? G : P) + "/sharing";
  const read = useRead<Consent>(
    query(path, { asset_id: asset }),
    version,
    true
  );
  const cmd = useCommands(asset + path);
  useEffect(() => {
    const id = setInterval(() => {
      refresh((v) => v + 1);
      setCopy(false);
    }, 30000);
    return () => clearInterval(id);
  }, []);
  const current = read.data;
  const write = async (granted: boolean) => {
    setCopy(false);
    const r = await cmd.send<Consent>(path, "PUT", {
      asset_id: asset,
      expected_revision: current?.revision ?? 0,
      granted,
    });
    if (r || !granted) refresh((v) => v + 1);
  };
  return (
    <Section title={programme ? "Programme sharing" : "Work plan sharing"}>
      <Text>
        {programme
          ? "Only the programme summary and its monthly carbon export are shared."
          : "The summary reveals the number of dated EMI entries and their coverage colours."}
      </Text>
      <Text>
        Shared fields ·{" "}
        {(
          current?.shared_fields ?? (programme ? programmeFields : budgetFields)
        )
          .map(title)
          .join(", ")}
      </Text>
      <Notice read={read} />
      {(current || read.missing) && (
        <>
          <Text>{current?.active ? "Sharing active" : "Private"}</Text>
          <Button
            label={current?.active ? "Revoke sharing" : "Grant sharing"}
            disabled={cmd.busy || cmd.conflict}
            onPress={() => write(!current?.active)}
          />
          {current?.active && current.share_id && !cmd.busy && (
            <>
              <Button
                label="Show handle for copying"
                onPress={() => setCopy(true)}
              />
              {copy && <Text>{current.share_id}</Text>}
            </>
          )}
        </>
      )}
      <Status>{cmd.message}</Status>
      <Button
        label="Refresh sharing status"
        onPress={() => {
          cmd.clearConflict();
          setCopy(false);
          refresh((v) => v + 1);
        }}
      />
    </Section>
  );
}
export function Export({ path, label="Export monthly carbon CSV", filename="trickee-monthly-carbon.csv" }: { path: string; label?:string; filename?:string }) {
  const client = useClient(),
    { Button, Status } = useUI(),
    [message, set] = useState(""),
    [busy, working] = useState(false);
  const live = useRef(true),scope=JSON.stringify([client.scope,path]),activeScope=useRef(scope);
  activeScope.current=scope;
  useEffect(() => {
    live.current = true;
    return () => {
      live.current = false;
    };
  }, []);
  const run = async () => {
    working(true);
    set("");
    try {
      const csv = await client.request<string>(
        path,
        "GET",
        undefined,
        undefined,
        true
      );
      if (live.current && client.current()) {
        const saved=await client.exportCsv(csv, filename, () => live.current && activeScope.current===scope && client.current(), () => client.request<string>(path,"GET",undefined,undefined,true));
        if(live.current&&activeScope.current===scope&&client.current())set(saved===false?"Report was not saved. Save was cancelled or access changed.":"Report ready.");
      }
    } catch (e) {
      if (live.current && client.current()) set((e as Error).message);
    } finally {
      if (live.current) working(false);
    }
  };
  return (
    <>
      <Button label={label} disabled={busy} onPress={run} />
      <Status>{message}</Status>
    </>
  );
}
export function PartnerSummary({
  partner,asOf,
  month,
  currency,
  programme,
  onGrant,
}: {
  partner: string;asOf?:string;
  month: string;
  currency: string;
  programme: boolean;
  admin: boolean;
  onGrant?: (handle: string, ready: boolean) => void;
}) {
  const { Section, Field, Button, Text, Status, Bars } = useUI(),
    client = useClient();
  const [entry, setEntry] = useState(""),
    [handle, setHandle] = useState(""),
    [version, refresh] = useState(0),
    [err, error] = useState(""),[evidence,showEvidence]=useState(false);
  const base = programme ? "/finance/programmes" : "/finance/planning";
  const params = programme
    ? { partner_id: partner, month }
    : { partner_id: partner, month, currency };
  const path = handle
    ? query(
        base +
          "/" +
          keySegment(handle) +
          (programme ? "/summary" : "/forecast"),
        {...params,...(asOf?{as_of:asOf}:{})} as Record<string, string>
      )
    : null;
  const read = useRead<Data>(path, version);
  const notify = useRef(onGrant);
  const confirmed = useRef("");
  useEffect(() => {
    notify.current = onGrant;
  }, [onGrant]);
  useEffect(() => {
    if (!handle || !programme || read.error) {
      confirmed.current = "";
      notify.current?.("", false);
    } else if (read.data) {
      confirmed.current = handle;
      notify.current?.(handle, true);
    } else {
      // Keep only the local review draft during reauthorization, with commands disabled.
      notify.current?.(confirmed.current, false);
    }
    if (read.error) {
      setHandle("");
      setEntry("");
      error(read.error);
    }
  }, [read.data, read.error, handle, programme]);
  useEffect(() => {
    if (!handle) return;
    const t = setInterval(() => refresh((v) => v + 1), 15000);
    return () => clearInterval(t);
  }, [handle]);
  return (
    <Section
      title={programme ? "Shared programme summary" : "Shared work plan"}
    >
      <Field
        label={programme ? "Programme consent handle" : "Budget consent handle"}
        secret
        value={entry}
        onChange={(v) => {
          setEntry(v);
          setHandle("");
          error("");
        }}
      />
      <Button
        label="Open shared summary"
        disabled={!entry.trim()}
        onPress={() => {
          try {
            keySegment(entry.trim());
            setHandle(entry.trim());
            refresh((v) => v + 1);
            error("");
          } catch (e) {
            error((e as Error).message);
          }
        }}
      />
      <Notice read={read} />
      <Status>{err}</Status>
      {client.current() && read.data && (
        <>
          {programme?(["safety","maintenance","carbon"] as const).map(kind=><Section key={kind} title={kind[0].toUpperCase()+kind.slice(1)}><ProgrammeOverview kind={kind} data={(sharedProjection(read.data!,programmeFields)[kind]||{}) as Data}/></Section>):<Section title="Permitted financial summary">
            <Text>As of {String(read.data.as_of||"Unknown")} · {stateLabels[String(read.data.state)]||String(read.data.state||"Unknown").replace(/_/g,' ')}</Text>
            <Text>Additional work: {formatted(read.data.required_km,"km")} · Capacity: {stateLabels[String(read.data.capacity)]||String(read.data.capacity||"Not established").replace(/_/g,' ')}</Text>
            <Text>Shared EMI coverage: {Array.isArray(read.data.emi_colours)&&read.data.emi_colours.length?read.data.emi_colours.map(String).join(', '):"No dated EMI coverage supplied"}. Private cash, obligation amounts and household goals are not included.</Text>
            {Bars&&<Bars title="Shared additional work requirement" unit="km" points={[{label:String(read.data.month||month),value:quantity(read.data.required_km)}]}/>}
          </Section>}
          <Button label={evidence?"Hide shared evidence":"Show shared evidence"} onPress={()=>showEvidence(v=>!v)}/>
          {evidence&&<Facts data={sharedProjection(read.data,programme?programmeFields:budgetFields)}/>}
          {programme && (
            <Export
              key={path}
              path={query(base + "/" + keySegment(handle) + "/carbon/export", {
                partner_id: partner,
                month,...(asOf?{as_of:asOf}:{}),
              })}
            />
          )}
        </>
      )}
      {!entry && (
        <Text>Enter a handle supplied by the driver for this purpose.</Text>
      )}
    </Section>
  );
}
