"""Regression: CLI start/close share one event loop (ISSUE-007)."""

import asyncio
import unittest
from unittest import mock


class CliLifecycleTest(unittest.TestCase):
    def _run_cli_with_stub_engine(self, start_effect=None):
        from main import run_cli

        loops = {}

        async def _start():
            loops["start"] = asyncio.get_running_loop()
            if isinstance(start_effect, BaseException):
                raise start_effect

        async def _close():
            loops["close"] = asyncio.get_running_loop()

        engine = mock.MagicMock()
        engine.start = mock.AsyncMock(side_effect=_start)
        engine.close = mock.AsyncMock(side_effect=_close)
        with mock.patch("monitor_engine.MonitorEngine", return_value=engine):
            run_cli(settings_manager=mock.Mock())
        return engine, loops

    def test_start_and_close_share_one_event_loop(self):
        engine, loops = self._run_cli_with_stub_engine()
        engine.start.assert_awaited_once()
        engine.close.assert_awaited_once()
        self.assertIs(loops["start"], loops["close"])

    def test_keyboard_interrupt_still_closes_cleanly(self):
        engine, loops = self._run_cli_with_stub_engine(start_effect=KeyboardInterrupt())
        engine.close.assert_awaited_once()
        self.assertIn("close", loops)


if __name__ == "__main__":
    unittest.main()
