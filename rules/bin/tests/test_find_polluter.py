from __future__ import annotations

import os
import subprocess
import time
from pathlib import Path

import pytest

TOOL = Path(__file__).resolve().parent.parent / "find-polluter"
RUN = "sh {}"
RUN_MULTI = 'for f in {}; do sh "$f"; done'
CHECK = "test ! -e leak"


def fp(cwd, *args, timeout=30):
    return subprocess.run(
        ["/usr/bin/python3", str(TOOL), *args],
        cwd=str(cwd), capture_output=True, text=True, timeout=timeout,
    )


def script(cwd, name, body="true"):
    p = Path(cwd) / name
    p.write_text(body + "\n")
    return name


@pytest.fixture
def d(tmp_path):
    return tmp_path


# ---- 環境自證：檔案被收集、工具檔存在且可執行 ----
def test_tool_is_executable():
    assert TOOL.exists() and os.access(TOOL, os.X_OK)


# ---- 用法 ----
def test_missing_check_is_usage_error(d):
    script(d, "a.sh")
    r = fp(d, "--run", RUN, "--", "a.sh")
    assert r.returncode == 64, r.stdout + r.stderr


def test_run_template_without_placeholder_is_usage_error(d):
    script(d, "a.sh")
    r = fp(d, "--check", CHECK, "--run", "sh", "--", "a.sh")
    assert r.returncode == 64, r.stdout + r.stderr


def test_unknown_mode_is_usage_error(d):
    script(d, "a.sh")
    r = fp(d, "--check", CHECK, "--run", RUN, "--mode", "zigzag", "--", "a.sh")
    assert r.returncode == 64, r.stdout + r.stderr


# ---- 開跑前檢查 ----
def test_dirty_before_start_exits_2_and_runs_nothing(d):
    (d / "leak").write_text("x")
    script(d, "a.sh", "touch ran")
    r = fp(d, "--check", CHECK, "--run", RUN, "--", "a.sh")
    assert r.returncode == 2, r.stdout + r.stderr
    assert "FIND-POLLUTER: DIRTY 開跑前就已經汙染，先清乾淨" in r.stdout
    assert not (d / "ran").exists()


# ---- each 模式 ----
def test_each_stops_at_first_polluter(d):
    script(d, "a.sh")
    script(d, "b.sh", "touch leak")
    script(d, "c.sh", "touch c_ran")
    r = fp(d, "--check", CHECK, "--run", RUN, "--", "a.sh", "b.sh", "c.sh")
    assert r.returncode == 3, r.stdout + r.stderr
    assert "FIND-POLLUTER: POLLUTER b.sh" in r.stdout
    assert "a.sh" not in r.stdout
    assert not (d / "c_ran").exists()


def test_each_all_clean(d):
    for n in ("a.sh", "b.sh", "c.sh"):
        script(d, n)
    r = fp(d, "--check", CHECK, "--run", RUN, "--", "a.sh", "b.sh", "c.sh")
    assert r.returncode == 0, r.stdout + r.stderr
    assert "FIND-POLLUTER: CLEAN 跑了 3 個檔" in r.stdout


def test_failing_test_alone_is_not_pollution(d):
    script(d, "a.sh", "exit 1")
    r = fp(d, "--check", CHECK, "--run", RUN, "--", "a.sh")
    assert r.returncode == 0, r.stdout + r.stderr
    assert "FIND-POLLUTER: POLLUTER" not in r.stdout


def test_polluter_whose_own_test_failed_is_annotated(d):
    script(d, "a.sh", "touch leak; exit 1")
    r = fp(d, "--check", CHECK, "--run", RUN, "--", "a.sh")
    assert r.returncode == 3, r.stdout + r.stderr
    assert "FIND-POLLUTER: POLLUTER a.sh（該檔測試本身 exit 1）" in r.stdout


# ---- 錯誤 ----
def test_missing_test_file_exits_2(d):
    script(d, "a.sh")
    r = fp(d, "--check", CHECK, "--run", RUN, "--", "a.sh", "nope.sh")
    assert r.returncode == 2, r.stdout + r.stderr
    assert "nope.sh" in r.stdout + r.stderr


def test_no_test_files_exits_2(d):
    r = fp(d, "--check", CHECK, "--run", RUN)
    assert r.returncode == 2, r.stdout + r.stderr


# ---- reset / bisect ----
def make5(d, polluter_idx=3):
    names = [f"t{i}.sh" for i in range(5)]
    for i, n in enumerate(names):
        script(d, n, "touch leak" if i == polluter_idx else "true")
    return names


RESET = "rm -f leak"


