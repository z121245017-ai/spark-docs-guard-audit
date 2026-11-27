#!/usr/bin/env python3
"""Deterministic unit tests for extract_json & verify_grounding without loading GGUF weights."""
import unittest
from run_benchmark import extract_json, verify_grounding


class TestDocsGuardVerifier(unittest.TestCase):
    def test_extract_json_ignores_source_braces_after_end_thinking(self):
        raw = (
            "[SOURCE `src/handler.js`]\n"
            "return res.status(400).json({ ok: false });\n"
            "[Start thinking] thinking { \"fake\": 1 } [End thinking]\n\n"
            '{"verdict": "CLEAN", "findings": []}\n[ Prompt: 903.6 t/s ]'
        )
        parsed = extract_json(raw)
        self.assertEqual(parsed, {"verdict": "CLEAN", "findings": []})

    def test_extract_json_pure_content_with_nested_braces(self):
        raw = (
            'Result:\n{"verdict": "DRIFT", "findings": [{"claim_in_doc": "`--defer-publish`", '
            '"reality_in_code": "\'manual-publish\'", "rule": "Rule 1"}]}'
        )
        parsed = extract_json(raw)
        self.assertEqual(parsed["verdict"], "DRIFT")
        self.assertEqual(len(parsed["findings"]), 1)

    def test_verify_grounding_detects_exact_and_hallucinated(self):
        doc = "Pass `--defer-publish` to release."
        code = "options: { 'manual-publish': { type: 'boolean' } }"
        ok_parsed = {
            "verdict": "DRIFT",
            "findings": [
                {
                    "claim_in_doc": "`--defer-publish`",
                    "reality_in_code": "'manual-publish'",
                    "rule": "Rule 1",
                }
            ],
        }
        valid, verified, exact_pairs, hall = verify_grounding(ok_parsed, doc, code)
        self.assertTrue(valid)
        self.assertEqual(len(verified), 1)
        self.assertEqual(exact_pairs, 1)
        self.assertEqual(hall, [])

        bad_parsed = {
            "verdict": "DRIFT",
            "findings": [
                {
                    "claim_in_doc": "--nonexistent-flag-xyz",
                    "reality_in_code": "imaginaryFunctionName()",
                    "rule": "Rule 1",
                }
            ],
        }
        valid2, verified2, exact2, hall2 = verify_grounding(bad_parsed, doc, code)
        self.assertTrue(valid2)
        self.assertEqual(len(verified2), 0)
        self.assertEqual(exact2, 0)
        self.assertEqual(len(hall2), 1)


if __name__ == "__main__":
    unittest.main()
