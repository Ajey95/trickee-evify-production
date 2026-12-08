"""Uvicorn-only serving launch with credential-safe HTTP and WS diagnostics."""
import argparse
import os
import logging

from app.services.private_logging import install_private_record_factory, private_log_config


def main():
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("--app", default="app.main:app")
    p.add_argument("--factory", action="store_true")
    p.add_argument("--host", default="0.0.0.0")
    p.add_argument("--port", type=int, default=int(os.getenv("PORT", "8000")))
    a = p.parse_args()
    if os.getenv("WS_QUERY_TICKET_COMPAT_ENABLED", "false").lower() == "true" and os.getenv("WS_QUERY_LOG_EXCLUSION_VERIFIED", "false").lower() != "true":
        raise ValueError("Query-ticket compatibility requires verified platform request-log exclusion")
    install_private_record_factory()
    logging.basicConfig(level=logging.INFO,format='%(asctime)s %(levelname)s %(message)s')
    import uvicorn
    uvicorn.run(a.app, factory=a.factory, host=a.host, port=a.port, log_config=private_log_config(), access_log=False, proxy_headers=False)


if __name__ == "__main__":
    main()
