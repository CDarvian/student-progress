import json
import logging
import time
from datetime import datetime, timezone
from threading import Lock


class JsonLog(logging.Formatter):
    def format(self, record):
        event = {
            "time": datetime.fromtimestamp(record.created, timezone.utc).isoformat(),
            "level": record.levelname,
            "event": getattr(record, "event", record.getMessage()),
        }
        for field in ("route", "status", "request_id", "duration_ms", "method"):
            if hasattr(record, field):
                event[field] = getattr(record, field)
        if record.exc_info:
            event["error_type"] = record.exc_info[0].__name__
        return json.dumps(event, ensure_ascii=False)


class Metrics:
    def __init__(self):
        self.lock = Lock()
        self.requests = 0
        self.errors = 0
        self.seconds = 0.0

    def observe(self, status, started):
        with self.lock:
            self.requests += 1
            self.errors += int(status >= 500)
            self.seconds += time.monotonic() - started

    def render(self, available, grades):
        with self.lock:
            samples = [
                ("progress_requests_total", self.requests),
                ("progress_errors_total", self.errors),
                ("progress_request_seconds_total", self.seconds),
                ("progress_database_up", int(available)),
            ]
        if available:
            samples.append(("progress_grades", grades))
        return "".join(f"{name} {value}\n" for name, value in samples)
