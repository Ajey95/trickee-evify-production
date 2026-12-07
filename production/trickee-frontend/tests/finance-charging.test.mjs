import test from "node:test";
import assert from "node:assert/strict";
import fs from "node:fs";
import ts from "typescript";
const source = fs.readFileSync(new URL("../lib/finance-charging.ts", import.meta.url), "utf8");
const output = ts.transpileModule(source, { compilerOptions: { module: ts.ModuleKind.CommonJS } }).outputText;
const charging = {};
new Function("exports", output)(charging);

const row = {
  asset_id: "vehicle-a", owner_key: "historical-driver",
  date: "2026-12-07", currency: "INR",
};
const receipt = {
  session_id: "session-a", asset_id: "vehicle-a", owner_key: "historical-driver",
  local_date: "2026-12-07", currency: "INR", revision: 0, status: "unavailable",
  can_edit: true, can_estimate: true,
};
const chargeDraft = {
  mode: "manual", amount: "0", charged_kwh: "", latitude: "", longitude: "",
  station_name: "", station_reference: "", tariff_id: "", note: "  Voucher covered payment  ",
  replace_manual: false,
};

test("a missing purchase leaves a chart gap and an entered zero stays numeric", () => {
  const [missing, zero, legacy] = charging.chargingChartPoints([
    { date: "2026-12-05", charging_cash_paid: 12, charging_estimated_cost: 8,
      charging_cost_total: null, missing_charging_cost_count: 1 },
    { date: "2026-12-06", charging_cash_paid: 0, charging_estimated_cost: 0,
      charging_cost_total: 0, missing_charging_cost_count: 0 },
    { date: "2026-12-07", charging_cash_paid: 0 },
  ]);
  assert.equal(missing.charging_cost_total, null);
  assert.equal(missing.charging_estimated_cost, 8);
  assert.equal(zero.charging_cost_total, 0);
  assert.equal(legacy.charging_cost_total, null);
  assert.equal(legacy.charging_estimated_cost, null);
});

test("finance viewers and receipts outside the edit grant cannot produce a correction", () => {
  assert.throws(() => charging.chargingCorrection("finance_partner", "company-a", receipt, chargeDraft), /read-only/i);
  assert.throws(() => charging.chargingCorrection("trickee_admin", "company-a", { ...receipt, can_edit: false }, chargeDraft), /read-only/i);
});

test("a human correction keeps historical asset, original revision and a real zero payment", () => {
  assert.deepEqual(charging.chargingCorrection("trickee_admin", "company-a", receipt, chargeDraft), {
    asset_id: "vehicle-a", partner_id: "company-a", currency: "INR", expected_revision: 0,
    mode: "manual", amount: "0", note: "Voucher covered payment",
  });
  assert.throws(() => charging.chargingCorrection("trickee_admin", "company-a", receipt, { ...chargeDraft, note: "   " }), /reason/i);
});

test("estimates take optional paired financial coordinates and require confirmation for an exclusion", () => {
  const exclude = { ...receipt, status: "excluded" };
  const refresh = { ...chargeDraft, mode: "estimate", amount: "", note: "Records corrected",
    latitude: "9.94", longitude: "76.26", replace_manual: true };
  assert.throws(() => charging.chargingCorrection("trickee_admin", "company-a", exclude, { ...refresh, longitude: "" }), /both/i);
  assert.throws(() => charging.chargingCorrection("trickee_admin", "company-a", exclude, { ...refresh, replace_manual: false }), /confirm/i);
  assert.deepEqual(charging.chargingCorrection("trickee_admin", "company-a", exclude, refresh), {
    asset_id: "vehicle-a", partner_id: "company-a", currency: "INR", expected_revision: 0,
    mode: "estimate", latitude: 9.94, longitude: 76.26, note: "Records corrected", replace_manual: true,
  });
});

test("an active linked cash payment blocks exclude and refresh while a payment correction can proceed", () => {
  const linked = { ...receipt, status: "manual", linked_expense_id: "entry-a" };
  for (const mode of ["estimate", "exclude"]) {
    assert.throws(() => charging.chargingCorrection("trickee_admin", "company-a", linked, { ...chargeDraft, mode }), /void/i);
  }
  assert.equal(charging.chargingCorrection("trickee_admin", "company-a", linked, chargeDraft).amount, "0");
});

