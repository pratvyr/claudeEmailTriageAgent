"""Approval-gated email triage agent (offline mock by default)."""

from .approval import ApprovalQueue, NullSender
from .classifier import classify, triage
from .models import Category, Email, Priority
from .providers import ClaudeProvider, MockProvider

__all__ = [
    "ApprovalQueue", "NullSender", "classify", "triage",
    "Category", "Email", "Priority", "ClaudeProvider", "MockProvider",
]
