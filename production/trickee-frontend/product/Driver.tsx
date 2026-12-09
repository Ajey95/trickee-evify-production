import React, {
  useEffect,
  useLayoutEffect,
  useMemo,
  useRef,
  useState,
} from "react";
import {
  G,
  query,
  localDay,
  ProductError,
  type Asset,
  type Client,
  type Method,
  type Data,
} from "./model";
import { ClientContext, useUI, useClient, useRead, Notice } from "./ui";
import { Planning } from "./Planning";
import { Programmes } from "./Programmes";
import { VehicleHistory } from "./VehicleHistory";
export type Destination = "Work plan" | "Programmes" | "Vehicle history";
export function DriverProduct({ destination }: { destination: Destination }) {
  const { Section, Text, Button } = useUI(),
    [version, bump] = useState(0),
    [chosen, select] = useState("");
  const read = useRead<{ assets: Asset[] }>(
    "/mobile/finance/economics/context",
    version
  );
  const assets = read.data?.assets.filter((a) => a.can_write) ?? [];
  const asset =
    assets.find((a) => a.id === chosen) ||
    (assets.length === 1 ? assets[0] : null);
  const client=useClient(),[tick,clockTick]=useState(0);
  const clock=useRead<Data>(asset?.history?query('/mobile/finance/history',{asset_id:asset.id,clock_only:true}):null,tick);
  useEffect(()=>{if(!asset?.history)return;const timer=setInterval(()=>{if(client.current())clockTick(v=>v+1);},(clock.data?.replay as Data|undefined)?.state==='playing'?5000:30000);return()=>clearInterval(timer);},[client,asset?.id,clock.data?.replay]);
  const replay=clock.data?.replay as Data|undefined;
  const asOf=typeof clock.data?.cutoff==='string'?clock.data.cutoff:undefined;
  return (
    <Section title={destination}>
      <Notice read={read} />
      <Button
        label="Refresh assigned assets"
        onPress={() => bump((v) => v + 1)}
      />
      {read.data && !assets.length && (
        <Text>No current finance asset assignment.</Text>
      )}
      {assets.length > 1 && <Text>Select your finance asset.</Text>}
      {assets.map((a) => (
        <Button
          key={a.id}
          label={a.label + (a.id === asset?.id ? " · selected" : "")}
          onPress={() => select(a.id)}
        />
      ))}
      {asset && (destination==="Vehicle history"?<VehicleHistory key={asset.id} asset={asset}/>:
        <PeriodSelector
          key={JSON.stringify([
            asset.id,
            asset.partner_id,
            asset.timezone,
            destination,
            version,asOf,replay?.generation,
          ])}
          asset={asset}
          asOf={asOf}
          destination={destination}
        />
      )}
    </Section>
  );
}
function PeriodSelector({
  asset,asOf,
  destination,
}: {
  asset: Asset;
  asOf?:string;
  destination: Destination;
}) {
  const { Field, Choose, Button, Text, Section } = useUI();
  const today = asOf?.slice(0,10)||asset.history?.end_date||localDay(asset.timezone),
    initial = today.slice(0, 7) + "-01";
  const [month, setMonth] = useState(initial),
    [draft, setDraft] = useState(initial),
    [currency, setCurrency] = useState("INR");
  const ok = /^\d{4}-(0[1-9]|1[0-2])-01$/.test(draft),
    [version, refresh] = useState(0);
  return (
    <Section title={asset.label}>
      <Text>Reporting timezone · {asset.timezone}</Text>
      <Field
        label="Reporting month (first date)"
        kind="date"
        value={draft}
        onChange={setDraft}
      />
      <Button
        label="Open month"
        disabled={!ok}
        onPress={() => {
          setMonth(draft);
          refresh((v) => v + 1);
        }}
      />
      {destination === "Work plan" && (
        <Choose
          label="Currency"
          value={currency}
          options={["INR", "USD", "EUR", "GBP"]}
          onChange={setCurrency}
        />
      )}
      {draft === month && (
        <BoundOwner
          key={JSON.stringify([month, currency, version])}
          asset={asset}
          month={month}
          currency={currency}
          today={today}
          asOf={asOf}
          destination={destination}
        />
      )}
    </Section>
  );
}
function BoundOwner({
  asset,
  month,
  currency,
  today,asOf,
  destination,
}: {
  asset: Asset;
  month: string;
  currency: string;
  today: string;asOf?:string;
  destination: Destination;
}) {
  const client = useClient(),
    { Button, Text } = useUI(),
    [version, refresh] = useState(0),
    [revoked, setRevoked] = useState(false);
  const path = query(G + "/insurance", { asset_id: asset.id, month });
  const scope = useRead<{ beneficiary_id: string }>(path, version);
  const beneficiary = scope.data?.beneficiary_id;
  const live = useRef(false);
  useLayoutEffect(() => {
    live.current = true;
    return () => {
      live.current = false;
    };
  }, []);
  const scoped = useMemo<Client>(() => {
    const current = () => live.current && client.current() && !revoked;
    return {
      ...client,
      scope: JSON.stringify([
        client.scope,
        asset.partner_id,
        asset.id,
        beneficiary,
        month,
        currency,
      ]),
      current,
      request: async <T,>(
        url: string,
        method: Method = "GET",
        body?: object,
        signal?: AbortSignal,
        csv?: boolean
      ) => {
        if (!current() || !beneficiary)
          throw new ProductError(
            403,
            "Assignment changed. Refresh your account."
          );
        try {
          if (method !== "GET") {
            const [context, owner] = await Promise.all([
              client.request<{ assets: Asset[] }>(
                "/mobile/finance/economics/context"
              ),
              client.request<{ beneficiary_id: string }>(path),
            ]);
            if (
              !current() ||
              owner.beneficiary_id !== beneficiary ||
              !context.assets.some(
                (a) =>
                  a.id === asset.id &&
                  a.partner_id === asset.partner_id &&
                  a.can_write
              )
            )
              throw new ProductError(403, "Assignment changed.");
          }
          const result = await client.request<T>(
            url,
            method,
            body,
            signal,
            csv
          );
          if (!current()) throw new ProductError(403, "Session changed.");
          return result;
        } catch (e) {
          if (
            live.current &&
            client.current() &&
            e instanceof ProductError &&
            [401, 403].includes(e.status)
          )
            setRevoked(true);
          throw e;
        }
      },
    };
  }, [
    asset.id,
    asset.partner_id,
    beneficiary,
    client,
    month,
    currency,
    path,
    revoked,
  ]);
  const period = { asset, month, currency, today, version, asOf };
  return (
    <>
      <Notice read={scope} />
      {revoked && (
        <Text>Access changed. Reload the assignment to continue.</Text>
      )}
      <Button
        label="Refresh ownership and records"
        onPress={() => {
          setRevoked(false);
          refresh((v) => v + 1);
        }}
      />
      {beneficiary && !revoked && (
        <ClientContext.Provider value={scoped}>
          {destination === "Work plan" ? (
            <Planning period={period} />
          ) : (
            <Programmes period={period} />
          )}
        </ClientContext.Provider>
      )}
    </>
  );
}
