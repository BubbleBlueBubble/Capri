import io
import unittest
from contextlib import redirect_stdout
from unittest.mock import patch

import main


class MemoryFailureTests(unittest.TestCase):
    def test_extractor_error_does_not_block_chat_reply(self):
        output = io.StringIO()

        with (
            patch("main.get_last_messages", return_value=[]),
            patch("main.get_all_facts", return_value=[]),
            patch(
                "main.extract_facts",
                side_effect=RuntimeError("тестовая ошибка extractor"),
            ),
            patch("main.ask_capricorn", return_value="Тестовый ответ") as ask,
            patch("main.save_message"),
            patch("builtins.input", side_effect=["тестовое сообщение", "/e"]),
            redirect_stdout(output),
        ):
            main.run_chat(None)

        ask.assert_called_once()
        self.assertIn("Тестовый ответ", output.getvalue())
        self.assertIn("тестовая ошибка extractor", output.getvalue())


if __name__ == "__main__":
    unittest.main()
