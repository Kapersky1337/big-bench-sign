"""Behavior checks for a corrected scorer. Zeel Patel, a researcher.

Standalone check: python3 -B -m unittest test_sign
In a BIG-bench environment: set BIGBENCH_INSTALLED=1 to test that library.
"""
import os
import unittest

if os.getenv("BIGBENCH_INSTALLED") == "1":
    from bigbench.api.task_metrics import check_if_numeric_value_is_within_relative_error as match
else:
    from audit import corrected as match


class SignedTolerance(unittest.TestCase):
    def test_mirrored_answers(self):
        for sign in (1, -1):
            for response, expected in ((90, True), (100, True), (110, True),
                                       (89, False), (111, False), (0, False),
                                       (-100, False), (10**100, False)):
                with self.subTest(sign=sign, response=response):
                    self.assertEqual(match(str(sign * response), [str(sign * 100)], 0.1), expected)

    def test_zero_absolute_fallback(self):
        for value, expected in (("0", True), ("-0.1", True), ("0.1", True),
                                ("0.10001", False), ("-0.10001", False),
                                ("-10", False), ("10", False)):
            with self.subTest(value=value):
                self.assertEqual(match(value, ["0"], 0.1), expected)

    def test_invalid(self):
        for value in ("", "no numeric answer", "nan", "inf", "-inf"):
            for goal in ("-100", "100", "0"):
                with self.subTest(value=value, goal=goal):
                    self.assertFalse(match(value, [goal], 0.1))


if __name__ == "__main__":
    unittest.main()
