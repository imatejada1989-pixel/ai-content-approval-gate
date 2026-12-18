#!/usr/bin/env python3
"""AI Content Approval Gate.

A small, dependency-free simulation of the review gate an AI content workflow
passes through before anything is published: automated QA checks first, then a
human approval decision. Drafts that fail an automated check are blocked and
never reach publishing. Every decision is written to an audit log.

All sample data in this repository is fictional.

Usage:
    python3 approval_gate.py samples/drafts.json
    python3 approval_gate.py samples/drafts.json --decisions samples/reviewer_decisions.json
    python3 approval_gate.py samples/drafts.json --json > report.json
"""
from __future__ import annotations

import argparse
import json
import re
import sys
from datetime import datetime, timezone
from pathlib import Path

HERE = Path(__file__).resolve().parent

# Statuses used by the gate
BLOCKED = "BLOCKED_BY_QA"          # failed one or more automated checks
PENDING = "PENDING_HUMAN_REVIEW"   # passed QA, waiting for a person
APPROVED = "APPROVED_FOR_PUBLISH"  # passed QA and approved by a reviewer
REJECTED = "REJECTED_BY_REVIEWER"  # passed QA but a reviewer sent it back
REVISION = "REVISION_REQUESTED"


def load_json(path: Path):
    with open(path, encoding="utf-8") as f:
        return json.load(f)


def check_required_fields(draft: dict, rules: dict) -> list[str]:
    return [f"missing required field: {k}" for k in rules["required_fields"] if not str(draft.get(k, "")).strip()]


def check_length(draft: dict, rules: dict) -> list[str]:
    issues = []
    platform = draft.get("platform", "").lower()
    limit = rules["max_caption_chars"].get(platform)
    caption = draft.get("caption", "")
    if limit is None:
        issues.append(f"unknown platform: {platform or '(none)'}")
    elif len(caption) > limit:
        issues.append(f"caption is {len(caption)} chars, over the {platform} limit of {limit}")
    tags = draft.get("hashtags", [])
    if len(tags) > rules["max_hashtags"]:
        issues.append(f"{len(tags)} hashtags, over the limit of {rules['max_hashtags']}")
    return issues


def check_banned_claims(draft: dict, rules: dict) -> list[str]:
    text = f"{draft.get('caption', '')} {draft.get('on_screen_text', '')}".lower()
    return [f"banned or risky claim: '{p}'" for p in rules["banned_phrases"] if p in text]


def check_placeholders(draft: dict, rules: dict) -> list[str]:
    text = f"{draft.get('caption', '')} {draft.get('on_screen_text', '')}"
    issues = []
    for pattern in rules["placeholder_patterns"]:
        if re.search(pattern, text, flags=re.IGNORECASE):
            issues.append(f"leftover placeholder or template text matching: {pattern}")
    return issues


def check_brand_voice(draft: dict, rules: dict) -> list[str]:
    brand = rules["brands"].get(draft.get("brand_id", ""))
    if brand is None:
        return [f"unknown brand_id: {draft.get('brand_id', '(none)')}"]
    text = draft.get("caption", "").lower()
    issues = [f"off-brand word for {brand['name']}: '{w}'" for w in brand["avoid_words"] if w in text]
    if brand.get("require_cta") and not any(c in text for c in rules["cta_phrases"]):
        issues.append("no call to action found")
    return issues


def check_links_and_contact(draft: dict, rules: dict) -> list[str]:
    text = draft.get("caption", "")
    issues = []
    for url in re.findall(r"https?://[^\s)]+", text):
        if not any(url.startswith(allowed) for allowed in rules["allowed_link_prefixes"]):
            issues.append(f"link not on the approved list: {url}")
    if re.search(r"\b\d{3}[-.\s]\d{3}[-.\s]\d{4}\b", text):
        issues.append("phone number in caption (confirm it is the approved business number)")
    return issues


CHECKS = [
    ("required_fields", check_required_fields),
    ("length_and_hashtags", check_length),
    ("banned_claims", check_banned_claims),
    ("placeholders", check_placeholders),
    ("brand_voice", check_brand_voice),
    ("links_and_contact", check_links_and_contact),
]


def run_qa(draft: dict, rules: dict) -> dict:
    results = {}
    for name, fn in CHECKS:
        results[name] = fn(draft, rules)
    failed = [n for n, issues in results.items() if issues]
    return {"passed": not failed, "failed_checks": failed, "issues": [i for v in results.values() for i in v]}


def apply_gate(draft: dict, rules: dict, decisions: dict) -> dict:
    qa = run_qa(draft, rules)
    record = {
        "draft_id": draft.get("draft_id"),
        "brand_id": draft.get("brand_id"),
        "platform": draft.get("platform"),
        "qa_passed": qa["passed"],
        "issues": qa["issues"],
    }
    if not qa["passed"]:
        # Hard gate: a draft that fails QA can never be approved, even if a reviewer clicked approve.
        record["status"] = BLOCKED
        decision = decisions.get(draft.get("draft_id"))
        if decision and decision.get("decision") == "approve":
            record["issues"].append("reviewer approval ignored: draft failed automated QA")
        return record

    decision = decisions.get(draft.get("draft_id"))
    if not decision:
        record["status"] = PENDING
    elif decision.get("decision") == "approve":
        record["status"] = APPROVED
        record["reviewer"] = decision.get("reviewer", "unknown")
    elif decision.get("decision") == "revise":
        record["status"] = REVISION
        record["reviewer"] = decision.get("reviewer", "unknown")
        record["reviewer_note"] = decision.get("note", "")
    else:
        record["status"] = REJECTED
        record["reviewer"] = decision.get("reviewer", "unknown")
        record["reviewer_note"] = decision.get("note", "")
    return record


def main(argv=None) -> int:
    parser = argparse.ArgumentParser(description="Run AI content drafts through a QA + human approval gate.")
    parser.add_argument("drafts", type=Path, help="JSON file with a list of drafts")
    parser.add_argument("--rules", type=Path, default=HERE / "rules.json", help="QA rules (default: rules.json)")
    parser.add_argument("--decisions", type=Path, help="Optional JSON file with reviewer decisions")
    parser.add_argument("--log", type=Path, default=HERE / "audit_log.jsonl", help="Audit log path (JSON Lines)")
    parser.add_argument("--json", action="store_true", help="Print the full report as JSON")
    args = parser.parse_args(argv)

    drafts = load_json(args.drafts)
    rules = load_json(args.rules)
    decisions = {}
    if args.decisions:
        decisions = {d["draft_id"]: d for d in load_json(args.decisions)}

    report = [apply_gate(d, rules, decisions) for d in drafts]

    run_time = datetime.now(timezone.utc).isoformat(timespec="seconds")
    with open(args.log, "a", encoding="utf-8") as log:
        for r in report:
            log.write(json.dumps({"run_at": run_time, **r}) + "\n")

    if args.json:
        print(json.dumps(report, indent=2))
    else:
        counts: dict[str, int] = {}
        for r in report:
            counts[r["status"]] = counts.get(r["status"], 0) + 1
            print(f"[{r['status']}] {r['draft_id']} ({r['brand_id']}, {r['platform']})")
            for issue in r["issues"]:
                print(f"    - {issue}")
        print("\nSummary: " + ", ".join(f"{k}={v}" for k, v in sorted(counts.items())))
        publishable = [r["draft_id"] for r in report if r["status"] == APPROVED]
        print("Ready to publish: " + (", ".join(publishable) if publishable else "none"))
    return 0


if __name__ == "__main__":
    sys.exit(main())
