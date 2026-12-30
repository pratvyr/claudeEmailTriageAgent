"""Turn provider output into a typed Classification, defensively.

Whatever model sits behind the provider, its text is untrusted input:
unknown categories/priorities fall back to safe defaults instead of
crashing the pipeline.
"""

from .models import Category, Classification, Priority

_CLASSIFY_PROMPT = """Classify this email for a college student.
Reply with exactly four lines: category=, priority=, needs_reply=, reason=.
Categories: internship, college, newsletter, finance, personal, other.
Priorities: urgent, high, normal, low.
From: {sender}
Subject: {subject}
Body: {body}"""


def _parse_fields(text):
    fields = {}
    for line in text.splitlines():
        if "=" in line:
            key, _, value = line.partition("=")
            fields[key.strip().lower()] = value.strip()
    return fields


def classify(email, provider) -> Classification:
    prompt = _CLASSIFY_PROMPT.format(
        sender=email.sender, subject=email.subject, body=email.body[:2000]
    )
    fields = _parse_fields(provider.complete(prompt))
    try:
        category = Category(fields.get("category", "other").lower())
    except ValueError:
        category = Category.OTHER
    try:
        priority = Priority(fields.get("priority", "normal").lower())
    except ValueError:
        priority = Priority.NORMAL
    return Classification(
        email_id=email.id,
        category=category,
        priority=priority,
        reason=fields.get("reason", "no reason given"),
        needs_reply=fields.get("needs_reply", "no").lower() in ("yes", "true"),
    )


def triage(emails, provider):
    """Classify all emails, most urgent first."""
    results = [(email, classify(email, provider)) for email in emails]
    results.sort(key=lambda pair: pair[1].priority.rank)
    return results
