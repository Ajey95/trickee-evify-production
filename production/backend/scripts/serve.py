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
    p.add_argument("--workers", type=int, choices=range(1, 5), default=int(os.getenv("SERVING_WORKER_COUNT", "1")))
    a = p.parse_args()
    os.environ["SERVING_WORKER_COUNT"] = str(a.workers)
    if a.workers > 1:
        if a.app != "app.main:app" or a.factory:
            raise ValueError("Shared-state worker qualification applies only to the main application")
        from app.config import get_settings
        get_settings.cache_clear()
        get_settings()  # Validate shared limits/state before spawning children.
    if os.getenv("WS_QUERY_TICKET_COMPAT_ENABLED", "false").lower() == "true" and os.getenv("WS_QUERY_LOG_EXCLUSION_VERIFIED", "false").lower() != "true":
        raise ValueError("Query-ticket compatibility requires verified platform request-log exclusion")
    install_private_record_factory()
    logging.basicConfig(level=logging.INFO,format='%(asctime)s %(levelname)s %(message)s')
    import uvicorn
    uvicorn.run(a.app, factory=a.factory, host=a.host, port=a.port, workers=a.workers, log_config=private_log_config(), access_log=False, proxy_headers=False)


if __name__ == "__main__":
    main()
