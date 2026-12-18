# AI Content Approval Gate

A small, runnable model of the review gate that AI-generated marketing content goes through **before anything is published**: automated QA checks first, then a human approval decision, with every outcome written to an audit log.

> All brands, drafts, and reviewer decisions in this repo are **fictional sample data**. No client data is included.

## The problem

AI tools can draft social posts, captions, and video scripts in seconds, but drafts can carry invented claims, leftover template text, off-brand wording, or unapproved links. Publishing those hurts a small business's trust. The fix is a process: check every draft against clear rules, and keep a person as the final approver.

This is the same idea I use at AI2 Marketing, where AI outputs are reviewed through approval gates before publishing. This repo rebuilds that process as simple, testable code with made-up examples.

## The approach

```
AI draft ──► Automated QA checks ──► Human reviewer decision ──► Publish
                   │                          │
                   └─ fails ─► BLOCKED        └─ revise / reject ─► back to drafting
```

**Hard rule:** a draft that fails automated QA can never be approved, even if a reviewer clicks "approve."

Automated checks (defined in [`rules.json`](rules.json), so they can be changed without editing code):

| Check | What it catches |
| --- | --- |
| Required fields | Drafts missing an ID, brand, platform, or caption |
| Length and hashtags | Captions over the platform limit, too many hashtags |
| Banned claims | Risky phrases like "guaranteed" or "best in the world" |
| Placeholders | Leftover `{{variables}}`, `[insert ...]`, "TODO", or AI boilerplate |
| Brand voice | Off-brand words per brand, missing call to action |
| Links and contact | Links not on the approved list, phone numbers to confirm |

Statuses: `BLOCKED_BY_QA`, `PENDING_HUMAN_REVIEW`, `APPROVED_FOR_PUBLISH`, `REVISION_REQUESTED`, `REJECTED_BY_REVIEWER`.

## Tools

- Python 3 (standard library only, nothing to install)
- JSON for drafts, rules, and reviewer decisions
- JSON Lines audit log
- `unittest` for tests

## How to run

```bash
# QA only: clean drafts wait for a human reviewer
python3 approval_gate.py samples/drafts.json

# QA plus reviewer decisions
python3 approval_gate.py samples/drafts.json --decisions samples/reviewer_decisions.json

# Full report as JSON
python3 approval_gate.py samples/drafts.json --json

# Run the tests
python3 -m unittest discover -s tests -v
```

Example output:

```
[APPROVED_FOR_PUBLISH] D-001 (sample-restaurant, instagram)
[BLOCKED_BY_QA] D-002 (sample-restaurant, instagram)
    - banned or risky claim: 'guaranteed'
    - banned or risky claim: 'best in the world'
    - reviewer approval ignored: draft failed automated QA
[BLOCKED_BY_QA] D-003 (sample-restaurant, tiktok)
    - leftover placeholder or template text matching: \{\{.*?\}\}
[REVISION_REQUESTED] D-004 (sample-accounting, linkedin)
...
Summary: APPROVED_FOR_PUBLISH=1, BLOCKED_BY_QA=4, REVISION_REQUESTED=1
Ready to publish: D-001
```

Each run appends its decisions to `audit_log.jsonl` (ignored by git).

## What's in the repo

| File | Purpose |
| --- | --- |
| `approval_gate.py` | The QA checks, approval logic, and command-line tool |
| `rules.json` | QA rules and fictional brand guidelines |
| `samples/drafts.json` | Six fictional AI drafts, some clean and some flawed |
| `samples/reviewer_decisions.json` | Fictional reviewer decisions |
| `tests/test_approval_gate.py` | 9 unit tests |

## What this shows

- Designing an AI workflow with **human-in-the-loop approval**
- Turning QA and compliance habits into **repeatable, documented checks**
- Keeping rules separate from logic, and covering the gate with **tests**

## Possible next steps

- Read drafts from a Google Sheet or Airtable export
- Add an optional LLM-based review step whose findings still go to a human
- Deploy the checks as an AWS Lambda function (see my AWS Lambda QA automation repo)

## License

[MIT](LICENSE)
