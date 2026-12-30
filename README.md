# Claude Email Triage Agent

An email triage agent that classifies an inbox, ranks it by priority,
drafts replies — and then stops. Nothing is ever sent without a human
approving that specific draft first. That approval gate is the whole
point of the project; the classification is the easy part.

I built this because my inbox during internship season is a mix of
interview invites, assessment links that expire, college mail and
newsletters, and I wanted an agent I could actually trust near it.
Trust here means: offline by default, every action audit-logged, and
a hard gate between "drafted" and "sent".

## How it works

- `triage/providers.py` — provider-agnostic LLM interface. The default
  `MockProvider` is a deterministic keyword classifier that runs fully
  offline (no API key, no network). `ClaudeProvider` shows the shape
  of a real Claude-backed provider but refuses to run without an
  injected transport — it cannot make a network call by accident.
- `triage/classifier.py` — sends each email to the provider, parses
  the reply defensively (unknown category/priority fall back to safe
  defaults), sorts urgent-first.
- `triage/approval.py` — the gate. Drafts move
  `pending -> approved -> sent` or `pending -> rejected`. Approving
  can include an edited body. The sender is injected; the default
  `NullSender` only records what would have been sent. There is no
  real SMTP code in this repo, on purpose.
- `triage/audit.py` — append-only JSONL audit log of every
  classification, draft, approval, rejection and send.
- `data/sample_inbox.json` — six made-up emails (internship,
  assessment, college, bank alert, personal, newsletter). No real
  mail, no scraping.

## Run it

Python 3.10+, standard library only.

```bash
python -m triage.cli            # triage the sample inbox
python -m triage.cli --drafts   # also draft replies (still sends nothing)
python -m triage.cli --inbox my.json --audit audit.jsonl
python -m unittest discover -s tests
```

Actual output:

```
$ python -m triage.cli
Triaged 6 emails with provider 'mock-offline' (offline mock, nothing sent)
[urgent] internship reply    Action required: assessment expires today  <- assessments@example-hiring.in
[  high] internship reply    Shortlisted: Embedded Systems Internship interview  <- hr@example-startup.in
[  high] college    reply    Lab submission deadline moved  <- prof@example.edu
[normal] finance    no-reply Transaction alert: debit of Rs 499  <- alerts@example-bank.in
[normal] personal   reply    Dinner this weekend?  <- friend@example.com
[   low] newsletter no-reply Weekly digest: 12 new posts on embedded Rust  <- newsletter@example.dev
```

With `--drafts` it prints each pending draft and ends with
`Send step with no approvals: 0 sent.` — the gate doing its job.

## Using a real model later

Implement one class with `complete(prompt) -> str` (see
`ClaudeProvider`) and pass it to `triage()` / `ApprovalQueue`. The
approval gate and audit log don't change. A real sender would be
injected the same way — and only after the gate has earned it.