test("session choices use original ownership, day, asset and currency and protect an occupied link", () => {
  const receipts = [
    receipt,
    { ...receipt, session_id: "occupied", linked_expense_id: "entry-a" },
    { ...receipt, session_id: "other-currency", currency: "USD" },
    { ...receipt, session_id: "other-asset", asset_id: "vehicle-b" },
    { ...receipt, session_id: "other-driver", owner_key: "current-driver" },
    { ...receipt, session_id: "other-day", local_date: "2026-12-06" },
    { ...receipt, session_id: "excluded", status: "excluded" },
  ];
  assert.deepEqual(charging.chargingSessionsForDay(receipts, row).map((item) => item.session_id), ["session-a", "occupied", "excluded"]);
  assert.equal(charging.expenseChargingLink(receipts, row, null, "charging", "session-a"), "session-a");
  assert.throws(() => charging.expenseChargingLink(receipts, row, null, "charging", "occupied"), /unavailable/i);
  const active = { charging_session_id: "occupied", is_void: false };
  assert.equal(charging.expenseChargingLink(receipts, row, active, "charging", ""), "occupied");
  assert.equal(charging.expenseChargingLink(receipts, row, active, "charging", "occupied", true), "occupied");
  assert.throws(() => charging.expenseChargingLink(receipts, row, active, "charging", "session-a"), /void/i);
  assert.throws(() => charging.expenseChargingLink(receipts, row, active, "toll", ""), /void/i);
});

const tariff = {
  name: "Reviewed station", region: "Kochi", latitude: "", longitude: "", radius_m: "100",
  station_reference: "https://www.google.com/maps/search/?api=1&query=Kochi&query_place_id=example-place",
  currency: "inr", unit_price_per_kwh: "7.125", session_fee: "0",
  efficiency_percent: "100", valid_from: "2026-12-07", valid_to: "2027-03-07",
  source_url: "https://operator.example/rates", source_checked_on: "2026-12-06",
};

test("reviewed station publication and replacement use the company and server rate units", () => {
  const command = charging.chargingTariffCommand("company-a", tariff, true, "2026-12-07", "previous-tariff");
  assert.deepEqual(command, {
    partner_id: "company-a", supersedes_tariff_id: "previous-tariff", name: "Reviewed station",
    region: "Kochi", radius_m: 100, station_place_id: "example-place", currency: "INR",
    unit_price_per_kwh: "7.125", session_fee: "0", charging_efficiency: "1",
    valid_from: "2026-12-07", valid_to: "2027-03-07",
    source_url: "https://operator.example/rates", source_checked_on: "2026-12-06",
  });
  assert.throws(() => charging.chargingTariffCommand("company-a", tariff, false, "2026-12-07"), /review/i);
});

test("geofence publication validates location, dates, amounts and public HTTPS evidence", () => {
  const fence = { ...tariff, station_reference: "", latitude: "9.94", longitude: "76.26", efficiency_percent: "90" };
  const command = charging.chargingTariffCommand("company-a", fence, true, "2026-12-07");
  assert.equal(command.latitude, 9.94);
  assert.equal(command.longitude, 76.26);
  assert.equal(command.charging_efficiency, "0.9");
  for (const [changes, problem] of [
    [{ longitude: "" }, /both/i],
    [{ radius_m: "25001" }, /radius/i],
    [{ unit_price_per_kwh: "-1" }, /per kWh/i],
    [{ source_url: "https://user:password@operator.example" }, /HTTPS/i],
    [{ source_checked_on: "2026-09-01" }, /90 days/i],
    [{ valid_to: "2027-12-20" }, /366 days/i],
  ]) {
    assert.throws(() => charging.chargingTariffCommand("company-a", { ...fence, ...changes }, true, "2026-12-07"), problem);
  }
  assert.throws(() => charging.chargingReason(" "), /reason/i);
});

