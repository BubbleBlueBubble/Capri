import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch

from memory.database import (
    clear_messages,
    delete_fact,
    get_all_facts,
    get_last_messages,
    init_db,
    save_fact,
    save_message,
)


class DatabaseTests(unittest.TestCase):
    def setUp(self):
        self.temp_dir = tempfile.TemporaryDirectory()
        self.db_path_patch = patch(
            "memory.database.DB_PATH",
            Path(self.temp_dir.name) / "test.db",
        )
        self.db_path_patch.start()
        init_db()

    def tearDown(self):
        self.db_path_patch.stop()
        self.temp_dir.cleanup()

    def test_messages_order_limit_and_clear(self):
        save_message("user", "Первое сообщение")
        save_message("assistant", "Ответ")
        save_message("user", "Второе сообщение")

        self.assertEqual(
            get_last_messages(2),
            [
                {"role": "assistant", "content": "Ответ"},
                {"role": "user", "content": "Второе сообщение"},
            ],
        )

        clear_messages()
        self.assertEqual(get_last_messages(10), [])

    def test_fact_upsert_and_delete(self):
        save_fact(" PROFILE ", "Name", " Kiri ")
        save_fact("profile", "name", "Kiri обновлённое")

        self.assertEqual(
            get_all_facts(),
            [{
                "category": "profile",
                "key": "name",
                "value": "Kiri обновлённое",
            }],
        )

        self.assertTrue(delete_fact("NAME"))
        self.assertFalse(delete_fact("NAME"))
        self.assertEqual(get_all_facts(), [])


if __name__ == "__main__":
    unittest.main()
