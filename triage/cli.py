"""CLI demo over the sample inbox. Everything runs offline with the
mock provider; sending is recorded, never performed.

    python -m triage.cli                 # triage the sample inbox
    python -m triage.cli --drafts        # also draft replies
    python -m triage.cli --inbox my.json --audit audit.jsonl
"""

import argparse
import json
import sys

from .approval import ApprovalQueue, NullSender
from .audit import AuditLog
from .classifier import triage
from .models import Email
from .providers import MockProvider


def load_inbox(path):
    with open(path, encoding="utf-8") as handle:
        data = json.load(handle)
    if not isinstance(data, list):
        raise ValueError("inbox file must contain a JSON list of emails")
    return [Email.from_dict(item) for item in data]


def main(argv=None):
    parser = argparse.ArgumentParser(prog="email-triage")
    parser.add_argument("--inbox", default="data/sample_inbox.json")
    parser.add_argument("--drafts", action="store_true",
                        help="draft replies for emails that need one")
    parser.add_argument("--audit", help="also append audit entries to this file")
    args = parser.parse_args(argv)

    try:
        emails = load_inbox(args.inbox)
    except (OSError, ValueError, json.JSONDecodeError) as exc:
        print(f"cannot load inbox {args.inbox}: {exc}", file=sys.stderr)
        return 2

    provider = MockProvider()
    audit = AuditLog(path=args.audit)
    results = triage(emails, provider)

    print(f"Triaged {len(results)} emails with provider '{provider.name}' "
          "(offline mock, nothing sent)")
    for email, result in results:
        audit.record("classified", email_id=email.id,
                     category=result.category.value,
                     priority=result.priority.value)
        reply = "reply" if result.needs_reply else "no-reply"
        print(f"[{result.priority.value:>6}] {result.category.value:<10} "
              f"{reply:<8} {email.subject}  <- {email.sender}")

    if args.drafts:
        queue = ApprovalQueue(provider, audit=audit)
        for email, result in results:
            if result.needs_reply:
                draft = queue.draft_reply(email, result)
                print(f"\n--- draft for {email.id} (pending approval) ---")
                print(f"To: {draft.to}\nSubject: {draft.subject}\n{draft.body}")
        print(f"\n{len(queue.pending())} draft(s) waiting for approval. "
              "Nothing sends until each is approved.")
        # Show the gate working: approving nothing sends nothing.
        sent = queue.send_approved(NullSender())
        print(f"Send step with no approvals: {len(sent)} sent.")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