test("duplicate submissions dispatch once and a failure retries with the same action ID", async () => {
  const submitted = [];
  const gate = charging.createChargingSubmission(() => String(submitted.length + 1));
  let reject;
  const job = gate.start("/tariff", { partner_id: "company-a", price: "5" }, (body) => {
    submitted.push(body);
    return new Promise((_, fail) => { reject = fail; });
  });
  assert.equal(gate.start("/tariff", { partner_id: "company-a", price: "5" }, () => assert.fail("duplicate write")), undefined);
  reject(new Error("Connection closed"));
  await assert.rejects(job.result, /closed/);
  const succeed = (body) => { submitted.push(body); return Promise.resolve("saved"); };
  const retry = gate.start("/tariff", { partner_id: "company-a", price: "5" }, succeed);
  assert.equal(await retry.result, "saved");
  assert.equal(submitted[0].action_id, submitted[1].action_id);
  const changed = gate.start("/tariff", { partner_id: "company-a", price: "6" }, succeed);
  await changed.result;
  assert.notEqual(submitted[1].action_id, submitted[2].action_id);
});

test("a pending result can update only the original mounted company view", async () => {
  const original = charging.createChargingSubmission(() => "company-a-action");
  const replacement = charging.createChargingSubmission(() => "company-b-action");
  let resolve;
  const job = original.start("/charge", { partner_id: "company-a" }, () => new Promise((done) => { resolve = done; }));
  original.close();
  resolve("old company saved");
  assert.equal(await job.result, "old company saved");
  assert.equal(job.isCurrent(), false);
  assert.equal(original.start("/charge", { partner_id: "company-a" }, () => assert.fail("closed view wrote")), undefined);
  const next = replacement.start("/charge", { partner_id: "company-b" }, (body) => Promise.resolve(body));
  assert.equal((await next.result).partner_id, "company-b");
  assert.equal(next.isCurrent(), true);
});

test("finance rendering exposes receipt evidence and actual zero without admin controls", async () => {
  const React = await import("react");
  const { renderToStaticMarkup } = await import("react-dom/server");
  const viewSource = fs.readFileSync(new URL("../components/finance/ChargingReceiptList.tsx", import.meta.url), "utf8");
  const viewOutput = ts.transpileModule(viewSource, {
    compilerOptions: { module: ts.ModuleKind.CommonJS, jsx: ts.JsxEmit.ReactJSX },
  }).outputText;
  const view = {};
  const { createRequire } = await import("node:module");
  const requirePackage = createRequire(import.meta.url);
  const modules = {
    "@/lib/finance-charging": charging,
    "@/lib/finance-economics": {
      moneyText: (value, currency) => value == null ? "Unavailable" : `${currency} ${value}`,
    },
    "@/components/admin/AdminChargingCorrection": {},
    "./ChargingField": { chargingButton: "test-button" },
    "./FinanceWorkspace": { panelClass: "test-panel" },
  };
  new Function("exports", "require", viewOutput)(view, (id) => modules[id] ?? requirePackage(id));
  const props = {
    sessions: [{
      ...receipt, status: "manual", source: "manual", amount: 0, estimated_amount: 44, estimated_currency: "USD",
      source_url: "https://operator.example/rates", source_checked_on: "2026-12-06",
      google_search_html: "<iframe src='https://provider.example/private'></iframe>",
      location: { station_name: "Reviewed station", latitude: 9.94, longitude: 76.26 },
      correction_note: "Receipt checked",
    }],
    rows: [{ ...row, driver_reference: "Historical driver", expenses: [] }],
    partnerId: "company-a",
  };
  const financeView = renderToStaticMarkup(React.createElement(view.ChargingReceiptList, { ...props, role: "finance_partner" }));
  assert.match(financeView, /Historical driver/);
  assert.match(financeView, /Original automatic estimate<\/dt>[^<]*<dd[^>]*>USD 44/);
  assert.match(financeView, /INR 0/);
  assert.match(financeView, /Current pricing evidence/);
  assert.match(financeView, /Receipt checked/);
  assert.doesNotMatch(financeView, /<iframe|Review charging cost/);

  const adminView = renderToStaticMarkup(React.createElement(view.ChargingReceiptList, { ...props, role: "trickee_admin" }));
  assert.match(adminView, /Review charging cost/);
});
test("leaving a company cancels a pending request before it can use a later session", async () => {
  const gate = charging.createChargingSubmission(() => "action-a");
  const job = gate.start("/charge", { partner_id: "company-a" }, (body, signal) => {
    assert.equal(body.partner_id, "company-a");
    assert.equal(signal.aborted, false);
    return new Promise((_, reject) => {
      signal.addEventListener("abort", () => reject(signal.reason), { once: true });
    });
  });
  const outcome = assert.rejects(job.result, { name: "AbortError" });
  gate.close();
  await outcome;
  assert.equal(job.isCurrent(), false);
});

