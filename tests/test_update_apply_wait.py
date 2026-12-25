"""Regression: update helper waits out the parent's graceful shutdown (ISSUE-008)."""

import unittest
from types import SimpleNamespace
from unittest import mock


def _args(**overrides):
    base = dict(
        update_target="t.exe",
        update_staged="s.exe",
        update_backup="b.bak",
        update_parent_pid=1234,
        update_expected_sha256=None,
        update_expected_size=None,
        update_result_file=None,
    )
    base.update(overrides)
    return SimpleNamespace(**base)


class UpdateApplyWaitTest(unittest.TestCase):
    def test_helper_outlives_slow_parent_shutdown(self):
        from updater import apply as apply_mod

        polls = {"n": 0}

        def fake_running(pid):
            polls["n"] += 1
            return polls["n"] <= 300  # parent exits after ~30s

        with (
            mock.patch.object(
                apply_mod, "is_process_running", side_effect=fake_running
            ),
            mock.patch.object(apply_mod, "apply_staged_update") as apply_fn,
            mock.patch.object(apply_mod.subprocess, "Popen") as popen,
            mock.patch("os.path.exists", return_value=False),
            mock.patch("time.sleep"),
        ):
            rc = apply_mod.handle_apply_update(_args())
        self.assertEqual(rc, 0)
        apply_fn.assert_called_once()
        popen.assert_not_called()

    def test_helper_gives_up_on_hung_parent(self):
        from updater import apply as apply_mod

        with (
            mock.patch.object(apply_mod, "is_process_running", return_value=True),
            mock.patch.object(apply_mod, "apply_staged_update") as apply_fn,
            mock.patch("time.sleep"),
        ):
            rc = apply_mod.handle_apply_update(_args())
        self.assertEqual(rc, 1)
        apply_fn.assert_not_called()


if __name__ == "__main__":
    unittest.main()
