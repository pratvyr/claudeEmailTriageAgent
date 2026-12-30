import unittest

from triage.classifier import classify, triage
from triage.models import Category, Email, Priority
from triage.providers import ClaudeProvider, MockProvider, ProviderError


def email(subject, body, sender="someone@example.com", eid="x1"):
    return Email(id=eid, sender=sender, subject=subject, body=body)


class TestMockClassification(unittest.TestCase):
    def setUp(self):
        self.provider = MockProvider()

    def test_internship_interview_is_high_priority(self):
        result = classify(
            email("Shortlisted for internship interview",
                  "Please reply with availability tomorrow."),
            self.provider,
        )
        self.assertEqual(result.category, Category.INTERNSHIP)
        self.assertEqual(result.priority, Priority.HIGH)
        self.assertTrue(result.needs_reply)

    def test_urgent_assessment(self):
        result = classify(
            email("Action required: assessment expires today",
                  "Complete within 24 hours."),
            self.provider,
        )
        self.assertEqual(result.priority, Priority.URGENT)

    def test_newsletter_is_low_and_no_reply(self):
        result = classify(
            email("Weekly digest", "Unsubscribe anytime."),
            self.provider,
        )
        self.assertEqual(result.category, Category.NEWSLETTER)
        self.assertEqual(result.priority, Priority.LOW)
        self.assertFalse(result.needs_reply)

    def test_unknown_email_falls_back_to_other(self):
        result = classify(email("Hello", "Just saying hi."), self.provider)
        self.assertEqual(result.category, Category.OTHER)

    def test_triage_sorts_urgent_first(self):
        emails = [
            email("Weekly digest", "Unsubscribe.", eid="a"),
            email("Urgent: deadline today", "Action required.", eid="b"),
        ]
        ordered = triage(emails, self.provider)
        self.assertEqual(ordered[0][0].id, "b")


class TestProviderSafety(unittest.TestCase):
    def test_claude_provider_refuses_without_transport(self):
        with self.assertRaises(ProviderError):
            ClaudeProvider().complete("Classify this")

    def test_claude_provider_payload_shape(self):
        payload = ClaudeProvider(model="test-model").build_payload("hi")
        self.assertEqual(payload["model"], "test-model")
        self.assertEqual(payload["messages"][0]["content"], "hi")

    def test_claude_provider_with_fake_transport(self):
        import os
        os.environ["TEST_API_KEY"] = "not-a-real-key"
        try:
            provider = ClaudeProvider(
                transport=lambda payload: {"content": [{"text": "ok"}]},
                api_key_env="TEST_API_KEY",
            )
            self.assertEqual(provider.complete("hi"), "ok")
        finally:
            del os.environ["TEST_API_KEY"]

    def test_mock_unknown_prompt_is_labelled(self):
        self.assertIn("mock provider", MockProvider().complete("Write a poem"))


class TestEmailModel(unittest.TestCase):
    def test_from_dict_missing_field_raises(self):
        with self.assertRaises(ValueError):
            Email.from_dict({"id": "1", "sender": "a@b.c"})


if __name__ == "__main__":
    unittest.main()
