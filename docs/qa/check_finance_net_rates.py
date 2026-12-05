import json, time, os
from datetime import datetime, timedelta, timezone
from pathlib import Path
from urllib.parse import urlsplit
from playwright.sync_api import sync_playwright, expect

HERE = Path(os.environ["TRICKEE_FINANCE_NET_QA_DIR"])
s = json.loads((HERE / "sessions.json").read_text())
actor = s["admin"]
name = "Synthetic browser tariff " + str(int(time.time()))
errors = []
BASE = os.environ.get("TRICKEE_FINANCE_QA_WEB", "http://127.0.0.1:13112")
BACK = os.environ.get("TRICKEE_FINANCE_QA_BACKEND", "http://127.0.0.1:18091")
assert all(
    urlsplit(u).scheme == "http" and urlsplit(u).hostname in {"127.0.0.1", "localhost"}
    for u in (BASE, BACK)
), "Only local QA servers are supported"
today = datetime.now(timezone.utc).date()
with sync_playwright() as p:
    browser = p.chromium.launch(headless=True)
    c = browser.new_context(
        viewport=dict(width=1440, height=900), service_workers="block"
    )
    c.add_init_script(
        'localStorage.setItem("trickee:access-token",'
        + json.dumps(actor["token"])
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
        route.fulfill(response=response)

    c.route("**/api/backend/**", proxy)
    page = c.new_page()
    page.set_default_timeout(45000)
    page.on("pageerror", lambda e: errors.append(str(e)))
    page.goto(BASE + "/admin#finance-management", wait_until="networkidle")
    page.get_by_label("Selected company", exact=True).select_option(s["partner_id"])
    page.wait_for_timeout(2000)
    rates_form = page.get_by_role(
        "heading", name="Local earnings and energy rates", exact=True
    ).locator("..")
    expect(rates_form).to_have_count(1)
    rates_form.get_by_text("Publish a new rate version", exact=True).click()
    rates_form.get_by_label("Rate name", exact=True).fill(name)
    rates_form.get_by_label("City / locality", exact=True).fill(
        "Synthetic test locality"
    )
    rates_form.get_by_label("Valid from", exact=True).fill(
        (today - timedelta(days=7)).isoformat()
    )
    rates_form.get_by_label("Valid through", exact=True).fill(
        (today + timedelta(days=30)).isoformat()
    )
    rates_form.get_by_label("Base fare / per-order amount", exact=True).fill("45")
    rates_form.get_by_label("Published source URL", exact=True).fill(
        "https://example.org/synthetic-browser-tariff"
    )
    rates_form.get_by_label("Source reviewed on", exact=True).fill(today.isoformat())
    rates_form.get_by_role(
        "checkbox", name="I reviewed the linked source", exact=False
    ).check()
    rates_form.get_by_role("button", name="Publish rate version", exact=True).click()
    expect(rates_form.get_by_role("checkbox", name=name, exact=False)).to_be_visible()
    rates_form.get_by_label("Assign rates to asset", exact=False).select_option(
        s["asset_id"]
    )
    rates_form.get_by_role("checkbox", name=name, exact=False).check()
    rates_form.get_by_role("button", name="Save assigned rates", exact=True).click()
    expect(rates_form.get_by_role("status")).to_contain_text("saved")
    assets = c.request.get(
        BACK + "/api/v1/finance/economics/assets",
        headers={"Authorization": "Bearer " + actor["token"]},
        params=dict(partner_id=s["partner_id"]),
    ).json()["data"]
    rates = c.request.get(
        BACK + "/api/v1/finance/economics/rates",
        headers={"Authorization": "Bearer " + actor["token"]},
        params=dict(partner_id=s["partner_id"]),
    ).json()["data"]
    rate = next(r for r in rates if r["name"] == name)
    assert (
        rate["id"]
        in next(a for a in assets if a["id"] == s["asset_id"])["rate_card_ids"]
    )
    assert rate["source_url"] == "https://example.org/synthetic-browser-tariff"
    page.screenshot(path=str(HERE / "admin-rates.png"), full_page=True)
    browser.close()
assert not errors, errors
print(
    "PASS: admin publishes a reviewed synthetic rate and assigns it to the intended finance asset through the real UI/API"
)
