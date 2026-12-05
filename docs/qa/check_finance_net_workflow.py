import json, re, os
from pathlib import Path
from urllib.parse import urlsplit
from playwright.sync_api import sync_playwright, expect

HERE = Path(os.environ["TRICKEE_FINANCE_NET_QA_DIR"])
sessions = json.loads((HERE / "sessions.json").read_text())
BASE = os.environ.get("TRICKEE_FINANCE_QA_WEB", "http://127.0.0.1:13112")
BACK = os.environ.get("TRICKEE_FINANCE_QA_BACKEND", "http://127.0.0.1:18091")
assert all(
    urlsplit(u).scheme == "http" and urlsplit(u).hostname in {"127.0.0.1", "localhost"}
    for u in (BASE, BACK)
), "This financial write test only supports local QA servers"
errors = []
failures = []
fault = {"expense": False}
with sync_playwright() as p:
    browser = p.chromium.launch(headless=True)

    def account(name, width=1536):
        actor = sessions[name]
        c = browser.new_context(
            viewport=dict(width=width, height=960),
            service_workers="block",
            timezone_id="Asia/Kolkata",
        )
        c.add_init_script(
            'localStorage.setItem("trickee:access-token",'
            + json.dumps(actor["token"])
            + ');sessionStorage.setItem("trickee:user-profile",'
            + json.dumps(json.dumps(actor["profile"]))
            + ");"
        )

        def proxy(route):
            u = urlsplit(route.request.url)
            response = route.fetch(
                url=BACK
                + "/api/v1/"
                + u.path.split("/api/backend/", 1)[1]
                + ("?" + u.query if u.query else ""),
                timeout=120000,
            )
            if (
                fault["expense"]
                and u.path.endswith("/economics/expenses")
                and route.request.method == "POST"
            ):
                fault["expense"] = False
                route.abort("failed")
                return
            if response.status >= 500:
                failures.append(dict(path=u.path, status=response.status))
            route.fulfill(response=response)

        c.route("**/api/backend/**", proxy)
        page = c.new_page()
        page.set_default_timeout(45000)
        page.on("pageerror", lambda e: errors.append(str(e)))
        return c, page

    c, page = account("viewer")
    page.goto(BASE + "/finance/earnings", wait_until="networkidle")
    page.wait_for_timeout(2000)
    expect(
        page.get_by_role("heading", name="Daily earnings", exact=True)
    ).to_be_visible(timeout=30000)
    expect(page.get_by_role("heading", name="Payouts and net earnings")).to_be_visible()
    expect(page.get_by_role("button", name="Review trip amount")).to_have_count(0)
    expect(page.get_by_text("Synthetic work vehicle", exact=True)).to_have_count(1)
    with page.expect_download() as download:
        page.get_by_role("button", name="Export daily breakdown").click()
    path = HERE / "daily.csv"
    download.value.save_as(path)
    assert (
        "energy_cost" in path.read_text()
        and "Synthetic work vehicle" in path.read_text()
    )
    page.screenshot(path=str(HERE / "finance-desktop.png"), full_page=True)
    denied = c.request.post(
        BACK + "/api/v1/admin/finance/economics/coverage",
        headers={"Authorization": "Bearer " + sessions["viewer"]["token"]},
        data=dict(
            partner_id=sessions["partner_id"],
            asset_id=sessions["asset_id"],
            action_id="forbidden",
            expected_revision=0,
            local_date="2026-12-04",
            earnings_complete=True,
            expenses_complete=True,
        ),
    )
    assert denied.status == 403
    c.close()
    c, page = account("admin")
    page.goto(BASE + "/admin#finance-management", wait_until="networkidle")
    page.get_by_label("Selected company", exact=True).select_option(
        sessions["partner_id"]
    )
    expect(
        page.get_by_role("heading", name="Local earnings and energy rates", exact=True)
    ).to_have_count(1)
    page.get_by_text(
        "Review daily earnings, expenses and trip amounts", exact=True
    ).click()
    expect(
        page.get_by_role("heading", name="Daily earnings", exact=True)
    ).to_be_visible()
    page.get_by_role("button", name="Review trip amount", exact=True).last.click()
    page.get_by_label("Reviewed amount", exact=True).fill("275")
    page.get_by_label("Bill or settlement reference", exact=True).fill(
        "Synthetic QA reviewed settlement"
    )
    page.get_by_role("button", name="Save documented amount", exact=True).click()
    expect(
        page.get_by_text("Synthetic QA reviewed settlement", exact=True)
    ).to_be_visible()
    page.screenshot(path=str(HERE / "admin-review.png"), full_page=True)
    result = c.request.get(
        BACK + "/api/v1/finance/economics",
        headers={"Authorization": "Bearer " + sessions["admin"]["token"]},
        params=dict(partner_id=sessions["partner_id"], asset_id=sessions["asset_id"]),
    )
    assert result.status == 200
    data = result.json()["data"]
    changed = next(t for t in data["trips"] if t["job_id"] == sessions["jobs"][0])
    assert (
        changed["effective_payout"] == 275
        and changed["effective_income_source"] == "documented"
        and changed["calculation"]["energy_cost"] == 4.44
    )
    assert len(data["daily"]) == 3 and any(r["net"] is None for r in data["daily"])
    before = sum(
        1
        for row in data["daily"]
        for expense in row["expenses"]
        if expense["amount"] == 17 and expense["note"] == "Synthetic lost response QA"
    )
    page.get_by_role("button", name="Review day", exact=True).last.click()
    editor = page.get_by_role(
        "heading", name=re.compile("Review " + changed["local_date"])
    ).locator("xpath=ancestor::section[1]")
    editor.get_by_label("Amount", exact=True).fill("17")
    editor.get_by_label("Receipt or explanation", exact=True).fill(
        "Synthetic lost response QA"
    )
    fault["expense"] = True
    editor.get_by_role("button", name="Save expense", exact=True).click()
    expect(editor.get_by_role("alert")).to_be_visible()
    editor.get_by_role("button", name="Save expense", exact=True).click()
    expect(editor.get_by_label("Amount", exact=True)).to_have_value("")
    latest = c.request.get(
        BACK + "/api/v1/finance/economics",
        headers={"Authorization": "Bearer " + sessions["admin"]["token"]},
        params=dict(partner_id=sessions["partner_id"], asset_id=sessions["asset_id"]),
    ).json()["data"]
    after = sum(
        1
        for row in latest["daily"]
        for expense in row["expenses"]
        if expense["amount"] == 17 and expense["note"] == "Synthetic lost response QA"
    )
    assert (
        after == before + 1
    ), f"Lost response created {after-before} expenses instead of one"
    c.close()
    c, page = account("viewer", 390)
    page.goto(BASE + "/finance/earnings", wait_until="networkidle")
    expect(page.get_by_role("heading", name="Day-by-day breakdown")).to_be_visible()
    assert page.evaluate("document.documentElement.scrollWidth<=window.innerWidth+1")
    page.screenshot(path=str(HERE / "finance-mobile.png"), full_page=True)
    c.close()
    browser.close()
assert not errors, errors
assert not failures, failures
(HERE / "result.json").write_text(
    json.dumps(
        dict(
            passed=True,
            checks=[
                "finance desktop charts and source breakdown",
                "read-only finance and admin-write denial",
                "authenticated CSV export",
                "integrated admin daily review",
                "admin documented amount correction preserves energy cost",
                "incomplete rows retain null net",
                "mobile viewport layout",
                "lost admin expense response and retry counts one expense",
            ],
            page_errors=errors,
            server_errors=failures,
        ),
        indent=2,
    )
)
print(
    "PASS: finance desktop/mobile, admin daily review/correction, shared API totals, permissions, CSV, no browser/server errors"
)
