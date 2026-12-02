import unittest
from unittest.mock import patch

from memory.extractor import extract_facts


class FakeResponse:
    def __init__(self, content):
        self.content = content

    def raise_for_status(self):
        pass

    def json(self):
        return {"message": {"content": self.content}}


class ExtractFactsTests(unittest.TestCase):
    @patch("memory.extractor.requests.post")
    def test_malformed_json_returns_empty_list(self, mock_post):
        mock_post.return_value = FakeResponse("это не JSON")

        self.assertEqual(extract_facts("тест"), [])

    @patch("memory.extractor.requests.post")
    def test_wrong_facts_shape_returns_empty_list(self, mock_post):
        mock_post.return_value = FakeResponse('{"facts": "не список"}')

        self.assertEqual(extract_facts("тест"), [])

    @patch("memory.extractor.requests.post")
    def test_invalid_items_are_filtered(self, mock_post):
        content = (
            '{"facts": [null, '
            '{"category": "unknown", "key": "x", "value": "y"}, '
            '{"category": "PROFILE", "key": " name ", "value": " Alice "}, '
            '{"category": "tech", "key": 42, "value": "x"}]}'
        )
        mock_post.return_value = FakeResponse(content)

        self.assertEqual(
            extract_facts("тест"),
            [{"category": "profile", "key": "name", "value": "Alice"}],
        )


if __name__ == "__main__":
    unittest.main()
