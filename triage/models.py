"""Plain data types shared across the triage pipeline."""

from dataclasses import dataclass, field
from enum import Enum


class Category(Enum):
    INTERNSHIP = "internship"
    COLLEGE = "college"
    NEWSLETTER = "newsletter"
    FINANCE = "finance"
    PERSONAL = "personal"
    OTHER = "other"


class Priority(Enum):
    URGENT = "urgent"
    HIGH = "high"
    NORMAL = "normal"
    LOW = "low"

    @property
    def rank(self):
        return {"urgent": 0, "high": 1, "normal": 2, "low": 3}[self.value]


@dataclass(frozen=True)
class Email:
    id: str
    sender: str
    subject: str
    body: str
    received_at: str = ""  # ISO string, kept opaque on purpose

    @classmethod
    def from_dict(cls, data):
        missing = [k for k in ("id", "sender", "subject", "body") if k not in data]
        if missing:
            raise ValueError(f"email missing fields: {', '.join(missing)}")
        return cls(
            id=str(data["id"]),
            sender=str(data["sender"]),
            subject=str(data["subject"]),
            body=str(data["body"]),
            received_at=str(data.get("received_at", "")),
        )


@dataclass
class Classification:
    email_id: str
    category: Category
    priority: Priority
    reason: str
    needs_reply: bool


@dataclass
class Draft:
    email_id: str
    to: str
    subject: str
    body: str
    status: str = "pending"  # pending -> approved/rejected -> sent
    history: list = field(default_factory=list)
