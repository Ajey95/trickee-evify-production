# Local finance net-earnings browser checks

These scripts use only synthetic records and loopback servers. They never perform real Google sign-in, contact a bill provider or seed a production database. Python needs the backend dependencies and Playwright/Chromium already installed. Use an empty temporary directory outside the repository.

From the repository root in PowerShell:

```powershell
$env:TRICKEE_FINANCE_NET_QA_DIR='D:/codex-build/finance-net-qa-new'
py docs/qa/finance_net_runtime.py
py -m uvicorn finance_net_runtime:app --app-dir docs/qa --host 127.0.0.1 --port 18091
```

In another terminal, start the built website on port 13112 (`npm run start -- --hostname 127.0.0.1 --port 13112` from `production/trickee-frontend`). The browser checks proxy authenticated API requests to the isolated fixture backend, including when the production website build normally targets its live backend. There are no real account tokens in the repository.

In a third terminal, with the same QA directory environment variable:

```powershell
py docs/qa/check_finance_net_workflow.py
py docs/qa/check_finance_net_rates.py
```

Checks cover desktop/phone finance views, CSV, read-only permissions, unique admin rate controls after company selection, documented trip corrections preserving costs, lost expense response/retry without duplicates, and admin rate publication/assignment. Screenshots and the result JSON stay in the temporary directory. Optional `TRICKEE_FINANCE_QA_WEB` and `TRICKEE_FINANCE_QA_BACKEND` values must remain HTTP loopback URLs.

Stop the two local servers, then clear the synthetic records and sessions:

```powershell
py docs/qa/finance_net_runtime.py --cleanup
```

The fixture overwrites its own database settings with the temporary SQLite path and refuses a QA directory inside the repository. Never run this fixture as a hosted application or use its test signing settings outside local QA.
