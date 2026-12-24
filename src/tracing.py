import json
from datetime import datetime, timezone
from uuid import uuid4

from src.config import RESULTS_DIR


class Trace:

    def __init__(self, mode):
        self.trace_id = str(uuid4())
        self.mode = mode
        self.events = []

    def add(self, event_type, **data):
        self.events.append({
            "timestamp": datetime.now(
                timezone.utc
            ).isoformat(),
            "event": event_type,
            **data
        })

    def save(self):
        RESULTS_DIR.mkdir(
            parents=True,
            exist_ok=True
        )

        path = RESULTS_DIR / "traces.jsonl"

        record = {
            "trace_id": self.trace_id,
            "mode": self.mode,
            "events": self.events
        }

        with path.open(
            "a", encoding="utf-8"
        ) as file:
            file.write(
                json.dumps(
                    record,
                    ensure_ascii=False
                ) + "\n"
            )

        return self.trace_id