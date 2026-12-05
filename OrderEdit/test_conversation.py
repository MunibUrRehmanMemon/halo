"""Regression coverage for clarification scope and validated receipt changes."""

import unittest

from conversation import Session
from pilot import gold_decision, wrong_mutation


class ClarificationTests(unittest.TestCase):
    def setUp(self):
        catalog = {item: {"name": item.title(), "price_pkr": 100}
                   for item in ("masala", "butter", "pink", "ginger")}
        self.session = Session(catalog, {"masala": 2, "butter": 2, "pink": 1, "ginger": 1})
        self.original = "Remove a corn cup"
        self.submit("corn", self.original, "?masala,butter")

    def submit(self, identifier, message, label, **metadata):
        return self.session.submit(identifier, message, lambda *_: {**gold_decision(label), **metadata})

    def test_replacement_question_uses_latest_request(self):
        text = "Actually, add a lemonade instead"
        result = self.submit("swap", text, "?pink,ginger", question_scope="latest")
        self.assertEqual(result["pending"], {"request": text, "choices": ["pink", "ginger"]})
        self.assertEqual(result["before"], result["receipt"])
        self.session.submit("resolve", "Pink", lambda _catalog, _cart, _text, pending:
                            gold_decision("pink=2" if pending["request"] == text else "pink=0"))
        self.assertEqual(self.session.cart, {"masala": 2, "butter": 2, "pink": 2, "ginger": 1})
        self.assertIsNone(self.session.pending)

    def test_repeat_question_keeps_original_request(self):
        result = self.submit("options", "What were the options?", "?butter,masala", question_scope="pending")
        self.assertEqual(result["pending"]["request"], self.original)
        self.assertEqual(result["before"], result["receipt"])

    def test_cancellation_and_replay_preserve_receipt(self):
        cancel = self.submit("cancel", "Leave the order as is", "-", question_scope=None)
        repeat = self.submit("cancel", "Change something else", "pink=2", question_scope=None)
        self.assertEqual(cancel, repeat)
        self.assertEqual(cancel["before"], cancel["receipt"])
        self.assertIsNone(self.session.pending)

    def test_invalid_scope_leaves_receipt_and_pending_intact(self):
        result = self.submit("invalid", "Show the choices", "?masala,butter", question_scope=None)
        self.assertEqual(result["action"], "invalid")
        self.assertEqual(result["before"], result["receipt"])
        self.assertEqual(self.session.pending["request"], self.original)

    def test_scope_does_not_block_a_valid_edit(self):
        result = self.submit("answer", "Masala", "masala=1", question_scope="pending")
        self.assertEqual(result["action"], "edit")
        self.assertEqual(self.session.cart["masala"], 1)
        self.assertIsNone(self.session.pending)

    def test_wrong_mutation_counts_clear_requests(self):
        case = {"catalog": self.session.catalog, "cart": self.session.cart, "gold": gold_decision("pink=2")}
        self.assertTrue(wrong_mutation(case, gold_decision("ginger=2")))
        self.assertFalse(wrong_mutation(case, gold_decision("pink=2")))
        self.assertFalse(wrong_mutation(case, gold_decision("-")))


if __name__ == "__main__":
    unittest.main()
