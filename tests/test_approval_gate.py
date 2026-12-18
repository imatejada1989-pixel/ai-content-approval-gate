"""Tests for the approval gate. Run: python3 -m unittest discover -s tests -v"""
import sys
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))

import approval_gate as gate  # noqa: E402

RULES = gate.load_json(ROOT / "rules.json")


def draft(**overrides):
    base = {
        "draft_id": "T-1",
        "brand_id": "sample-restaurant",
        "platform": "instagram",
        "caption": "Fresh plates made daily. Reserve your table tonight.",
        "hashtags": ["#dinner"],
    }
    base.update(overrides)
    return base


class ApprovalGateTests(unittest.TestCase):
    def test_clean_draft_without_decision_waits_for_human(self):
        self.assertEqual(gate.apply_gate(draft(), RULES, {})["status"], gate.PENDING)

    def test_clean_draft_with_approval_is_publishable(self):
        decisions = {"T-1": {"draft_id": "T-1", "decision": "approve", "reviewer": "QA"}}
        self.assertEqual(gate.apply_gate(draft(), RULES, decisions)["status"], gate.APPROVED)

    def test_failed_qa_cannot_be_approved_by_reviewer(self):
        decisions = {"T-1": {"draft_id": "T-1", "decision": "approve", "reviewer": "QA"}}
        bad = draft(caption="Guaranteed results. Order now.")
        self.assertEqual(gate.apply_gate(bad, RULES, decisions)["status"], gate.BLOCKED)

    def test_placeholder_is_caught(self):
        self.assertFalse(gate.run_qa(draft(caption="Try {{dish_name}} today. Order now."), RULES)["passed"])

    def test_ai_leftover_phrase_is_caught(self):
        self.assertFalse(gate.run_qa(draft(caption="As an AI language model, here is a caption. Order now."), RULES)["passed"])

    def test_unapproved_link_is_caught(self):
        self.assertFalse(gate.run_qa(draft(caption="See https://not-approved.test now. Visit us."), RULES)["passed"])

    def test_missing_required_field(self):
        self.assertFalse(gate.run_qa(draft(caption=""), RULES)["passed"])

    def test_too_many_hashtags(self):
        self.assertFalse(gate.run_qa(draft(hashtags=[f"#t{i}" for i in range(9)]), RULES)["passed"])

    def test_unknown_platform(self):
        self.assertFalse(gate.run_qa(draft(platform="myspace"), RULES)["passed"])


if __name__ == "__main__":
    unittest.main()
