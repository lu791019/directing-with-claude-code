"""test-timing 的行為測試：tmp 目錄當 repo，透過 CLI 呼叫；判定規則另以純函式驗邊界。"""
import importlib.machinery
import importlib.util
import json
import os
import signal
import subprocess
import sys
import time
from pathlib import Path
from urllib.parse import quote

import pytest

TOOL = Path(os.environ.get("TEST_TIMING", str(Path(__file__).resolve().parents[1] / "test-timing")))
PY = sys.executable


@pytest.fixture(autouse=True)
def isolated_log_dir(tmp_path, monkeypatch):
    d = tmp_path / "_logs"
    monkeypatch.setenv("TEST_TIMING_LOG_DIR", str(d))
    return d


def load_module():
    loader = importlib.machinery.SourceFileLoader("test_timing_mod", str(TOOL))
    spec = importlib.util.spec_from_loader("test_timing_mod", loader)
    mod = importlib.util.module_from_spec(spec)
    loader.exec_module(mod)
    return mod


def tool(*args, cwd=None):
    return subprocess.run(
        [PY, str(TOOL), *args], capture_output=True, text=True, cwd=cwd, timeout=60
    )


def git(repo, *args):
    subprocess.run(["git", "-C", str(repo), *args], check=True, capture_output=True)


def make_git_repo(path):
    path.mkdir(parents=True, exist_ok=True)
    git(path, "init", "-q")
    git(path, "-c", "user.email=t@t", "-c", "user.name=t", "commit", "-q", "--allow-empty", "-m", "init")
    return path


def log_path(repo):
    """Non-git repo: log lives under TEST_TIMING_LOG_DIR, named after the absolute path."""
    name = quote(str(Path(repo).resolve()), safe="") + ".jsonl"
    return Path(os.environ["TEST_TIMING_LOG_DIR"]) / name


def records(repo, path=None):
    p = path or log_path(repo)
    return [json.loads(line) for line in p.read_text().splitlines() if line.strip()]


def inject(repo, *recs, raw_lines=()):
    p = log_path(repo)
    p.parent.mkdir(parents=True, exist_ok=True)
    with p.open("a") as f:
        for line in raw_lines:
            f.write(line + "\n")
        for r in recs:
            f.write(json.dumps(r) + "\n")


def rec(layer, seconds, exit_code=0, verdict="OK", suite="s", ts="2026-12-01T10:00:00+08:00"):
    return {"ts": ts, "layer": layer, "cmd": "x", "suite": suite,
            "seconds": seconds, "exit_code": exit_code, "verdict": verdict, "reason": ""}


def last_line(r):
    lines = r.stdout.strip().splitlines()
    return lines[-1] if lines else ""


def sleep_cmd(sec, code=0):
    return [PY, "-c", f"import time,sys;time.sleep({sec});sys.exit({code})"]


def l2(repo, *cmd, suite="s"):
    return tool("run", "--layer", "L2", "--suite", suite, "--repo", str(repo), "--", *cmd)


def test_tool_file_is_executable():
    assert os.access(TOOL, os.X_OK)


def test_run_appends_one_record(tmp_path):
    r = tool("run", "--layer", "L1", "--repo", str(tmp_path), "--", PY, "-c", "print(1)")
    assert log_path(tmp_path).exists(), f"not implemented: no log written; stderr={r.stderr}"
    recs = records(tmp_path)
    assert len(recs) == 1
    first = recs[0]
    assert first["layer"] == "L1"
    assert first["exit_code"] == 0
    assert first["ts"].endswith("+08:00")
    assert isinstance(first["seconds"], (int, float)) and first["seconds"] >= 0
    assert "print(1)" in first["cmd"]


def test_non_git_dir_gets_no_ai_folder(tmp_path):
    tool("run", "--layer", "L1", "--", PY, "-c", "print(1)", cwd=tmp_path)
    assert not (tmp_path / "ai").exists()
    assert log_path(tmp_path).exists(), "not implemented: non-git log not under TEST_TIMING_LOG_DIR"


def test_run_exits_with_the_test_command_exit_code(tmp_path):
    r = tool("run", "--layer", "L1", "--repo", str(tmp_path), "--", *sleep_cmd(0, code=3))
    assert r.returncode == 3
    assert records(tmp_path)[-1]["exit_code"] == 3
    assert "TEST-TIMING:" in last_line(r), "not implemented: no verdict line"


