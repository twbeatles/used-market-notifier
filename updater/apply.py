"""업데이터 헬퍼 프로세스: 부모 종료를 기다린 뒤 스테이징된 exe로 교체합니다."""

from __future__ import annotations

import os
import subprocess
import time

from updater.installer import apply_staged_update, write_update_result
from updater.process import is_process_running

# 부모 프로세스는 정상 종료에 최대 60초를 쓸 수 있다
# (gui/main/window_mixins/updater.py: stop_monitoring(wait=True, timeout_ms=60000)).
# 헬퍼가 먼저 포기하면 업데이트가 실패하므로 여유 있게 기다린다.
_PARENT_EXIT_WAIT_SECONDS = 70.0
_PARENT_EXIT_POLL_INTERVAL_SECONDS = 0.1
_PARENT_EXIT_POLLS = int(_PARENT_EXIT_WAIT_SECONDS / _PARENT_EXIT_POLL_INTERVAL_SECONDS)


def handle_apply_update(args) -> int:
    target = args.update_target
    staged = args.update_staged
    backup = args.update_backup
    parent_pid = args.update_parent_pid
    expected_sha256 = args.update_expected_sha256
    expected_size = args.update_expected_size
    result_file = args.update_result_file

    if parent_pid and parent_pid > 0:
        for _ in range(_PARENT_EXIT_POLLS):
            if not is_process_running(parent_pid):
                break
            time.sleep(_PARENT_EXIT_POLL_INTERVAL_SECONDS)
        if is_process_running(parent_pid):
            error_message = (
                f"부모 프로세스 종료 대기 시간을 초과했습니다: pid={parent_pid}"
            )
            if result_file:
                write_update_result(
                    result_file, {"status": "failed", "error": error_message}
                )
            return 1

    try:
        apply_staged_update(
            target=target,
            staged=staged,
            backup=backup,
            expected_sha256=expected_sha256,
            expected_size=expected_size,
        )
        if result_file:
            write_update_result(result_file, {"status": "applied", "target": target})
        if target and os.path.exists(target):
            subprocess.Popen([target], close_fds=True)
        return 0
    except Exception as exc:
        if result_file:
            write_update_result(result_file, {"status": "failed", "error": str(exc)})
        return 1
