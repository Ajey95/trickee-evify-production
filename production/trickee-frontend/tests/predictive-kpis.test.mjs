import assert from "node:assert/strict";
import fs from "node:fs";
import test from "node:test";
import React from "react";
import { renderToStaticMarkup } from "react-dom/server";
import ts from "typescript";

const path = new URL("../components/vehicle/PredictiveKpiCards.tsx", import.meta.url);
const compiled = ts.transpileModule(fs.readFileSync(path, "utf8"), {
  compilerOptions: { module: ts.ModuleKind.CommonJS, jsx: ts.JsxEmit.React, esModuleInterop: true },
}).outputText;
const exports = {};
const modules = {
  react: React,
  "@/components/ui/Card": { Card: ({ children }) => children },
  "lucide-react": { TrendingDown: () => null, TrendingUp: () => null, ShieldCheck: () => null, Activity: () => null },
};
new Function("exports", "require", compiled)(exports, (name) => modules[name]);

function cards(prediction) {
  const rendered = renderToStaticMarkup(React.createElement(exports.PredictiveKpiCards, { prediction }));
  return rendered.replace(/<[^>]*>/g, " ");
}

test("forecast does not substitute for a missing observed SOC or model error", () => {
  const text = cards({ actual_soc: 52, predicted_next_soc: 51.6 });
  assert.match(text, /Observed next SOC\s+Unavailable/);
  assert.doesNotMatch(text, /Verified SOC|Error: 0\.000/);
});

test("an observed zero and its matched error are displayed", () => {
  const text = cards({ actual_soc: 1, predicted_next_soc: 0.2, true_next_soc: 0, ai_error: 0.2 });
  assert.match(text, /Observed next SOC\s+0\.00%\s+Error: 0\.200/);
});