def test_killed_by_signal_maps_to_128_plus_signal(tmp_path):
    cmd = [PY, "-c", "import os,signal;os.kill(os.getpid(), signal.SIGTERM)"]
    r = tool("run", "--layer", "L1", "--repo", str(tmp_path), "--", *cmd)
    assert r.returncode == 143
    assert records(tmp_path)[-1]["exit_code"] == 143


def test_single_string_command_runs_through_shell(tmp_path):
    r = tool("run", "--layer", "L1", "--repo", str(tmp_path), "--", "exit 4")
    assert r.returncode == 4, r.stderr


def test_missing_command_exits_127_without_traceback(tmp_path):
    r = tool("run", "--layer", "L1", "--repo", str(tmp_path), "--", "no-such-cmd-xyz")
    assert r.returncode == 127
    assert "Traceback" not in r.stderr
    assert records(tmp_path)[-1]["exit_code"] == 127


def test_non_executable_command_exits_126_without_traceback(tmp_path):
    f = tmp_path / "script.sh"
    f.write_text("#!/bin/sh\nexit 0\n")
    f.chmod(0o644)
    r = tool("run", "--layer", "L1", "--repo", str(tmp_path), "--", str(f))
    assert r.returncode == 126, r.stderr
    assert "Traceback" not in r.stderr


def test_ctrl_c_logs_exit_130(tmp_path):
    p = subprocess.Popen([PY, str(TOOL), "run", "--layer", "L1", "--repo", str(tmp_path), "--",
                          *sleep_cmd(30)], stdout=subprocess.PIPE, stderr=subprocess.PIPE, text=True)
    time.sleep(1.0)
    p.send_signal(signal.SIGINT)
    _, err = p.communicate(timeout=20)
    assert p.returncode == 130, err
    assert "Traceback" not in err
    assert records(tmp_path)[-1]["exit_code"] == 130


def test_l1_over_threshold_is_slow(tmp_path):
    r = tool("run", "--layer", "L1", "--l1-max", "0.1", "--repo", str(tmp_path), "--", *sleep_cmd(0.3))
    assert r.returncode == 0
    assert last_line(r).startswith("TEST-TIMING: SLOW"), last_line(r)
    assert "test-runtime-review" in last_line(r)
    assert "TEST-TIMING: SLOW" in r.stderr
    assert records(tmp_path)[-1]["verdict"] == "SLOW"


def test_l1_under_threshold_is_ok(tmp_path):
    r = tool("run", "--layer", "L1", "--l1-max", "5", "--repo", str(tmp_path), "--", *sleep_cmd(0))
    assert last_line(r).startswith("TEST-TIMING: OK"), last_line(r)


def test_l2_slower_than_median_by_ratio_is_slow(tmp_path):
    inject(tmp_path, rec("L2", 0.05), rec("L2", 0.06), rec("L2", 0.04))
    r = l2(tmp_path, *sleep_cmd(0.4))
    assert last_line(r).startswith("TEST-TIMING: SLOW"), last_line(r)


def test_l2_within_ratio_is_ok(tmp_path):
    inject(tmp_path, rec("L2", 10), rec("L2", 11), rec("L2", 9))
    r = l2(tmp_path, *sleep_cmd(0))
    assert last_line(r).startswith("TEST-TIMING: OK"), last_line(r)
    assert "沒有基準" not in last_line(r)


def test_l2_exactly_ratio_boundary_is_slow():
    mod = load_module()
    history = [rec("L2", 1.0), rec("L2", 1.0), rec("L2", 1.0)]
    verdict, _ = mod.judge("L2", 1.5, history, 600, 0.5, "s")
    assert verdict == "SLOW"
    verdict, _ = mod.judge("L2", 1.49, history, 600, 0.5, "s")
    assert verdict == "OK"


def test_l2_without_history_is_ok_and_says_no_baseline(tmp_path):
    r = l2(tmp_path, *sleep_cmd(0))
    assert last_line(r).startswith("TEST-TIMING: OK"), last_line(r)
    assert "沒有基準" in last_line(r)


