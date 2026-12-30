import json
import os
import tempfile
import unittest

from triage.approval import ApprovalError, ApprovalQueue, NullSender
from triage.audit import AuditLog
from triage.classifier import classify
from triage.models import Email
from triage.providers import MockProvider


def internship_email():
    return Email(
        id="e1", sender="hr@example.in",
        subject="Internship interview",
        body="You are shortlisted. Please reply with availability.",
    )


class TestApprovalGate(unittest.TestCase):
    def setUp(self):
        self.provider = MockProvider()
        self.audit = AuditLog(clock=lambda: 0.0)
        self.queue = ApprovalQueue(self.provider, audit=self.audit)
        self.email = internship_email()
        self.classification = classify(self.email, self.provider)

    def test_draft_starts_pending_with_re_subject(self):
        draft = self.queue.draft_reply(self.email, self.classification)
        self.assertEqual(draft.status, "pending")
        self.assertTrue(draft.subject.startswith("Re: "))

    def test_nothing_sends_without_approval(self):
        self.queue.draft_reply(self.email, self.classification)
        sender = NullSender()
        self.assertEqual(self.queue.send_approved(sender), [])
        self.assertEqual(sender.sent, [])

    def test_approved_draft_sends_exactly_once(self):
        self.queue.draft_reply(self.email, self.classification)
        self.queue.approve("e1")
        sender = NullSender()
        results = self.queue.send_approved(sender)
        self.assertEqual(len(results), 1)
        self.assertEqual(self.queue.drafts["e1"].status, "sent")
        # Second send step must not resend.
        self.assertEqual(self.queue.send_approved(sender), [])

    def test_rejected_draft_never_sends(self):
        self.queue.draft_reply(self.email, self.classification)
        self.queue.reject("e1", reason="not interested")
        self.assertEqual(self.queue.send_approved(NullSender()), [])

    def test_double_approve_raises(self):
        self.queue.draft_reply(self.email, self.classification)
        self.queue.approve("e1")
        with self.assertRaises(ApprovalError):
            self.queue.approve("e1")

    def test_approve_unknown_draft_raises(self):
        with self.assertRaises(ApprovalError):
            self.queue.approve("nope")

    def test_no_draft_for_no_reply_email(self):
        newsletter = Email(id="n1", sender="news@example.dev",
                           subject="Weekly digest", body="Unsubscribe.")
        result = classify(newsletter, self.provider)
        with self.assertRaises(ApprovalError):
            self.queue.draft_reply(newsletter, result)

    def test_edit_on_approve_replaces_body(self):
        self.queue.draft_reply(self.email, self.classification)
        draft = self.queue.approve("e1", edited_body="My own words.")
        self.assertEqual(draft.body, "My own words.")
        self.assertIn("edited", draft.history)

    def test_audit_log_records_the_whole_flow(self):
        self.queue.draft_reply(self.email, self.classification)
        self.queue.approve("e1")
        self.queue.send_approved(NullSender())
        events = [e["event"] for e in self.audit.entries]
        self.assertEqual(
            events, ["draft_created", "draft_approved", "draft_sent"]
        )

    def test_audit_log_appends_jsonl_file(self):
        with tempfile.TemporaryDirectory() as tmp:
            path = os.path.join(tmp, "audit.jsonl")
            log = AuditLog(path=path, clock=lambda: 123.0)
            log.record("classified", email_id="e1")
            with open(path, encoding="utf-8") as handle:
                entry = json.loads(handle.readline())
            self.assertEqual(entry["event"], "classified")
            self.assertEqual(entry["ts"], 123.0)


if __name__ == "__main__":
    unittest.main()
