"""Provider response-parsing tests — especially the thinking-block case."""
import unittest

from quranos.orbiter.providers import first_text_block


class FirstTextBlockTest(unittest.TestCase):
    def test_first_text_skips_thinking(self):
        content = [
            {"type": "thinking", "thinking": "let me think..."},
            {"type": "text", "text": "Salam"},
        ]
        self.assertEqual(first_text_block(content), "Salam")

    def test_plain_string(self):
        self.assertEqual(first_text_block("hello"), "hello")

    def test_empty_list(self):
        self.assertIsNone(first_text_block([]))

    def test_no_text_block(self):
        self.assertIsNone(first_text_block([{"type": "thinking", "thinking": "..."}]))


if __name__ == "__main__":
    unittest.main()
