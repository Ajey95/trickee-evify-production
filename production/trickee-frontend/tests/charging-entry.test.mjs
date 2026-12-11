import test from "node:test";
import assert from "node:assert/strict";
import fs from "node:fs";
import ts from "typescript";
import { createRequire } from "node:module";
import { renderToStaticMarkup } from "react-dom/server";
import React from "react";
const source = fs.readFileSync(new URL("../lib/charging-costing.ts", import.meta.url), "utf8");
const output = ts.transpileModule(source, { compilerOptions: { module: ts.ModuleKind.CommonJS } }).outputText;
const entry = {}; new Function("exports", output)(entry);
test("an existing stop keeps its immutable time and duration when it has no new costing snapshot", () => {
  const report = { started_at: "2026-12-04T05:45:00Z", duration_minutes: 30, energy_kwh: 5, energy_source: "driver_reported", location: { latitude: 9.9973, longitude: 76.3005, station_name: "Existing Kaloor stop" } };
  const cost = entry.chargingEntryInputs(report);
  assert.equal(cost.started_at, report.started_at);
  assert.equal(cost.duration_minutes, "30");
  assert.equal(cost.station_name, "Existing Kaloor stop");
  assert.equal(cost.meter_kwh, "5");
  assert.equal(cost.reported_amount, null);
});
test("the rendered list retains an older stop and offers adding its cost evidence", () => {
  const require = createRequire(import.meta.url);
  const code = ts.transpileModule(fs.readFileSync(new URL("../components/charging/ChargingCosts.tsx", import.meta.url), "utf8"), { compilerOptions: { module: ts.ModuleKind.CommonJS, jsx: ts.JsxEmit.ReactJSX } }).outputText;
  const exports = {};
  new Function("exports", "require", code)(exports, (id) => {
    if (id.startsWith("react")) return require(id);
    if (id.endsWith("/dealer")) return { amount: n => String(n), Pagination: () => null };
    if (id === "./CostExplanation") return { CostCard: ({ cost }) => { if (!cost) throw Error("Missing cost snapshot"); return null; } };
    return {};
  });
  const html = renderToStaticMarkup(React.createElement(exports.ReportList, { driver: true, items: [{ session_id: "legacy", asset_id: "asset", local_date: "2026-12-04", duration_minutes: 30, status: "pending", amount: null, can_edit: true, location: { station_name: "Existing Kaloor stop" } }] }));
  assert.match(html, /Existing Kaloor stop/);
  assert.match(html, /Add cost \/ bill to this stop/);
});
