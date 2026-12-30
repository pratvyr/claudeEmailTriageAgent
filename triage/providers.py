"""LLM provider interface.

The pipeline only ever talks to an object with a `complete(prompt)`
method, so swapping the offline mock for a real model (Claude or
anything else) is a one-class change. The mock is the default and
needs no network, no API key, and no money -- which is how I want to
develop this until the approval flow is trustworthy.

ClaudeProvider below builds the request payload but refuses to send
anything unless a transport callable is injected. That keeps the
"no real network calls by accident" property testable.
"""

import os
import re


class ProviderError(RuntimeError):
    pass


class MockProvider:
    """Deterministic keyword-based stand-in for an LLM.

    It answers the two prompt shapes the pipeline sends:
    classification prompts and draft-reply prompts. Anything else
    gets a clearly-labelled placeholder instead of a fake answer.
    """

    name = "mock-offline"

    _CATEGORY_HINTS = [
        ("internship", ["internship", "interview", "shortlisted",
                        "assessment", "stipend", "offer letter"]),
        ("college", ["assignment", "lecture", "exam", "timetable",
                     "professor", "semester", "lab submission"]),
        ("finance", ["invoice", "payment", "bank", "transaction",
                     "receipt", "refund"]),
        ("newsletter", ["unsubscribe", "newsletter", "weekly digest",
                        "new post"]),
        ("personal", ["birthday", "dinner", "catch up", "miss you"]),
    ]
    _URGENT_HINTS = ["urgent", "deadline today", "within 24 hours",
                     "action required", "expires today"]
    _HIGH_HINTS = ["deadline", "interview", "shortlisted", "tomorrow",
                   "please reply", "assessment"]

    def complete(self, prompt: str) -> str:
        lowered = prompt.lower()
        if lowered.startswith("classify"):
            # Only scan the email itself, not the instruction boilerplate
            # (which literally lists every category and priority word).
            email_part = lowered.split("from:", 1)[-1]
            return self._classify(email_part)
        if lowered.startswith("draft"):
            return self._draft(prompt)
        return "[mock provider: no rule for this prompt]"

    @staticmethod
    def _has_hint(text, hints):
        # Word boundaries matter: "exam" must not match "example.com".
        return any(re.search(rf"\b{re.escape(hint)}\b", text) for hint in hints)

    def _classify(self, text):
        category = "other"
        for name, hints in self._CATEGORY_HINTS:
            if self._has_hint(text, hints):
                category = name
                break
        if self._has_hint(text, self._URGENT_HINTS):
            priority = "urgent"
        elif self._has_hint(text, self._HIGH_HINTS):
            priority = "high"
        elif category in ("newsletter",):
            priority = "low"
        else:
            priority = "normal"
        needs_reply = category in ("internship", "college", "personal")
        return (
            f"category={category}\npriority={priority}\n"
            f"needs_reply={'yes' if needs_reply else 'no'}\n"
            f"reason=mock keyword match for {category}"
        )

    def _draft(self, prompt):
        # The pipeline puts "Subject: ..." in the prompt; echo it back
        # in a short, human template. A real model would do better --
        # that is exactly why a human approves before anything sends.
        subject = "your email"
        for line in prompt.splitlines():
            if line.lower().startswith("subject:"):
                subject = line.split(":", 1)[1].strip()
                break
        return (
            f"Hi,\n\nThanks for writing about \"{subject}\". "
            "I've noted the details and will follow up shortly.\n\n"
            "Best,\nPrat"
        )


class ClaudeProvider:
    """Shape of a real Claude-backed provider, transport injected.

    Without a transport it raises instead of silently doing nothing,
    and it never reads an API key from anywhere except the
    environment variable named at construction time.
    """

    name = "claude"

    def __init__(self, model="claude-sonnet-4-5", transport=None,
                 api_key_env="ANTHROPIC_API_KEY"):
        self.model = model
        self.transport = transport
        self.api_key_env = api_key_env

    def build_payload(self, prompt: str) -> dict:
        return {
            "model": self.model,
            "max_tokens": 512,
            "messages": [{"role": "user", "content": prompt}],
        }

    def complete(self, prompt: str) -> str:
        if self.transport is None:
            raise ProviderError(
                "ClaudeProvider has no transport configured; "
                "refusing to make a network call. Use MockProvider "
                "for offline runs."
            )
        if not os.environ.get(self.api_key_env):
            raise ProviderError(f"{self.api_key_env} is not set")
        response = self.transport(self.build_payload(prompt))
        try:
            return response["content"][0]["text"]
        except (KeyError, IndexError, TypeError) as exc:
            raise ProviderError(f"unexpected provider response: {response!r}") from exc
