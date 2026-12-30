# Report — Claude Email Triage Agent

Date: 2026-12-30
Author: Prat (2nd-year BTech ECE, DTU)

## Objective

Prototype an AI agent that helps with a real inbox — classify,
prioritise, draft replies — without ever being able to send mail on
its own. The interesting engineering is the safety structure around
the model, not the model call itself.

## How it works

- A provider interface (`complete(prompt) -> str`) keeps the pipeline
  model-agnostic. The default mock provider classifies with keyword
  rules, fully offline and deterministic, so the whole system is
  testable without API keys or cost.
- `ClaudeProvider` builds a real Claude API payload but raises unless
  a transport callable and API-key environment variable are provided.
  No network code ships in the repo.
- Classifications are parsed defensively: malformed model output
  degrades to `other`/`normal` instead of crashing.
- Drafts enter an approval queue. Only `approved` drafts can be sent,
  sending is done by an injected sender (default records only), and
  every step is written to an append-only JSONL audit log.

## Tests actually run

`python -m unittest discover -s tests` — **20 tests, all passing**
(Python 3.12). Including the safety properties: nothing sends without
approval, an approved draft sends exactly once, rejected drafts never
send, double-approval raises, no draft is created for no-reply mail,
and `ClaudeProvider` refuses to run without a transport.

Two real bugs were caught while building this, both in the mock
classifier: it first matched keywords in its own prompt template
(which lists every category), then matched "exam" inside
"example.com". Fixed by scanning only the email portion of the prompt
and using word-boundary matching. Keeping those in the report because
they're exactly the kind of thing the approval gate exists for.

CLI verified by hand against the sample inbox (output in README).

## Honest limitations

- The mock classifier is keyword matching — it will misclassify real
  mail regularly. It exists to exercise the pipeline, not to be smart.
- Draft replies from the mock are templates. A real model would write
  better ones, which is precisely why approval stays mandatory.
- No real inbox integration (no IMAP/Gmail), no real sending, no
  threading, no attachment handling. Sample data is invented.
- Priority is a single label; no deadlines are extracted from bodies.

## Next steps

1. Wire a real Claude transport behind an explicit flag, keep mock as
   default, and compare classifications on the sample inbox.
2. Add deadline extraction ("expires today", dates) into priority.
3. A tiny review UI for approve/edit/reject instead of CLI prints.
4. Only then consider a real sender, still behind the same gate.