def test_failed_runs_are_logged_but_not_used_as_baseline(tmp_path):
    inject(tmp_path, rec("L2", 10), rec("L2", 0.01, exit_code=1),
           rec("L2", 0.01, exit_code=1), rec("L2", 0.01, exit_code=1))
    r = l2(tmp_path, *sleep_cmd(0.2, code=1))
    assert r.returncode == 1
    assert records(tmp_path)[-1]["exit_code"] == 1
    assert last_line(r).startswith("TEST-TIMING: OK"), last_line(r)
    after = l2(tmp_path, *sleep_cmd(0))
    assert "中位數 10" in last_line(after), last_line(after)


def test_slow_runs_are_not_used_as_baseline(tmp_path):
    inject(tmp_path, rec("L2", 10), rec("L2", 900, verdict="SLOW"),
           rec("L2", 900, verdict="SLOW"), rec("L2", 900, verdict="SLOW"))
    r = l2(tmp_path, *sleep_cmd(0))
    assert "中位數 10" in last_line(r), last_line(r)


def test_l2_baseline_is_median_of_last_three_successes(tmp_path):
    old = [rec("L2", 0.01) for _ in range(5)]
    inject(tmp_path, *old, rec("L2", 10), rec("L2", 10), rec("L1", 0.01), rec("L2", 0.05))
    r = l2(tmp_path, *sleep_cmd(0.2))
    assert last_line(r).startswith("TEST-TIMING: OK"), last_line(r)
    assert "中位數 10" in last_line(r)


def test_l2_baseline_is_grouped_by_suite(tmp_path):
    inject(tmp_path, rec("L2", 0.01, suite="fast"), rec("L2", 0.01, suite="fast"), rec("L2", 10, suite="big"))
    r = l2(tmp_path, *sleep_cmd(0.2), suite="big")
    assert "中位數 10" in last_line(r), last_line(r)
    assert records(tmp_path)[-1]["suite"] == "big"


def test_suite_defaults_to_the_command_string(tmp_path):
    cmd = sleep_cmd(0)
    tool("run", "--layer", "L2", "--repo", str(tmp_path), "--", *cmd)
    first = records(tmp_path)[-1]
    assert first["suite"] == first["cmd"]
    other = tool("run", "--layer", "L2", "--repo", str(tmp_path), "--", *sleep_cmd(0.01))
    assert "沒有基準" in last_line(other), last_line(other)


def test_bad_lines_are_skipped(tmp_path):
    inject(tmp_path, rec("L1", 2), raw_lines=["not json", "[1, 2]", json.dumps({"layer": "L1", "seconds": "x"}),
                                              json.dumps({**rec("L1", 1), "seconds": True})])
    r = tool("show", "--repo", str(tmp_path))
    assert r.returncode == 0, r.stderr
    assert "Traceback" not in r.stderr
    assert len(r.stdout.strip().splitlines()) == 2
    ok = tool("run", "--layer", "L1", "--repo", str(tmp_path), "--", *sleep_cmd(0))
    assert ok.returncode == 0 and "Traceback" not in ok.stderr


def test_git_repo_and_worktree_share_log_outside_status(tmp_path):
    main = make_git_repo(tmp_path / "main")
    wt = tmp_path / "wt"
    git(main, "worktree", "add", "-q", str(wt))
    tool("run", "--layer", "L2", "--suite", "s", "--", *sleep_cmd(0), cwd=main)
    r = tool("run", "--layer", "L2", "--suite", "s", "--", *sleep_cmd(0), cwd=wt)
    assert "沒有基準" not in last_line(r), last_line(r)
    common = main / ".git" / "test-timings.jsonl"
    assert len(records(None, common)) == 2
    for d in (main, wt):
        status = subprocess.run(["git", "-C", str(d), "status", "--short"], capture_output=True, text=True)
        assert status.stdout == "", status.stdout
    git(main, "worktree", "remove", str(wt))


def test_check_without_records_exits_2(tmp_path):
    r = tool("check", "--layer", "L1", "--repo", str(tmp_path))
    assert r.returncode == 2, f"not implemented: check returned {r.returncode}; {r.stderr}"


def test_check_reports_last_verdict_of_the_layer(tmp_path):
    inject(tmp_path, rec("L1", 900, verdict="SLOW"), rec("L2", 1, verdict="OK"))
    slow = tool("check", "--layer", "L1", "--repo", str(tmp_path))
    assert slow.returncode == 3, slow.stdout + slow.stderr
    assert "SLOW" in slow.stdout
    ok = tool("check", "--layer", "L2", "--repo", str(tmp_path))
    assert ok.returncode == 0, ok.stdout + ok.stderr
    inject(tmp_path, rec("L1", 2, verdict="OK"))
    assert tool("check", "--layer", "L1", "--repo", str(tmp_path)).returncode == 0


