"""Sanitize application and Uvicorn handshake logs before formatting/handlers."""
import copy
import logging
import re


class PrivateLogFilter(logging.Filter):
    def filter(self, record):
        if record.name == "uvicorn.access" and isinstance(record.args, tuple) and len(record.args) == 5:
            # AccessFormatter unpacks this tuple itself. Preserve its shape while
            # removing the complete path/query, including opaque path handles.
            peer, method, _, version, status = record.args
            record.args = (peer, method, "[path]", version, status)
            return True
        message = record.getMessage()
        message = re.sub(r"(?:https?|wss?)://[^\s\"']+", "[url]", message)
        message = re.sub(r"/[^\s\"']*", "[path]", message)
        message = re.sub(r"(?i)\bBearer\s+[^\s\"']+", "Bearer [redacted]", message)
        message = re.sub(r"trickee\.ticket\.[A-Za-z0-9_.-]+", "trickee.ticket.[redacted]", message)
        message = re.sub(r"(?i)\b(ticket|access_token|refresh_token|authorization)\s*[=:]\s*[^\s,;]+", r"\1=[redacted]", message)
        if record.exc_info:
            message += " exception_type=" + record.exc_info[0].__name__
            record.exc_info = None
            record.exc_text = None
        record.msg, record.args, record.stack_info = message, (), None
        return True


def private_log_config():
    from uvicorn.config import LOGGING_CONFIG
    config = copy.deepcopy(LOGGING_CONFIG)
    config["filters"] = {"private": {"()": PrivateLogFilter}}
    for handler in config["handlers"].values():
        handler["filters"] = ["private"]
    return config


def install_private_record_factory():
    factory = logging.getLogRecordFactory()
    if getattr(factory, "_private_serving", False):
        return
    sanitizer = PrivateLogFilter()
    def private_factory(*args, **kwargs):
        record = factory(*args, **kwargs)
        sanitizer.filter(record)
        return record
    private_factory._private_serving = True
    logging.setLogRecordFactory(private_factory)
