"""The approval gate: nothing sends without a human saying yes.

Drafts move pending -> approved -> sent, or pending -> rejected.
`send_approved` only touches approved drafts, and the actual sender
is injected -- the default NullSender just records what *would* have
been sent. There is deliberately no real SMTP code in this project.
"""

from .audit import AuditLog
from .models import Draft

_DRAFT_PROMPT = """Draft a short, polite reply from Prat, a 2nd-year
ECE student at DTU. Keep it under 80 words, no corporate filler.
From: {sender}
Subject: {subject}
Body: {body}"""


class ApprovalError(RuntimeError):
    pass


class NullSender:
    """Records sends instead of performing them."""

    def __init__(self):
        self.sent = []

    def send(self, draft: Draft):
        self.sent.append(draft)
        return f"recorded (not actually sent) to {draft.to}"


class ApprovalQueue:
    def __init__(self, provider, audit: AuditLog = None):
        self.provider = provider
        self.audit = audit or AuditLog()
        self.drafts = {}

    def draft_reply(self, email, classification) -> Draft:
        if not classification.needs_reply:
            raise ApprovalError(
                f"email {email.id} classified as not needing a reply"
            )
        body = self.provider.complete(
            _DRAFT_PROMPT.format(
                sender=email.sender, subject=email.subject,
                body=email.body[:2000],
            )
        )
        subject = email.subject
        if not subject.lower().startswith("re:"):
            subject = f"Re: {subject}"
        draft = Draft(email_id=email.id, to=email.sender,
                      subject=subject, body=body)
        draft.history.append("created")
        self.drafts[email.id] = draft
        self.audit.record("draft_created", email_id=email.id, to=email.sender)
        return draft

    def _get(self, email_id) -> Draft:
        try:
            return self.drafts[email_id]
        except KeyError:
            raise ApprovalError(f"no draft for email {email_id}") from None

    def approve(self, email_id, edited_body=None):
        draft = self._get(email_id)
        if draft.status != "pending":
            raise ApprovalError(
                f"draft for {email_id} is {draft.status}, not pending"
            )
        if edited_body is not None:
            draft.body = edited_body
            draft.history.append("edited")
        draft.status = "approved"
        draft.history.append("approved")
        self.audit.record("draft_approved", email_id=email_id)
        return draft

    def reject(self, email_id, reason=""):
        draft = self._get(email_id)
        if draft.status != "pending":
            raise ApprovalError(
                f"draft for {email_id} is {draft.status}, not pending"
            )
        draft.status = "rejected"
        draft.history.append(f"rejected: {reason}" if reason else "rejected")
        self.audit.record("draft_rejected", email_id=email_id, reason=reason)
        return draft

    def send_approved(self, sender=None):
        sender = sender or NullSender()
        results = []
        for draft in self.drafts.values():
            if draft.status != "approved":
                continue
            outcome = sender.send(draft)
            draft.status = "sent"
            draft.history.append("sent")
            self.audit.record("draft_sent", email_id=draft.email_id,
                              outcome=outcome)
            results.append((draft.email_id, outcome))
        return results

    def pending(self):
        return [d for d in self.drafts.values() if d.status == "pending"]