def test_bisect_without_reset_is_usage_error(d):
    names = make5(d)
    r = fp(d, "--check", CHECK, "--run", RUN_MULTI, "--mode", "bisect", "--", *names)
    assert r.returncode == 64, r.stdout + r.stderr


def test_bisect_clean_runs_whole_batch_once(d):
    names = make5(d, polluter_idx=-1)
    r = fp(d, "--check", CHECK, "--run", RUN_MULTI, "--mode", "bisect", "--reset", RESET, "--", *names)
    assert r.returncode == 0, r.stdout + r.stderr
    assert "FIND-POLLUTER: CLEAN" in r.stdout
    assert r.stderr.count("RUN ") == 1


def test_bisect_finds_single_polluter(d):
    names = make5(d, polluter_idx=3)
    r = fp(d, "--check", CHECK, "--run", RUN_MULTI, "--mode", "bisect", "--reset", RESET, "--", *names)
    assert r.returncode == 3, r.stdout + r.stderr
    assert "RUN 5/5 t0.sh t1.sh t2.sh t3.sh t4.sh" in r.stderr  # 先整批跑
    assert "FIND-POLLUTER: POLLUTER t3.sh" in r.stdout
    assert r.stdout.count("POLLUTER t") == 1


def test_bisect_reset_that_does_not_clean_exits_2(d):
    names = make5(d)
    r = fp(d, "--check", CHECK, "--run", RUN_MULTI, "--mode", "bisect", "--reset", "true", "--", *names)
    assert r.returncode == 2, r.stdout + r.stderr
    assert "POLLUTER t" not in r.stdout


def test_bisect_without_single_polluter_exits_2(d):
    script(d, "a.sh", "touch x")
    script(d, "b.sh", "touch y")
    script(d, "c.sh")
    check = "test ! \\( -e x -a -e y \\)"
    r = fp(d, "--check", check, "--run", RUN_MULTI, "--mode", "bisect",
           "--reset", "rm -f x y", "--", "a.sh", "b.sh", "c.sh")
    assert r.returncode == 2, r.stdout + r.stderr
    assert "POLLUTER t" not in r.stdout


def test_each_with_reset_lists_all_polluters_and_resets_before_each(d):
    script(d, "a.sh", "touch leak")
    script(d, "b.sh")
    script(d, "c.sh", "touch leak")
    r = fp(d, "--check", CHECK, "--run", RUN, "--reset", "echo r >> resets; rm -f leak",
           "--", "a.sh", "b.sh", "c.sh")
    assert r.returncode == 3, r.stdout + r.stderr
    assert "POLLUTER a.sh" in r.stdout and "POLLUTER c.sh" in r.stdout
    assert "POLLUTER b.sh" not in r.stdout
    assert (d / "resets").read_text().count("r") == 3


def test_each_with_ineffective_reset_exits_2(d):
    script(d, "a.sh", "touch leak")
    script(d, "b.sh")
    r = fp(d, "--check", CHECK, "--run", RUN, "--reset", "true", "--", "a.sh", "b.sh")
    assert r.returncode == 2, r.stdout + r.stderr


# ---- timeout / 檔名 / 清單 / 進度 ----
def test_timeout_kills_process_group_and_exits_2(d):
    script(d, "slow.sh", "sleep 30 & echo $! > pid; wait")
    t0 = time.time()
    r = fp(d, "--check", CHECK, "--run", RUN, "--timeout", "1", "--", "slow.sh")
    assert time.time() - t0 < 10
    assert r.returncode == 2, r.stdout + r.stderr
    assert "FIND-POLLUTER: TIMEOUT slow.sh" in r.stdout
    pid = int((d / "pid").read_text())
    time.sleep(0.3)
    with pytest.raises(ProcessLookupError):
        os.kill(pid, 0)


def test_filenames_with_spaces(d):
    script(d, "a b.sh")
    script(d, "c d.sh", "touch leak")
    r = fp(d, "--check", CHECK, "--run", RUN, "--", "a b.sh", "c d.sh")
    assert r.returncode == 3, r.stdout + r.stderr
    assert "POLLUTER c d.sh" in r.stdout


def test_files_from(d):
    script(d, "a.sh")
    script(d, "b.sh", "touch leak")
    (d / "list.txt").write_text("a.sh\n\nb.sh\n")
    r = fp(d, "--check", CHECK, "--run", RUN, "--files-from", "list.txt")
    assert r.returncode == 3, r.stdout + r.stderr
    assert "POLLUTER b.sh" in r.stdout


def test_progress_on_stderr_conclusion_on_stdout(d):
    for n in ("a.sh", "b.sh", "c.sh"):
        script(d, n)
    r = fp(d, "--check", CHECK, "--run", RUN, "--", "a.sh", "b.sh", "c.sh")
    assert "FIND-POLLUTER: RUN 2/3 b.sh" in r.stderr
    assert "RUN" not in r.stdout
    assert "CLEAN" in r.stdout and "CLEAN" not in r.stderr