def test_show_lists_recent_records(tmp_path):
    inject(tmp_path, *[rec("L1", i) for i in range(12)], rec("L2", 77, exit_code=1, verdict="SLOW"))
    r = tool("show", "--repo", str(tmp_path), "-n", "3")
    assert r.returncode == 0, r.stderr
    rows = r.stdout.strip().splitlines()[1:]
    assert len(rows) == 3
    assert "L2" in rows[-1] and "77" in rows[-1] and "SLOW" in rows[-1] and " 1 " in rows[-1]


def test_check_any_suite_slow_wins_over_later_ok(tmp_path):
    inject(tmp_path, rec("L2", 900, suite="be", verdict="SLOW"), rec("L2", 1, suite="fe"))
    r = tool("check", "--layer", "L2", "--repo", str(tmp_path))
    assert r.returncode == 3, r.stdout + r.stderr
    summary = last_line(r)
    assert summary.startswith("TEST-TIMING: SLOW") and "be" in summary and "fe" not in summary, summary


def test_check_suite_filter(tmp_path):
    inject(tmp_path, rec("L2", 900, suite="be", verdict="SLOW"), rec("L2", 1, suite="fe"))
    r = tool("check", "--layer", "L2", "--suite", "fe", "--repo", str(tmp_path))
    assert r.returncode == 0, r.stdout + r.stderr


def test_check_since_filters_and_naive_time_is_taipei(tmp_path):
    inject(tmp_path, rec("L2", 900, suite="be", verdict="SLOW", ts="2026-12-01T10:00:00+08:00"),
           rec("L2", 1, suite="fe", ts="2026-12-01T12:00:00+08:00"))
    assert tool("check", "--layer", "L2", "--repo", str(tmp_path)).returncode == 3
    naive = tool("check", "--layer", "L2", "--since", "2026-12-01T11:00:00", "--repo", str(tmp_path))
    assert naive.returncode == 0, naive.stdout + naive.stderr
    utc = tool("check", "--layer", "L2", "--since", "2026-12-01T03:30:00+00:00", "--repo", str(tmp_path))
    assert utc.returncode == 0, utc.stdout + utc.stderr


def test_check_nothing_in_range_exits_2(tmp_path):
    inject(tmp_path, rec("L2", 1))
    r = tool("check", "--layer", "L2", "--since", "2099-01-01T00:00:00+08:00", "--repo", str(tmp_path))
    assert r.returncode == 2, r.stdout + r.stderr


def test_usage_error_exits_64(tmp_path):
    r = tool("check", "--bogus", "--repo", str(tmp_path))
    assert r.returncode == 64, r.stderr


def test_missing_repo_dir_exits_64_without_record(tmp_path):
    missing = tmp_path / "nope"
    r = tool("run", "--layer", "L1", "--repo", str(missing), "--", *sleep_cmd(0))
    assert r.returncode == 64, r.stderr
    assert not log_path(missing).exists()
    assert tool("check", "--layer", "L1", "--repo", str(missing)).returncode == 64


def test_repo_option_works_from_another_cwd(tmp_path):
    repo = make_git_repo(tmp_path / "repo")
    elsewhere = tmp_path / "elsewhere"
    elsewhere.mkdir()
    tool("run", "--layer", "L1", "--repo", str(repo), "--", *sleep_cmd(0), cwd=elsewhere)
    assert (repo / ".git" / "test-timings.jsonl").exists()
    assert not (elsewhere / ".git").exists()


def test_non_git_log_names_do_not_collide(tmp_path):
    a = tmp_path / "a_b"
    b = tmp_path / "a" / "b"
    a.mkdir()
    b.mkdir(parents=True)
    for d in (a, b):
        tool("run", "--layer", "L1", "--repo", str(d), "--", *sleep_cmd(0))
    assert len(records(a)) == 1 and len(records(b)) == 1


# ---- worktree 隔離 ----

def two_worktrees(tmp_path):
    main = make_git_repo(tmp_path / "main")
    wt = tmp_path / "wt"
    git(main, "worktree", "add", "-q", str(wt))
    return main, wt, main / ".git" / "test-timings.jsonl"


