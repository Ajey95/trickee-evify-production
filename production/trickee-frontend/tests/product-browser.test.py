"""Real Chromium and Next routes with an isolated, in-memory HTTP fixture."""
import json
import os
import re
import unittest
from pathlib import Path
from urllib.parse import parse_qs, urlsplit
from playwright.sync_api import expect, sync_playwright

BASE = os.environ.get("PRODUCT_TEST_URL", "http://127.0.0.1:3149")
if urlsplit(BASE).hostname not in {"127.0.0.1", "localhost", "::1"}:
    raise ValueError("Product fixture requires a loopback Next server")


class ProductBrowser(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        spec_path = os.environ.get("PRODUCT_OPENAPI_PATH")
        cls.spec = json.loads(Path(spec_path).read_text()) if spec_path else None
        cls.pw = sync_playwright().start()
        cls.browser = cls.pw.chromium.launch()

    @classmethod
    def tearDownClass(cls):
        cls.browser.close()
        cls.pw.stop()

    def setUp(self):
        self.role = "driver"
        self.goal = None
        self.grants = {}
        self.writes = []
        self.days = {}
        self.revoked = False
        self.drop_goal_ack = False
        self.goal_conflict = False
        self.drop_review_ack = False
        self.hold_programme_read = False
        self.pending_programme_read = None
        self.ctx = self.browser.new_context(viewport={"width": 390, "height": 844}, service_workers="block")
        self.ctx.add_init_script("localStorage.setItem('trickee:access-token','isolated-browser-token')")
        self.ctx.route("**/*", self.route)
        self.ctx.route_web_socket("**/*", lambda socket: socket.close())
        self.page = self.ctx.new_page()
        self.errors = []
        self.console = []
        self.page.on("pageerror", lambda err: self.errors.append(str(err)))
        self.page.on("console", lambda msg: self.console.append({"level": msg.type, "text": msg.text})
                     if msg.type in {"error", "warning"} else None)

    def tearDown(self):
        self.assertEqual(self.errors, [])
        self.assertIn("Trickee", self.page.title())
        self.assertEqual(self.page.locator("nextjs-portal").count(), 0)
        unexpected = [message for message in self.console if message["level"] == "error"
                      and "Failed to load resource" not in message["text"]]
        self.assertEqual(unexpected, [])
        evidence = os.environ.get("PRODUCT_EVIDENCE_DIR")
        if evidence:
            (Path(evidence) / (self._testMethodName + "-console.json")).write_text(json.dumps(self.console))
        self.ctx.close()

    def route(self, route):
        req = route.request
        url = urlsplit(req.url)
        if url.hostname not in {"localhost", "127.0.0.1", "::1"}:
            return route.abort()
        if not url.path.startswith("/api/backend/"):
            return route.continue_()
        path = url.path.removeprefix("/api/backend")
        query = {k: v[0] for k, v in parse_qs(url.query).items()}
        data = req.post_data_json if req.method in {"POST", "PUT"} else None
        if self.spec is not None:
            from jsonschema import Draft202012Validator, RefResolver
            api_path = "/api/v1" + path
            matched = next((value for key, value in self.spec["paths"].items()
                            if re.fullmatch(re.sub(r"\{[^}]+\}", "[^/]+", key), api_path)), None)
            self.assertIsNotNone(matched, f"No canonical backend route for {req.method} {api_path}")
            operation = matched.get(req.method.lower())
            self.assertIsNotNone(operation, f"Unsupported backend method {req.method} {api_path}")
            for parameter in operation.get("parameters", []):
                if parameter.get("required") and parameter["in"] == "query":
                    self.assertIn(parameter["name"], query)
            if data is not None:
                schema = operation["requestBody"]["content"]["application/json"]["schema"]
                Draft202012Validator(schema, resolver=RefResolver.from_schema(self.spec)).validate(data)
        status = 200
        if data:
            self.writes.append((path, data))
        if path == "/auth/me":
            result = {"id": self.role, "role": self.role, "driver_id": "driver1" if self.role == "driver" else None, "full_name": "Fixture", "email": "fixture@example.invalid"}
        elif path.endswith("/economics/context"):
            result = {"assets": [{"id": "asset", "label": "Test scooter", "can_write": True, "timezone": "Asia/Kolkata", "partner_id": "p"}]}
        elif path.endswith("/insurance"):
            result = {"beneficiary_id": "driver", "state": "insufficient_data", "reason": "insufficient_eligible_pairs"}
        elif path.endswith("/planning/goal"):
            if data:
                if self.goal_conflict:
                    return route.fulfill(status=409, json={"detail": "Goal revision changed"})
                self.goal = {"revision": 1, "goal": data, "recorded_at": "2026-06-01T00:00:00Z", "command_hash": "digest"}
                if self.drop_goal_ack:
                    self.drop_goal_ack = False
                    return route.abort("connectionfailed")
            result = self.goal
            status = 200 if result else 404
        elif path.endswith("/planning/workday"):
            day = (data or query)["day"]
            if data:
                self.days[day] = {"revision": 1, "workday": data}
            result = self.days.get(day)
            status = 200 if result else 404
        elif path.endswith("/sharing"):
            if data:
                self.grants[path] = {"revision": data["expected_revision"] + 1, "granted": data["granted"], "active": data["granted"], "share_id": "driver-handle" if data["granted"] else None, "shared_fields": ["state", "emi_colours"] if "/planning/" in path else ["safety", "maintenance", "carbon", "pending_trips", "source_through"]}
            result = self.grants.get(path)
            status = 200 if result else 404
        elif path == "/mobile/finance/planning/forecast":
            result = {"state": "infeasible", "capacity": "insufficient", "required_km": "130", "data_through": "2026-06-01", "remaining_gap": "200.00", "unallocated_km": "10", "daily": [{"day": "2026-06-03", "required_km": "40"}], "weekly": [{"day": "2026-06-01", "required_km": "120"}], "obligations": [{"colour": "amber", "reported_paid": "0", "bank_settlement": "unverified", "reasons": ["downside_shortfall"]}], "calibration": {"issues_by_date": {}}} if self.goal else None
            status = 200 if result else 404
        elif path == "/finance/partners":
            result = [{"id": "p", "name": "Fixture fleet", "is_active": True, "timezone": "Asia/Kolkata"}]
        elif path == "/finance/dealer":
            result = {"demo": False, "accounts": []}
        elif path == "/finance/attention":
            result = {"items": []}
        elif path == "/finance/replay":
            result = None
        elif path.startswith("/finance/planning/"):
            status = 404 if self.revoked else 200
            result = {"state": "available", "emi_colours": ["amber"], "snapshot": {"cash": "PRIVATE SENTINEL"}}
        elif path.startswith("/finance/programmes/"):
            if self.hold_programme_read:
                self.pending_programme_read = route
                return
            result = {"safety": {"state": "insufficient_data"}, "maintenance": {"state": "fault"}, "carbon": {"avoided_kg_co2": "-3.25"}, "pending_trips": 1, "source_through": None}
        elif path.startswith("/admin/finance/programmes/"):
            if self.drop_review_ack:
                self.drop_review_ack = False
                return route.abort("connectionfailed")
            result = {"state": "internally_reviewed", "issued_units": 0}
        elif path == "/mobile/programmes/summary":
            result = {"safety": {"state": "insufficient_data"}, "maintenance": {"state": "fault"}, "carbon": {"avoided_kg_co2": "-3.25", "missing_trips": 2, "pending_trips": None}, "rewards": {"balance": 10, "benefits": []}, "credit": {}, "pending_trips": 1, "source_through": None}
        elif path == "/mobile/programmes/services" and data:
            result = {**data, "id": f"created-service-{len(self.writes)}", "revision": data["expected_revision"] + 1, "receipt_reference": "acknowledged-service-receipt"}
        elif path.endswith("/history"):
            result = {"entries": [], "next_offset": None}
        elif path.startswith("/finance/"):
            self.fail(f"Missing canonical finance fixture for {req.method} {path}")
        else:
            result = []
        route.fulfill(status=status, json={"success": True, "data": result} if status == 200 else {"detail": "Unavailable"})

    def button(self, text):
        return self.page.get_by_role("button", name=text, exact=True)

    def capture(self, name):
        evidence = os.environ.get("PRODUCT_EVIDENCE_DIR")
        if evidence:
            directory = Path(evidence)
            directory.mkdir(parents=True, exist_ok=True)
            self.page.screenshot(path=str(directory / name), full_page=True)

    def test_driver_goal_coverage_and_independent_consent(self):
        p = self.page
        p.goto(BASE + "/work-plan")
        self.button("Goal").click()
        p.get_by_label("Total closing cash").fill("500.00")
        p.get_by_label("Cash buffer").fill("40")
        p.get_by_label("Downside receipt factor (0 to 1)").fill("0.75")
        self.button("Add Obligation").click()
        p.get_by_label("Installment ID").fill("emi1")
        p.get_by_label("Obligation type").select_option("emi")
        p.get_by_label("Due date", exact=True).fill("2026-12-20")
        p.get_by_label("Face amount").fill("1000.00")
        p.get_by_label("Paid at cash close").fill("0")
        p.get_by_label("Cash earmarked at close").fill("200")
        self.button("Save goal").click()
        expect(p.get_by_text("Effective goal revision", exact=False)).to_contain_text("1")
        self.assertEqual(self.goal["goal"]["snapshot"]["paid_at_close"], {"emi1": "0"})
        self.assertIsNone(self.goal["goal"]["obligations"][0]["paid"])
        self.button("Forecast").click()
        expect(p.get_by_text("downside_shortfall", exact=True)).to_have_count(0)
        self.button("Show calculation evidence").click()
        expect(p.get_by_text("downside_shortfall", exact=True)).to_be_visible()
        expect(p.get_by_text("Bank settlement · unverified")).to_be_visible()
        self.capture("work-plan-mobile.png")
        self.button("Workdays").click()
        boxes = p.get_by_role("checkbox", name="Confirm no work", exact=False)
        expect(boxes).to_have_count(28)
        boxes.first.check()
        p.get_by_label("Evidence reference for selected no-work days").fill("driver-calendar")
        self.button("Record 1 selected no-work dates").click()
        expect(p.get_by_text("Recorded revision 1", exact=True)).to_be_visible()
        self.assertEqual(len(self.days), 1)
        self.button("Sharing").click()
        self.button("Grant sharing").click()
        self.button("Show handle for copying").click()
        expect(p.get_by_text("driver-handle", exact=True)).to_be_visible()
        self.button("Revoke sharing").click()
        expect(p.get_by_text("Private", exact=True)).to_be_visible()
        expect(p.get_by_text("driver-handle", exact=True)).to_have_count(0)
        p.goto(BASE + "/programmes")
        self.button("Sharing").click()
        expect(self.button("Grant sharing")).to_be_visible()
        self.button("Carbon").click()
        expect(p.get_by_text("Signed avoided emissions: -3.25 kg CO₂")).to_be_visible()
        self.assertLessEqual(p.evaluate("document.documentElement.scrollWidth"), 390)
        self.capture("programmes-mobile.png")

    def test_sequential_service_entries_start_independent_records(self):
        p = self.page
        p.goto(BASE + "/programmes")
        self.button("Service").click()
        key = p.get_by_label("Service record key", exact=True)
        revision = p.get_by_label("Current service revision", exact=True)
        first_key = key.input_value()
        p.get_by_label("Service date", exact=True).fill("2026-06-01")
        p.get_by_label("Odometer reading (km)", exact=True).fill("100.000")
        p.get_by_label("Service evidence source", exact=True).fill("first-service")
        self.button("Record service").click()
        expect(revision).to_have_value("1")
        expect(p.get_by_text("Receipt reference · acknowledged-service-receipt", exact=True)).to_be_visible()
        first = self.writes[-1][1]
        self.assertEqual(first["record_key"], first_key)
        self.assertEqual(first["expected_revision"], 0)
        self.button("New service entry").click()
        expect(key).not_to_have_value(first_key)
        self.assertTrue(key.input_value())
        expect(revision).to_have_value("0")
        for label in ["Service date", "Odometer reading (km)", "Service evidence source"]:
            expect(p.get_by_label(label, exact=True)).to_have_value("")
        expect(p.get_by_text("Receipt reference · acknowledged-service-receipt", exact=True)).to_have_count(0)
        expect(p.get_by_role("status").filter(has_text="Recorded by server.")).to_have_count(0)
        p.get_by_label("Service date", exact=True).fill("2026-06-02")
        p.get_by_label("Odometer reading (km)", exact=True).fill("110.000")
        p.get_by_label("Service evidence source", exact=True).fill("second-service")
        self.button("Record service").click()
        expect(revision).to_have_value("1")
        second = self.writes[-1][1]
        self.assertNotEqual(second["record_key"], first_key)
        self.assertNotEqual(second["action_id"], first["action_id"])
        self.assertEqual(second["expected_revision"], 0)
        self.assertEqual(second["serviced_on"], "2026-06-02")
        self.assertEqual(second["odometer_km"], "110.000")

    def test_shared_projection_revocation_and_admin_review(self):
        self.role = "finance_partner"
        p = self.page
        p.set_viewport_size({"width": 1280, "height": 900})
        p.goto(BASE + "/finance/shared")
        p.get_by_text("Use a sharing reference", exact=True).click()
        p.get_by_label("Budget consent handle").fill("driver-handle")
        self.button("Open shared summary").click()
        expect(p.get_by_text("Shared EMI coverage: amber", exact=False)).to_be_visible()
        self.button("Show shared evidence").click()
        self.assertNotIn("PRIVATE SENTINEL", p.locator("body").inner_text())
        self.revoked = True
        self.button("Open shared summary").click()
        expect(p.get_by_text("Shared EMI coverage: amber", exact=False)).to_have_count(0)
        expect(p.get_by_label("Budget consent handle")).to_have_value("")
        expect(p.get_by_role("option", name="Programme policy")).to_have_count(0)
        self.role = "trickee_admin"
        p.reload()
        p.get_by_text("Use a sharing reference", exact=True).click()
        p.get_by_label("Reporting month (first date)").fill("2026-06-01")
        self.button("Open reporting month").click()
        p.get_by_label("View", exact=True).select_option("Shared programmes")
        p.get_by_label("Programme consent handle").fill("programme-handle")
        self.button("Open shared summary").click()
        packet = {"asset_id":"asset", "partner_id":"p", "month":"2026-06-01", "case_id":"case1", "expected_revision":2, "evidence_reference":"driver-evidence"}
        reference = "trickee-case-v1:"+json.dumps(packet)
        p.get_by_label("Driver-supplied review reference").fill(reference)
        self.button("Inspect review reference").click()
        p.get_by_label("Independent registry reference (optional)").fill("fixture-registry-ref")
        self.hold_programme_read = True
        with p.expect_request(lambda request: "/finance/programmes/programme-handle/summary" in request.url):
            self.button("Open shared summary").click()
        p.evaluate("() => new Promise(resolve => requestAnimationFrame(() => requestAnimationFrame(resolve)))")
        expect(p.get_by_label("Driver-supplied review reference")).to_have_value(reference)
        expect(self.button("Record internal review")).to_be_disabled()
        self.assertIsNotNone(self.pending_programme_read)
        self.hold_programme_read = False
        self.pending_programme_read.fulfill(json={"success": True, "data": {"safety": {"state": "insufficient_data"}, "maintenance": {"state": "fault"}, "carbon": {"avoided_kg_co2": "-3.25"}, "pending_trips": 1, "source_through": None}})
        expect(self.button("Record internal review")).to_be_enabled()
        self.drop_review_ack = True
        self.button("Record internal review").click()
        expect(p.get_by_role("status").filter(has_text="Acknowledgement unavailable")).to_be_visible()
        expect(p.get_by_label("Driver-supplied review reference")).to_have_value(reference)
        expect(p.get_by_label("Independent registry reference (optional)")).to_have_value("fixture-registry-ref")
        uncertain = self.writes[-1][1]
        self.button("Record internal review").click()
        expect(p.get_by_text("Status · internally_reviewed")).to_be_visible()
        path, body = self.writes[-1]
        self.assertEqual(body, uncertain)
        self.assertEqual(path, "/admin/finance/programmes/programme-handle/credit-cases")
        self.assertEqual(body["expected_revision"], 2)
        self.assertNotIn("partner_id", body)
        self.capture("programme-admin-desktop.png")

    def test_lost_acknowledgement_and_revision_conflict(self):
        p = self.page
        p.goto(BASE + "/work-plan")
        self.button("Goal").click()
        p.get_by_label("Total closing cash").fill("0")
        p.get_by_label("Cash buffer").fill("0")
        p.get_by_label("Downside receipt factor (0 to 1)").fill("1")
        self.drop_goal_ack = True
        self.button("Save goal").click()
        expect(p.get_by_role("status").filter(has_text="Acknowledgement unavailable")).to_be_visible()
        first = self.writes[-1][1]
        self.button("Save goal").click()
        expect(p.get_by_text("Latest recorded revision", exact=False)).to_contain_text("1")
        self.assertEqual(first, self.writes[-1][1])
        self.goal_conflict = True
        p.get_by_label("Cash buffer").fill("10")
        self.button("Save goal").click()
        expect(p.get_by_role("status").filter(has_text="Conflict")).to_be_visible()
        self.assertNotEqual(first["action_id"], self.writes[-1][1]["action_id"])
        expect(self.button("Save goal")).to_be_disabled()
        self.button("Reload latest goal").click()
        expect(p.get_by_label("Cash buffer")).to_have_value("0")


if __name__ == "__main__":
    unittest.main()