# ---- 修正輪：指令跑不起來、-開頭檔名 ----
@pytest.mark.parametrize("code", [126, 127])
def test_run_command_cannot_start_is_run_error(d, code):
    script(d, "a.sh", f"exit {code}")
    script(d, "b.sh")
    r = fp(d, "--check", CHECK, "--run", RUN, "--", "a.sh", "b.sh")
    assert r.returncode == 2, r.stdout + r.stderr
    assert f"FIND-POLLUTER: RUN-ERROR a.sh 測試指令跑不起來（exit {code}）" in r.stdout
    assert "RUN 2/2" not in r.stderr


def test_run_command_not_found_real_case(d):
    script(d, "ok.sh")
    r = fp(d, "--check", "true", "--run", "nonexistent-cmd-xyz {}", "--", "ok.sh")
    assert r.returncode == 2, r.stdout + r.stderr
    assert "RUN-ERROR ok.sh" in r.stdout


def test_run_error_in_bisect_exits_2(d):
    names = make5(d)
    r = fp(d, "--check", CHECK, "--run", "nonexistent-cmd-xyz {}", "--mode", "bisect",
           "--reset", RESET, "--", *names)
    assert r.returncode == 2, r.stdout + r.stderr
    assert "RUN-ERROR" in r.stdout


def test_ordinary_test_failure_is_still_not_an_error(d):
    script(d, "a.sh", "exit 2")
    r = fp(d, "--check", CHECK, "--run", RUN, "--", "a.sh")
    assert r.returncode == 0, r.stdout + r.stderr


def test_check_command_not_found_is_error_not_dirty(d):
    script(d, "a.sh")
    r = fp(d, "--check", "nonexistent-check-xyz", "--run", RUN, "--", "a.sh")
    assert r.returncode == 2, r.stdout + r.stderr
    assert "CHECK-ERROR" in r.stdout
    assert "DIRTY" not in r.stdout


def test_check_command_not_found_after_run_is_error(d):
    script(d, "a.sh", "touch armed")
    check = "if [ -e armed ]; then nonexistent-check-xyz; fi"
    r = fp(d, "--check", check, "--run", RUN, "--", "a.sh")
    assert r.returncode == 2, r.stdout + r.stderr
    assert "CHECK-ERROR" in r.stdout
    assert "POLLUTER" not in r.stdout.replace("FIND-POLLUTER", "")


def test_reset_command_not_found_is_error(d):
    script(d, "a.sh")
    r = fp(d, "--check", CHECK, "--run", RUN, "--reset", "nonexistent-reset-xyz", "--", "a.sh")
    assert r.returncode == 2, r.stdout + r.stderr
    assert "RESET-ERROR" in r.stdout


def test_dash_prefixed_file_is_actually_run(d):
    script(d, "-x.sh", "touch leak")
    r = fp(d, "--check", CHECK, "--run", RUN, "--", "-x.sh")
    assert r.returncode == 3, r.stdout + r.stderr
    assert "POLLUTER -x.sh" in r.stdout


def test_dash_prefixed_file_in_bisect_group(d):
    script(d, "-a.sh")
    script(d, "-b.sh", "touch leak")
    r = fp(d, "--check", CHECK, "--run", RUN_MULTI, "--mode", "bisect", "--reset", RESET,
           "--", "-a.sh", "-b.sh")
    assert r.returncode == 3, r.stdout + r.stderr
    assert "POLLUTER -b.sh" in r.stdout


@pytest.mark.parametrize("name", ["-nope.sh", "no pe.sh"])
def test_missing_special_name_exits_2(d, name):
    script(d, "a.sh")
    r = fp(d, "--check", CHECK, "--run", RUN, "--", "a.sh", name)
    assert r.returncode == 2, r.stdout + r.stderr
    assert name in r.stdout


@pytest.mark.parametrize("name", ["-nope.sh", "no pe.sh"])
def test_missing_special_name_via_files_from_exits_2(d, name):
    script(d, "a.sh")
    (d / "list.txt").write_text(f"a.sh\n{name}\n")
    r = fp(d, "--check", CHECK, "--run", RUN, "--files-from", "list.txt")
    assert r.returncode == 2, r.stdout + r.stderr
    assert name in r.stdout


def test_files_from_crlf(d):
    script(d, "a.sh")
    script(d, "b.sh", "touch leak")
    (d / "list.txt").write_bytes(b"a.sh\r\nb.sh\r\n")
    r = fp(d, "--check", CHECK, "--run", RUN, "--files-from", "list.txt")
    assert r.returncode == 3, r.stdout + r.stderr
    assert "POLLUTER b.sh" in r.stdout