test("selecting a tariff cannot inject another station identity", () => {
  const station = { ...receipt, can_estimate: true, location: { place_id: "station-a" } };
  const tariffs = [{ id: "matched", station_place_id: "station-a" }, { id: "other", station_place_id: "station-b" }];
  const draft = { ...chargeDraft, mode: "estimate", tariff_id: "other" };
  assert.throws(() => charging.chargingCorrection("trickee_admin", "company-a", station, draft, tariffs), /station/i);
  const unchanged = charging.chargingCorrection("trickee_admin", "company-a", station, { ...draft, tariff_id: "matched" }, tariffs);
  assert.equal(unchanged.tariff_id, "matched");
  assert.equal(Object.hasOwn(unchanged, "station_place_id"), false);
});

test("a plain refresh keeps recorded evidence while a clear is explicit and audited", () => {
  const soc = { ...receipt, can_estimate: true, location: {}, energy_source: "battery_capacity_soc", energy_kwh: 2.5 };
  const draft = { ...chargeDraft, mode: "estimate", note: "", amount: "" };
  assert.deepEqual(charging.chargingCorrection("trickee_admin", "company-a", soc, draft), {
    asset_id: "vehicle-a", partner_id: "company-a", currency: "INR", expected_revision: 0, mode: "estimate",
  });
  assert.throws(() => charging.chargingCorrection("trickee_admin", "company-a", soc, { ...draft, charged_kwh: "2.5" }), /reason/i);
  assert.throws(() => charging.chargingCorrection("trickee_admin", "company-a", { ...soc, can_estimate: false }, draft), /enrollment/i);
  const clear = charging.chargingCorrection("trickee_admin", "company-a", soc, {
    ...draft, clear_meter: true, clear_station: true, clear_position: true, tariff_id: null, note: "Wrong inputs",
  });
  assert.equal(clear.charged_kwh, null);
  assert.equal(clear.tariff_id, null);
  assert.equal(clear.station_place_id, null);
  assert.equal(clear.station_name, null);
  assert.equal(clear.latitude, null);
  assert.equal(clear.longitude, null);
});

test("linked payment submit and void require a fresh explanation while standalone payments may omit it", () => {
  assert.throws(() => charging.expenseAuditNote("session", "   "), /reason/i);
  assert.throws(() => charging.expenseAuditNote("session", "..."), /reason/i);
  assert.equal(charging.expenseAuditNote("session", "  Duplicate receipt  "), "Duplicate receipt");
  assert.equal(charging.expenseAuditNote(undefined, ""), "");
});

test("abandoned charging recovery identifies the original stop and requires an admin explanation", async () => {
  const React = await import("react");
  const { renderToStaticMarkup } = await import("react-dom/server");
  const { createRequire } = await import("node:module");
  const requirePackage = createRequire(import.meta.url);
  const source = fs.readFileSync(new URL("../components/admin/OpenChargingRecovery.tsx", import.meta.url), "utf8");
  const js = ts.transpileModule(source, {
    compilerOptions: { module: ts.ModuleKind.CommonJS, jsx: ts.JsxEmit.ReactJSX },
  }).outputText;
  const recovery = {};
  new Function("exports", "require", js)(recovery, id => id === "@/lib/api" ? {} : requirePackage(id));
  const props = { session: { id: "charge-a", started_at: "2026-12-01T10:00:00", charger_name: "Depot A" },
    owner: "Original driver account", driver: "Driver name", vehicle: "Vehicle A", onCancelled() {} };
  const render = readOnly => renderToStaticMarkup(React.createElement(recovery.OpenChargingRecovery, { ...props, readOnly }));
  const writable = render(false);
  for (const label of ["Original driver account", "Vehicle A", "Driver name", "Depot A", "Reason for cancellation", "Cancel abandoned start"])
    assert.ok(writable.includes(label));
  assert.match(writable, /<button[^>]*disabled/);
  const viewOnly = render(true);
  assert.match(viewOnly, /Depot A/);
  assert.doesNotMatch(viewOnly, /<form|Cancel abandoned start/);
});
