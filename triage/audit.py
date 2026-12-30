"""Append-only audit log (JSON lines).

Every classification, draft, approval and send gets a line, so I can
always answer "what did the agent do, and did I approve it?".
"""

import json
import time


class AuditLog:
    def __init__(self, path=None, clock=time.time):
        self.path = path
        self.clock = clock
        self.entries = []

    def record(self, event, **details):
        entry = {"ts": self.clock(), "event": event, **details}
        self.entries.append(entry)
        if self.path:
            with open(self.path, "a", encoding="utf-8") as handle:
                handle.write(json.dumps(entry) + "\n")
        return entry

    def events(self, name=None):
        if name is None:
            return list(self.entries)
        return [e for e in self.entries if e["event"] == name]