# ---- 第二輪：--error-exit 與非 0 統計 ----
def test_error_exit_listed_code_is_run_error(d):
    script(d, "a.sh", "exit 4")
    script(d, "b.sh")
    r = fp(d, "--check", CHECK, "--run", RUN, "--error-exit", "3,4", "--", "a.sh", "b.sh")
    assert r.returncode == 2, r.stdout + r.stderr
    assert "FIND-POLLUTER: RUN-ERROR a.sh 測試指令跑不起來（exit 4）" in r.stdout
    assert "RUN 2/2" not in r.stderr


def test_error_exit_unlisted_code_is_still_ordinary(d):
    script(d, "a.sh", "exit 5")
    r = fp(d, "--check", CHECK, "--run", RUN, "--error-exit", "4", "--", "a.sh")
    assert r.returncode == 0, r.stdout + r.stderr


def test_error_exit_applies_in_bisect(d):
    names = make5(d)
    r = fp(d, "--check", CHECK, "--run", 'for f in {}; do exit 4; done', "--mode", "bisect",
           "--reset", RESET, "--error-exit", "4", "--", *names)
    assert r.returncode == 2, r.stdout + r.stderr
    assert "RUN-ERROR" in r.stdout


def test_error_exit_invalid_value_is_usage_error(d):
    script(d, "a.sh")
    r = fp(d, "--check", CHECK, "--run", RUN, "--error-exit", "4,x", "--", "a.sh")
    assert r.returncode == 64, r.stdout + r.stderr


def test_clean_line_reports_nonzero_run_stats(d):
    script(d, "a.sh")
    script(d, "b.sh", "exit 1")
    script(d, "c.sh", "exit 1")
    r = fp(d, "--check", CHECK, "--run", RUN, "--", "a.sh", "b.sh", "c.sh")
    assert r.returncode == 0, r.stdout + r.stderr
    assert "FIND-POLLUTER: CLEAN 跑了 3 個檔（其中 2 個檔的測試指令結束碼非 0：1×2）" in r.stdout
    assert "WARN" not in r.stderr


def test_clean_line_without_nonzero_has_no_stats(d):
    script(d, "a.sh")
    r = fp(d, "--check", CHECK, "--run", RUN, "--", "a.sh")
    assert r.stdout.strip() == "FIND-POLLUTER: CLEAN 跑了 1 個檔"
    assert "WARN" not in r.stderr


def test_all_runs_same_nonzero_warns_on_stderr(d):
    for n in ("a.sh", "b.sh", "c.sh"):
        script(d, n, "exit 5")
    r = fp(d, "--check", CHECK, "--run", RUN, "--", "a.sh", "b.sh", "c.sh")
    assert r.returncode == 0, r.stdout + r.stderr
    assert "（其中 3 個檔的測試指令結束碼非 0：5×3）" in r.stdout
    assert ("FIND-POLLUTER: WARN 每個檔的測試指令都以 exit 5 結束，可能根本沒跑到測試；"
            "確認指令，或用 --error-exit 5 把它當錯誤") in r.stderr
    assert "WARN" not in r.stdout


def test_all_nonzero_but_different_codes_no_warn(d):
    script(d, "a.sh", "exit 1")
    script(d, "b.sh", "exit 5")
    r = fp(d, "--check", CHECK, "--run", RUN, "--", "a.sh", "b.sh")
    assert r.returncode == 0, r.stdout + r.stderr
    assert "1×1" in r.stdout and "5×1" in r.stdout
    assert "WARN" not in r.stderr


def test_warn_suppressed_when_error_exit_given(d):
    script(d, "a.sh", "exit 5")
    r = fp(d, "--check", CHECK, "--run", RUN, "--error-exit", "9", "--", "a.sh")
    assert r.returncode == 0, r.stdout + r.stderr
    assert "WARN" not in r.stderr


def test_bisect_clean_with_all_nonzero_warns(d):
    names = make5(d, polluter_idx=-1)
    r = fp(d, "--check", CHECK, "--run", 'for f in {}; do sh "$f"; done; exit 5',
           "--mode", "bisect", "--reset", RESET, "--", *names)
    assert r.returncode == 0, r.stdout + r.stderr
    assert "（其中 5 個檔的測試指令結束碼非 0：5×5）" in r.stdout
    assert "WARN 每個檔的測試指令都以 exit 5 結束" in r.stderr


def test_usage_header_documents_error_exit():
    head = TOOL.read_text(encoding="utf-8").split('"""')[1]
    assert "--error-exit" in head and "--error-exit 4,5" in head
