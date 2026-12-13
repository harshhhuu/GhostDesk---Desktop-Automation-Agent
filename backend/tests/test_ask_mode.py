import json
import sqlite3
import tempfile
import unittest
from pathlib import Path
from unittest.mock import AsyncMock, patch

from backend import main
from backend.db import database


class AskModeTests(unittest.IsolatedAsyncioTestCase):
    async def test_followup_uses_scoped_context_without_automation(self):
        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory)
            conn = sqlite3.connect(":memory:")
            conn.row_factory = sqlite3.Row
            self.addCleanup(conn.close)
            with (patch.object(database, "get_connection", return_value=conn),
                  patch("backend.config.APP_DATA_DIR", root),
                  patch.object(main.manager, "broadcast", new_callable=AsyncMock) as broadcast,
                  patch("backend.llm.provider.get_provider") as factory,
                  patch.object(main, "get_active_browser", side_effect=AssertionError("Browser opened"))):
                database.init_db()
                database.save_message("other", "user", "Private", conversation_id="elsewhere")
                database.save_message("prior", "user", "x" * 1000, conversation_id="here")
                database.save_message("current", "user", "Summarize", conversation_id="here")
                database.save_message("future", "user", "Later", conversation_id="here")
                database.create_conversation("here", "guest")
                self.assertEqual(len(database.get_messages_by_conversation("here")), 3)
                provider = factory.return_value
                provider.generate = AsyncMock(return_value="Example answer")
                await main.run_task("Summarize", None, "here", message_id="current", mode="ask")
                provider.generate.assert_awaited_once()
                request = json.loads(provider.generate.await_args.args[0])
                self.assertEqual(request["recent_messages"], [{"role": "user", "content": "x" * 301}])
                self.assertEqual(database.get_messages_by_conversation("here")[-1]["content"], "Example answer")
                self.assertEqual(broadcast.await_args.args[0]["payload"]["status"], "completed")