def run_in(cwd, layer="L1", suite="s", cmd=None):
    return tool("run", "--layer", layer, "--suite", suite, "--", *(cmd or sleep_cmd(0)), cwd=cwd)


def test_run_records_the_worktree_toplevel(tmp_path):
    main, wt, common = two_worktrees(tmp_path)
    run_in(main)
    run_in(wt)
    got = [r["worktree"] for r in records(None, common)]
    assert got == [str(main.resolve()), str(wt.resolve())]


def common_log(main):
    return main / ".git" / "test-timings.jsonl"


def inject_common(main, *recs):
    with common_log(main).open("a") as f:
        for r in recs:
            f.write(json.dumps(r) + "\n")


def wrec(main_or_wt, *args, **kw):
    return {**rec(*args, **kw), "worktree": str(Path(main_or_wt).resolve())}


def test_check_in_one_worktree_ignores_the_other_worktrees_records(tmp_path):
    main, wt, _ = two_worktrees(tmp_path)
    inject_common(main, wrec(main, "L1", 900, verdict="SLOW"))
    r = tool("check", "--layer", "L1", cwd=wt)
    assert r.returncode == 2, f"A 的 check 讀到了 B 的紀錄: {r.stdout}{r.stderr}"
    assert tool("check", "--layer", "L1", cwd=main).returncode == 3


def test_check_same_suite_in_two_worktrees_reads_only_its_own_last_record(tmp_path):
    main, wt, _ = two_worktrees(tmp_path)
    inject_common(main, wrec(wt, "L1", 1, verdict="OK", suite="same"),
                  wrec(main, "L1", 900, verdict="SLOW", suite="same"))
    assert tool("check", "--layer", "L1", cwd=wt).returncode == 0
    assert tool("check", "--layer", "L1", cwd=main).returncode == 3


def test_check_all_worktrees_sees_every_record(tmp_path):
    main, wt, _ = two_worktrees(tmp_path)
    inject_common(main, wrec(main, "L1", 900, verdict="SLOW"))
    r = tool("check", "--layer", "L1", "--all-worktrees", cwd=wt)
    assert r.returncode == 3, r.stdout + r.stderr


def test_check_legacy_records_without_worktree_count_in_every_worktree(tmp_path):
    main, wt, _ = two_worktrees(tmp_path)
    inject_common(main, rec("L1", 900, verdict="SLOW"))
    for d in (main, wt):
        assert tool("check", "--layer", "L1", cwd=d).returncode == 3


def test_show_lists_legacy_records_and_names_the_worktree_folder(tmp_path):
    main, wt, _ = two_worktrees(tmp_path)
    inject_common(main, rec("L1", 5, suite="old"), wrec(wt, "L1", 6, suite="new"))
    r = tool("show", cwd=main)
    rows = r.stdout.strip().splitlines()[1:]
    assert len(rows) == 2 and "old" in rows[0] and "new" in rows[1]
    assert "wt" in rows[1].split() and str(wt.resolve()) not in r.stdout


def test_l2_baseline_median_pools_every_worktree(tmp_path):
    main, wt, _ = two_worktrees(tmp_path)
    inject_common(main, wrec(main, "L2", 10), wrec(main, "L2", 10), wrec(wt, "L2", 10))
    r = run_in(wt, "L2", cmd=sleep_cmd(0))
    assert "中位數 10" in last_line(r) and "沒有基準" not in last_line(r), last_line(r)


def test_since_with_fractional_seconds_keeps_the_same_second(tmp_path):
    inject(tmp_path, rec("L2", 900, verdict="SLOW", ts="2026-12-02T10:00:00+08:00"))
    r = tool("check", "--layer", "L2", "--since", "2026-12-02T10:00:00.500+08:00", "--repo", str(tmp_path))
    assert r.returncode == 3, r.stdout + r.stderr


def test_non_git_records_have_null_worktree_and_check_is_unchanged(tmp_path):
    tool("run", "--layer", "L1", "--repo", str(tmp_path), "--", *sleep_cmd(0))
    assert records(tmp_path)[-1]["worktree"] is None
    inject(tmp_path, wrec(tmp_path / "other", "L1", 900, verdict="SLOW", suite="o"))
    assert tool("check", "--layer", "L1", "--repo", str(tmp_path)).returncode == 3
