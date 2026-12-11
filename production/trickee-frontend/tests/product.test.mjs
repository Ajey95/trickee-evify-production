import assert from "node:assert/strict";
import test from "node:test";
import { existsSync } from "node:fs";
const url = new URL("../product/model.ts", import.meta.url);
const m = existsSync(url) ? await import(url) : {};
const presentation = await import('../product/presentation.ts');
test('financial display preserves unknown, zero and signed amounts without nonfinite coordinates',()=>{
  assert.equal(presentation.quantity(null),null);
  assert.equal(presentation.quantity(''),null);
  assert.equal(presentation.quantity('  '),null);
  assert.equal(presentation.quantity('0'),0);
  assert.equal(presentation.quantity('-2.50'),-2.5);
  assert.equal(presentation.quantity('Infinity'),null);
  assert.deepEqual(presentation.points([{day:'2026-12-01',required_km:null},{day:'2026-12-02',required_km:'0'}],'required_km'),[{label:'2026-12-01',value:null},{label:'2026-12-02',value:0}]);
});
test("command retries retain identity only for an unchanged uncertain write", () => {
  assert.equal(typeof m.CommandBook, "function");
  let i = 0;
  const b = new m.CommandBook(() => String(++i));
  const x = b.begin("goal", "A", { expected_revision: 2, cash: "0" });
  assert.throws(() =>
    b.begin("goal", "A", { expected_revision: 2, cash: "0" })
  );
  b.finish(x, "uncertain");
  const y = b.begin("goal", "A", { expected_revision: 2, cash: "0" });
  assert.equal(x.id, y.id);
  b.finish(y, "uncertain");
  const z = b.begin("goal", "A", { expected_revision: 2, cash: "1" });
  assert.notEqual(z.id, x.id);
  b.finish(z, "uncertain");
  const changed = b.begin("goal", "B", { expected_revision: 2, cash: "1" });
  assert.notEqual(changed.id, z.id);
});
test("calibration days are the 28 closed local dates, clamped to month end", () => {
  assert.equal(typeof m.coverageDays, "function");
  const days = m.coverageDays("2024-02-01", "2024-03-15");
  assert.equal(days.length, 28);
  assert.equal(days[0], "2024-02-29");
  assert.equal(days.at(-1), "2024-02-02");
  assert.equal(m.coverageDays("2024-03-01", "2024-03-01")[0], "2024-02-29");
});
test("goal editor retains zero, unknown payment and stable obligation keys", () => {
  assert.equal(typeof m.goalBody, "function");
  const d = m.newGoal("2026-06-01");
  d.cash = "500";
  d.buffer = "40";
  d.downside = "0.75";
  d.obligations = [
    {
      id: "emi",
      kind: "emi",
      amount: "700.00",
      due: "2026-06-03",
      paid: "",
      observed_on: "",
      payment_reference: "",
      payment_funding: "unknown",
      scheduled_plan_id: "",
      earmark: "0",
      baseline: "",
    },
  ];
  const b = m.goalBody(d);
  assert.deepEqual(b.snapshot.earmarks, { emi: "0" });
  assert.deepEqual(b.snapshot.paid_at_close, { emi: null });
  assert.equal(b.obligations[0].paid, null);
  assert.equal(b.settlements, null);
  assert.deepEqual(m.goalBody(m.editGoal(b)), b);
});

test("a review packet discloses only submitted case metadata and rejects a mismatched partner or month", () => {
  assert.equal(typeof m.reviewPacket, "function");
  const sc = { partner: "p", asset: "a", month: "2026-06-01" };
  const value = m.reviewPacket(sc, {
    case_id: "case",
    revision: 3,
    month: sc.month,
    current_state: "submitted",
    evidence_reference: "declaration",
    audit: ["private"],
    registry_reference: "private",
  });
  assert.deepEqual(m.parseReview(value, "p", sc.month), {
    partner_id: "p",
    asset_id: "a",
    month: sc.month,
    case_id: "case",
    expected_revision: 3,
    evidence_reference: "declaration",
  });
  assert.throws(() => m.parseReview(value, "other", sc.month));
  assert.throws(() => m.parseReview(value, "p", "2026-07-01"));
  assert.throws(() =>
    m.reviewPacket(sc, { current_state: "coverage_unknown" })
  );
});

test("invalid input preserves the exact field location and HTTP status", () => {
  const err = m.httpError(422, {
    detail: [
      { loc: ["body", "obligations", 0, "paid"], msg: "Invalid payment" },
    ],
  });
  assert.equal(err.status, 422);
  assert.match(err.message, /obligations\.0\.paid/);
});
test("partner projections discard private values even if mistakenly added to an aggregate response", () => {
  const data = {
    state: "available",
    emi_colours: ["amber"],
    snapshot: { cash: "999" },
    share_id: "private",
  };
  assert.deepEqual(m.sharedProjection(data, m.budgetFields), {
    state: "available",
    emi_colours: ["amber"],
  });
});

test("closing cash available outside earmarks is exact to the cent and withholds invalid declarations", () => {
  assert.equal(typeof m.availableCash, "function");
  assert.equal(
    m.availableCash("999999999999.99", ["0.01", "999999999999.97"]),
    "0.01"
  );
  assert.equal(m.availableCash("500", ["200", ""]), "300.00");
  assert.equal(m.availableCash("", []), null);
  assert.equal(m.availableCash("1", ["2"]), null);
});

test("valid obligation keys do not inherit a missing earmark from Object.prototype", () => {
  for (const id of ["constructor", "__proto__", "toString"]) {
    const draft = m.newGoal("2026-06-01");
    draft.cash = "0";
    draft.buffer = "0";
    draft.downside = "1";
    draft.obligations = [
      {
        id,
        kind: "emi",
        due: "2026-06-03",
        amount: "10",
        baseline: "0",
        paid: "",
        observed_on: "",
        payment_reference: "",
        payment_funding: "unknown",
        scheduled_plan_id: "",
        earmark: "",
      },
    ];
    const wire = JSON.parse(JSON.stringify(m.goalBody(draft)));
    const edited = m.editGoal(wire);
    assert.equal(edited.obligations[0].earmark, "");
    assert.deepEqual(m.goalBody(edited), wire);
  }
});
