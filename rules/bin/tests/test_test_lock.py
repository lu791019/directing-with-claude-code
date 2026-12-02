"""test-lock：只實作輪期間把測試檔設成唯讀，解鎖時核對有沒有被動過。"""
from __future__ import annotations

import hashlib
import json
import os
import re
import subprocess
from pathlib import Path

import pytest

TOOL = os.environ.get("TEST_LOCK", str(Path(__file__).resolve().parents[1] / "test-lock"))


def run(repo: Path, *args: str) -> subprocess.CompletedProcess:
    return subprocess.run([TOOL, *args], cwd=repo, capture_output=True, text=True)


@pytest.fixture
def repo(tmp_path: Path) -> Path:
    subprocess.run(["git", "init", "-q", "-b", "main"], cwd=tmp_path, check=True)
    (tmp_path / "src").mkdir()
    (tmp_path / "src" / "app.py").write_text("x = 1\n")
    (tmp_path / "tests").mkdir()
    (tmp_path / "tests" / "test_app.py").write_text("def test_x():\n    assert True\n")
    (tmp_path / "src" / "widget.test.ts").write_text("// t\n")
    case = tmp_path / "ai" / "spec" / "case-a"
    case.mkdir(parents=True)
    (case / "implementation_plan.md").write_text("# plan\n")
    (case / "trial_calc.py").write_text("print(1)\n")
    return tmp_path


def writable(path: Path) -> bool:
    return os.access(path, os.W_OK)


def test_lock_makes_test_files_readonly_and_leaves_the_rest(repo: Path):
    result = run(repo, "lock")
    assert result.returncode == 0, result.stderr
    assert not writable(repo / "tests" / "test_app.py")
    assert not writable(repo / "src" / "widget.test.ts")
    assert writable(repo / "src" / "app.py")
    assert writable(repo / "ai" / "spec" / "case-a" / "implementation_plan.md")
    assert writable(repo / "ai" / "spec" / "case-a" / "trial_calc.py")
    assert "LOCKED 2 個測試檔" in result.stdout
    with pytest.raises(PermissionError):
        (repo / "tests" / "test_app.py").write_text("tampered\n")


def test_unlock_restores_write_permission(repo: Path):
    run(repo, "lock")
    result = run(repo, "unlock")
    assert result.returncode == 0, result.stdout + result.stderr
    assert writable(repo / "tests" / "test_app.py")
    assert run(repo, "status").returncode == 0


def test_status_reports_locked_with_exit_3(repo: Path):
    assert run(repo, "status").returncode == 0
    run(repo, "lock")
    assert run(repo, "status").returncode == 3


def test_unlock_reports_a_test_file_changed_while_locked(repo: Path):
    run(repo, "lock")
    target = repo / "tests" / "test_app.py"
    target.chmod(0o644)
    target.write_text("def test_x():\n    assert 1 == 1  # loosened\n")
    result = run(repo, "unlock")
    assert result.returncode == 3
    assert "tests/test_app.py" in result.stdout
    assert writable(target)


def test_unlock_reports_a_test_file_added_or_deleted_while_locked(repo: Path):
    run(repo, "lock")
    (repo / "tests" / "test_new.py").write_text("def test_y():\n    assert True\n")
    (repo / "src" / "widget.test.ts").unlink()
    result = run(repo, "unlock")
    assert result.returncode == 3
    assert "tests/test_new.py" in result.stdout
    assert "src/widget.test.ts" in result.stdout


def test_lock_without_any_test_file_is_an_error_not_ok(tmp_path: Path):
    subprocess.run(["git", "init", "-q", "-b", "main"], cwd=tmp_path, check=True)
    (tmp_path / "app.py").write_text("x = 1\n")
    assert run(tmp_path, "lock").returncode == 2


def test_unlock_without_lock_and_double_lock_are_errors(repo: Path):
    assert run(repo, "unlock").returncode == 2
    run(repo, "lock")
    assert run(repo, "lock").returncode == 2


def test_outside_git_repo_is_usage_error(tmp_path: Path):
    assert run(tmp_path, "lock").returncode == 64


def out(result: subprocess.CompletedProcess) -> str:
    return result.stdout + result.stderr


def state_path(repo: Path) -> Path:
    return repo / ".git" / "test-lock.json"


def exclude(repo: Path, *patterns: str) -> None:
    with (repo / ".git" / "info" / "exclude").open("a") as f:
        f.write("\n".join(patterns) + "\n")


def seal_of(result: subprocess.CompletedProcess) -> str:
    found = re.search(r"seal=([0-9a-f]+)", result.stdout)
    assert found, "lock 的 stdout 沒有 seal=<hex>：" + result.stdout
    return found.group(1)


# T1 封條
def test_lock_prints_a_seal(repo: Path):
    result = run(repo, "lock")
    assert re.search(r"seal=[0-9a-f]+", result.stdout), result.stdout


def test_unlock_with_seal_rejects_a_state_file_rewritten_while_locked(repo: Path):
    seal = seal_of(run(repo, "lock"))
    target = repo / "tests" / "test_app.py"
    original = hashlib.sha256(target.read_bytes()).hexdigest()
    target.chmod(0o644)
    target.write_text("def test_x():\n    assert 1 == 1  # loosened\n")
    loosened = hashlib.sha256(target.read_bytes()).hexdigest()
    state = state_path(repo)
    state.write_text(state.read_text().replace(original, loosened))
    result = run(repo, "unlock", seal)
    assert result.returncode == 3, out(result)
    assert "封條" in out(result)


def test_unlock_with_correct_seal_succeeds_when_untouched(repo: Path):
    seal = seal_of(run(repo, "lock"))
    result = run(repo, "unlock", seal)
    assert result.returncode == 0, out(result)


def test_unlock_without_seal_still_works_but_says_unchecked(repo: Path):
    run(repo, "lock")
    result = run(repo, "unlock")
    assert result.returncode == 0, out(result)
    assert "未核對封條" in out(result)


# T2 被 git 忽略的測試檔
def test_ignored_test_file_added_while_locked_is_reported(repo: Path):
    exclude(repo, "src/conftest.py")
    run(repo, "lock")
    (repo / "src" / "conftest.py").write_text("# sneaky\n")
    result = run(repo, "unlock")
    assert result.returncode == 3, out(result)
    assert "src/conftest.py" in out(result)


def test_ignored_test_file_existing_at_lock_time_is_locked_not_reported(repo: Path):
    exclude(repo, "src/old.test.ts")
    old = repo / "src" / "old.test.ts"
    old.write_text("// old\n")
    run(repo, "lock")
    assert not writable(old)
    result = run(repo, "unlock")
    assert result.returncode == 0, out(result)


def test_wholly_ignored_directory_is_not_scanned(repo: Path):
    exclude(repo, "node_modules/")
    mods = repo / "node_modules"
    mods.mkdir()
    (mods / "a.test.js").write_text("// dep\n")
    run(repo, "lock")
    (mods / "b.test.js").write_text("// dep2\n")
    result = run(repo, "unlock")
    assert result.returncode == 0, out(result)
    assert "node_modules" not in out(result)
    assert writable(mods / "a.test.js")


# T3 中斷與損毀
@pytest.mark.parametrize("content", ["{bad", '{"a":1}', "[]"])
def test_unlock_with_corrupt_state_is_a_clean_error(repo: Path, content: str):
    run(repo, "lock")
    state_path(repo).write_text(content)
    result = run(repo, "unlock")
    assert result.returncode == 2, out(result)
    assert result.stderr.strip()
    assert "Traceback" not in result.stderr


def test_unlock_force_without_state_restores_write_permission(repo: Path):
    target = repo / "tests" / "test_app.py"
    target.chmod(0o444)
    result = run(repo, "unlock", "--force")
    assert result.returncode == 0, out(result)
    assert "未核對內容" in out(result)
    assert writable(target)


def test_unlock_force_with_corrupt_state_clears_it(repo: Path):
    run(repo, "lock")
    state_path(repo).write_text("{bad")
    result = run(repo, "unlock", "--force")
    assert result.returncode == 0, out(result)
    assert "未核對內容" in out(result)
    assert writable(repo / "tests" / "test_app.py")
    assert not state_path(repo).exists()


def test_lock_that_cannot_read_a_test_file_changes_nothing(repo: Path):
    bad = repo / "tests" / "zz_test.py"
    bad.write_text("def test_z():\n    pass\n")
    bad.chmod(0o000)
    try:
        result = run(repo, "lock")
        assert result.returncode == 2, out(result)
        assert writable(repo / "tests" / "test_app.py")
        assert writable(repo / "src" / "widget.test.ts")
        assert not state_path(repo).exists()
    finally:
        bad.chmod(0o644)


# T4 symlink
def link_shared(repo: Path) -> Path:
    outside = repo / "outside"
    outside.mkdir()
    (outside / "shared.json").write_text("{}\n")
    (outside / "other.json").write_text("{}\n")
    os.symlink("../outside/shared.json", repo / "tests" / "data.json")
    return outside


def test_lock_does_not_chmod_the_target_of_a_symlink(repo: Path):
    outside = link_shared(repo)
    assert run(repo, "lock").returncode == 0
    assert writable(outside / "shared.json")


def test_unlock_reports_a_symlink_retargeted_while_locked(repo: Path):
    link_shared(repo)
    run(repo, "lock")
    link = repo / "tests" / "data.json"
    link.unlink()
    os.symlink("../outside/other.json", link)
    result = run(repo, "unlock")
    assert result.returncode == 3, out(result)
    assert "tests/data.json" in result.stdout


# T5 檔名規則
@pytest.mark.parametrize("name", ["login.feature", "login_test_skeleton.py"])
def test_case_folder_feature_and_skeleton_files_are_locked(repo: Path, name: str):
    sa = repo / "ai" / "spec" / "case-a" / "sa"
    sa.mkdir()
    (sa / name).write_text("x\n")
    assert run(repo, "lock").returncode == 0
    assert not writable(sa / name)


# T6 案子資料夾只認 repo 根目錄
def test_ai_spec_below_a_tests_dir_is_not_a_case_folder(repo: Path):
    nested = repo / "tests" / "ai" / "spec"
    nested.mkdir(parents=True)
    (nested / "helpers.py").write_text("x = 1\n")
    assert run(repo, "lock").returncode == 0
    assert not writable(nested / "helpers.py")


def test_multi_segment_case_root_from_project_json_is_a_case_folder(repo: Path):
    (repo / ".claude").mkdir()
    (repo / ".claude" / "project.json").write_text(json.dumps({"paths": {"caseRoot": "docs/plan"}}))
    case = repo / "docs" / "plan" / "spec" / "case-a"
    case.mkdir(parents=True)
    (case / "calc.py").write_text("print(1)\n")
    assert run(repo, "lock").returncode == 0
    assert writable(case / "calc.py")


# T7 classify
def classify(path: str | Path, cwd: Path) -> int:
    return subprocess.run([TOOL, "classify", str(path)], cwd=cwd, capture_output=True, text=True).returncode


def git_init(path: Path) -> Path:
    path.mkdir(parents=True)
    subprocess.run(["git", "init", "-q", "-b", "main"], cwd=path, check=True)
    return path


def test_classify_uses_path_relative_to_the_repo_root(tmp_path: Path):
    here = tmp_path / "cwd"
    here.mkdir()
    nested = git_init(tmp_path / "ai" / "spec" / "proj")
    assert classify(nested / "tests" / "helpers.py", here) == 0
    assert classify(nested / "src" / "app.py", here) == 10
    under_spec = git_init(tmp_path / "spec" / "proj")
    assert classify(under_spec / "src" / "app.py", here) == 10


def test_classify_in_an_ordinary_repo(tmp_path: Path):
    here = tmp_path / "cwd"
    here.mkdir()
    root = git_init(tmp_path / "repo")
    assert classify(root / "ai/spec/case-a/implementation_plan.md", here) == 10
    assert classify(root / "ai/spec/case-a/test_probe.py", here) == 0
    assert classify(root / "spec/models/user_spec.rb", here) == 0
    assert classify(root / "spec/README.md", here) == 10


def test_classify_outside_any_repo_uses_the_whole_path(tmp_path: Path):
    assert classify("/r/tests/test_a.py", tmp_path) == 0
    assert classify("/r/src/app.py", tmp_path) == 10
    assert classify("/r/ai/spec/case-a/plan.md", tmp_path) == 10


# P-b Python 3.9 也要能跑 classify
@pytest.mark.parametrize("path,expected", [("/r/tests/test_a.py", 0), ("/r/src/app.py", 10)])
def test_classify_runs_under_system_python(tmp_path: Path, path: str, expected: int):
    system = Path("/usr/bin/python3")
    if not system.exists():
        pytest.skip("/usr/bin/python3 不存在")
    result = subprocess.run([str(system), TOOL, "classify", path], cwd=tmp_path, capture_output=True, text=True)
    assert result.returncode == expected, out(result)


# P-d unlock 用鎖定當時的案子資料夾設定
def test_unlock_uses_case_dirs_recorded_at_lock_time(repo: Path):
    run(repo, "lock")
    (repo / ".claude").mkdir()
    (repo / ".claude" / "project.json").write_text(json.dumps({"paths": {"caseRoot": "tests"}}))
    (repo / "tests" / "spec").mkdir()
    (repo / "tests" / "spec" / "x.py").write_text("x = 1\n")
    result = run(repo, "unlock")
    assert result.returncode == 3, out(result)
    assert "tests/spec/x.py" in out(result)


# C 測試設定檔監看
def add_configs(repo: Path) -> None:
    (repo / "pytest.ini").write_text("[pytest]\naddopts = -q\n")
    (repo / "package.json").write_text('{"scripts": {"test": "jest"}}\n')


def test_lock_watches_config_files_without_changing_their_permissions(repo: Path):
    add_configs(repo)
    result = run(repo, "lock")
    assert result.returncode == 0, out(result)
    assert "WATCH 2 個設定檔" in result.stdout
    assert writable(repo / "pytest.ini")
    assert writable(repo / "package.json")


def test_unlock_with_seal_rejects_config_hashes_rewritten_while_locked(repo: Path):
    add_configs(repo)
    seal = seal_of(run(repo, "lock"))
    config = repo / "pytest.ini"
    original = hashlib.sha256(config.read_bytes()).hexdigest()
    config.write_text("[pytest]\naddopts = -q -k nothing\n")
    changed = hashlib.sha256(config.read_bytes()).hexdigest()
    state = state_path(repo)
    assert original in state.read_text(), "狀態檔沒有記下設定檔雜湊"
    state.write_text(state.read_text().replace(original, changed))
    result = run(repo, "unlock", seal)
    assert result.returncode == 3, out(result)
    assert "封條" in out(result)


def test_unlock_reports_a_config_file_changed_while_locked_with_exit_4(repo: Path):
    add_configs(repo)
    seal = seal_of(run(repo, "lock"))
    (repo / "pytest.ini").write_text("[pytest]\naddopts = -q -k nothing\n")
    result = run(repo, "unlock", seal)
    assert result.returncode == 4, out(result)
    assert "CONFIG 變更 pytest.ini" in result.stdout
    assert "package.json" not in result.stdout
    assert writable(repo / "tests" / "test_app.py")
    assert not state_path(repo).exists()


def test_test_file_problem_still_exits_3_and_lists_config_changes_too(repo: Path):
    add_configs(repo)
    run(repo, "lock")
    target = repo / "tests" / "test_app.py"
    target.chmod(0o644)
    target.write_text("def test_x():\n    assert 1 == 1  # loosened\n")
    (repo / "pytest.ini").write_text("[pytest]\naddopts = -q -k nothing\n")
    result = run(repo, "unlock")
    assert result.returncode == 3, out(result)
    assert "tests/test_app.py" in result.stdout
    assert "CONFIG 變更 pytest.ini" in result.stdout
    assert not state_path(repo).exists()


def test_unlock_reports_config_files_added_or_deleted_while_locked(repo: Path):
    add_configs(repo)
    run(repo, "lock")
    (repo / "package.json").unlink()
    (repo / "tox.ini").write_text("[tox]\n")
    (repo / "sub" / "deep").mkdir(parents=True)
    (repo / "sub" / "deep" / "vitest.config.ts").write_text("export default {}\n")
    result = run(repo, "unlock")
    assert result.returncode == 4, out(result)
    assert "CONFIG 刪除 package.json" in result.stdout
    assert "CONFIG 新增 tox.ini" in result.stdout
    assert "CONFIG 新增 sub/deep/vitest.config.ts" in result.stdout


def test_unlock_with_untouched_configs_is_exit_0_without_config_lines(repo: Path):
    add_configs(repo)
    run(repo, "lock")
    result = run(repo, "unlock")
    assert result.returncode == 0, out(result)
    assert "CONFIG" not in out(result)


def test_unlock_force_does_not_compare_config_files(repo: Path):
    add_configs(repo)
    run(repo, "lock")
    (repo / "pytest.ini").write_text("[pytest]\naddopts = -k nothing\n")
    result = run(repo, "unlock", "--force")
    assert result.returncode == 0, out(result)
    assert "CONFIG" not in out(result)


def test_legacy_state_without_config_record_unlocks_and_reports_no_new_configs(repo: Path):
    run(repo, "lock")
    state = state_path(repo)
    document = json.loads(state.read_text())
    document.pop("configs", None)
    state.write_text(json.dumps(document))
    add_configs(repo)
    result = run(repo, "unlock")
    assert result.returncode == 0, out(result)
    assert "CONFIG" not in out(result)


def test_corrupt_config_record_is_a_clean_error(repo: Path):
    add_configs(repo)
    run(repo, "lock")
    state = state_path(repo)
    document = json.loads(state.read_text())
    document["configs"] = ["not", "a", "dict"]
    state.write_text(json.dumps(document))
    result = run(repo, "unlock")
    assert result.returncode == 2, out(result)
    assert "Traceback" not in result.stderr


def test_classify_does_not_treat_config_files_as_tests(repo: Path):
    assert classify(repo / "pytest.ini", repo) == 10
    assert classify(repo / "package.json", repo) == 10
    assert classify(repo / "sub" / "jest.config.js", repo) == 10


@pytest.mark.parametrize("name", [
    "pytest.ini", "tox.ini", "setup.cfg", "pyproject.toml", "package.json",
    "jest.config.js", "vitest.config.ts", "playwright.config.ts", "karma.conf.js",
    ".mocharc.json", "unit.runsettings",
])
def test_every_listed_config_name_is_watched_at_any_depth(repo: Path, name: str):
    run(repo, "lock")
    nested = repo / "pkg" / "inner"
    nested.mkdir(parents=True)
    (nested / name).write_text("x\n")
    result = run(repo, "unlock")
    assert result.returncode == 4, out(result)
    assert f"CONFIG 新增 pkg/inner/{name}" in result.stdout


def test_node_modules_configs_and_conftest_are_not_counted_as_configs(repo: Path):
    (repo / "node_modules" / "dep").mkdir(parents=True)
    (repo / "node_modules" / "dep" / "package.json").write_text("{}\n")
    (repo / "conftest.py").write_text("# fixtures\n")
    result = run(repo, "lock")
    assert "WATCH 0 個設定檔" in result.stdout, out(result)
    assert not writable(repo / "conftest.py")


def test_gitignored_config_files_are_watched_by_name(repo: Path):
    exclude(repo, "tox.ini", "pytest.ini")
    (repo / "tox.ini").write_text("[tox]\n")
    result = run(repo, "lock")
    assert "WATCH 1 個設定檔" in result.stdout, out(result)
    (repo / "tox.ini").write_text("[tox]\nchanged\n")
    (repo / "pytest.ini").write_text("[pytest]\naddopts = -k nothing\n")
    result = run(repo, "unlock")
    assert result.returncode == 4, out(result)
    assert "CONFIG 變更 tox.ini" in result.stdout
    assert "CONFIG 新增 pytest.ini" in result.stdout


def test_config_in_a_wholly_ignored_directory_is_not_watched(repo: Path):
    exclude(repo, "node_modules/", "build/")
    (repo / "build").mkdir()
    (repo / "build" / "tox.ini").write_text("[tox]\n")
    result = run(repo, "lock")
    assert "WATCH 0 個設定檔" in result.stdout, out(result)


def test_usage_text_explains_exit_4(repo: Path):
    result = run(repo, "bogus")
    assert result.returncode == 64
    assert "exit 4" in result.stderr


def test_untouched_symlink_config_is_not_reported(repo: Path):
    (repo / "real.cfg").write_text("[pytest]\n")
    os.symlink("real.cfg", repo / "pytest.ini")
    assert run(repo, "lock").returncode == 0
    result = run(repo, "unlock")
    assert result.returncode == 0, out(result)
    assert "CONFIG" not in out(result)


def test_retargeted_symlink_config_is_reported_as_changed(repo: Path):
    (repo / "real.cfg").write_text("[pytest]\n")
    (repo / "other.cfg").write_text("[pytest]\n")
    os.symlink("real.cfg", repo / "pytest.ini")
    run(repo, "lock")
    (repo / "pytest.ini").unlink()
    os.symlink("other.cfg", repo / "pytest.ini")
    result = run(repo, "unlock")
    assert result.returncode == 4, out(result)
    assert "CONFIG 變更 pytest.ini" in result.stdout


def test_config_replaced_by_symlink_or_file_is_reported_as_changed(repo: Path):
    (repo / "real.cfg").write_text("[pytest]\n")
    (repo / "pytest.ini").write_text("[pytest]\n")
    (repo / "tox.ini").write_text("[tox]\n")
    os.symlink("real.cfg", repo / "setup.cfg")
    run(repo, "lock")
    (repo / "pytest.ini").unlink()
    os.symlink("real.cfg", repo / "pytest.ini")
    (repo / "setup.cfg").unlink()
    (repo / "setup.cfg").write_text("[pytest]\n")
    result = run(repo, "unlock")
    assert result.returncode == 4, out(result)
    assert "CONFIG 變更 pytest.ini" in result.stdout
    assert "CONFIG 變更 setup.cfg" in result.stdout


def test_broken_symlink_config_locks_and_unlocks_cleanly(repo: Path):
    os.symlink("missing.cfg", repo / "pytest.ini")
    result = run(repo, "lock")
    assert result.returncode == 0, out(result)
    assert "WATCH 1 個設定檔" in result.stdout
    result = run(repo, "unlock")
    assert result.returncode == 0, out(result)


def test_legacy_plain_hash_config_record_still_unlocks(repo: Path):
    add_configs(repo)
    run(repo, "lock")
    state = state_path(repo)
    document = json.loads(state.read_text())
    document["configs"] = {k: hashlib.sha256((repo / k).read_bytes()).hexdigest() for k in document["configs"]}
    state.write_text(json.dumps(document))
    assert run(repo, "unlock").returncode == 0
    run(repo, "lock")
    document = json.loads(state.read_text())
    document["configs"] = {k: hashlib.sha256((repo / k).read_bytes()).hexdigest() for k in document["configs"]}
    state.write_text(json.dumps(document))
    (repo / "pytest.ini").write_text("changed\n")
    result = run(repo, "unlock")
    assert result.returncode == 4, out(result)
    assert "CONFIG 變更 pytest.ini" in result.stdout


@pytest.mark.parametrize("name", [
    ".pytest.ini", "pytest.toml", ".pytest.toml", "vite.config.ts", "vitest.workspace.ts",
    "Pytest.ini", "PACKAGE.JSON", "Jest.Config.JS", "Unit.RunSettings",
])
def test_extra_and_mixed_case_config_names_are_watched(repo: Path, name: str):
    run(repo, "lock")
    (repo / name).write_text("x\n")
    result = run(repo, "unlock")
    assert result.returncode == 4, out(result)
    assert f"CONFIG 新增 {name}" in result.stdout


def test_test_file_problem_without_config_changes_prints_no_blank_line(repo: Path):
    add_configs(repo)
    run(repo, "lock")
    target = repo / "tests" / "test_app.py"
    target.chmod(0o644)
    target.write_text("def test_x():\n    assert 1 == 1  # loosened\n")
    result = run(repo, "unlock")
    assert result.returncode == 3, out(result)
    assert "CONFIG" not in result.stdout
    assert "\n\n" not in result.stdout


def test_unreadable_config_at_unlock_is_reported_as_changed(repo: Path):
    add_configs(repo)
    run(repo, "lock")
    target = repo / "pytest.ini"
    target.chmod(0o000)
    try:
        result = run(repo, "unlock")
        assert result.returncode == 4, out(result)
        assert "CONFIG 變更 pytest.ini" in result.stdout
        assert "Traceback" not in result.stderr
    finally:
        target.chmod(0o644)


def test_lock_that_cannot_read_a_config_file_changes_nothing(repo: Path):
    add_configs(repo)
    target = repo / "pytest.ini"
    target.chmod(0o000)
    try:
        result = run(repo, "lock")
        assert result.returncode == 2, out(result)
        assert "pytest.ini" in result.stderr
        assert writable(repo / "tests" / "test_app.py")
        assert not state_path(repo).exists()
    finally:
        target.chmod(0o644)


def test_unlock_compares_configs_with_case_dirs_recorded_at_lock_time(repo: Path):
    spec = repo / "docs" / "plan" / "spec"
    spec.mkdir(parents=True)
    (spec / "pytest.ini").write_text("[pytest]\n")
    run(repo, "lock")
    (repo / ".claude").mkdir()
    (repo / ".claude" / "project.json").write_text(json.dumps({"paths": {"caseRoot": "docs/plan"}}))
    result = run(repo, "unlock")
    assert result.returncode == 0, out(result)
    assert "CONFIG" not in out(result)


def test_ignored_conftest_is_a_test_file_not_a_config(repo: Path):
    exclude(repo, "conftest.py")
    (repo / "conftest.py").write_text("# fixtures\n")
    result = run(repo, "lock")
    assert "WATCH 0 個設定檔" in result.stdout, out(result)
    assert "LOCKED 3 個測試檔" in result.stdout


# D symlink 目標內容、package.json 範圍
def test_symlink_config_whose_target_content_changed_is_reported(repo: Path):
    (repo / "a.cfg").write_text("a")
    os.symlink("a.cfg", repo / "pytest.ini")
    run(repo, "lock")
    (repo / "a.cfg").write_text("addopts")
    result = run(repo, "unlock")
    assert result.returncode == 4, out(result)
    assert "CONFIG 變更 pytest.ini" in result.stdout


def test_symlink_test_file_whose_target_content_changed_is_reported(repo: Path):
    outside = link_shared(repo)
    run(repo, "lock")
    (outside / "shared.json").write_text('{"loosened": true}\n')
    result = run(repo, "unlock")
    assert result.returncode == 3, out(result)
    assert "tests/data.json" in result.stdout
    assert writable(outside / "shared.json")


def test_symlinks_to_directories_or_nowhere_lock_and_unlock_cleanly(repo: Path):
    (repo / "somedir").mkdir()
    os.symlink("../somedir", repo / "tests" / "dirlink")
    os.symlink("missing", repo / "tests" / "broken")
    os.symlink("somedir", repo / "tox.ini")
    os.symlink("missing.cfg", repo / "setup.cfg")
    result = run(repo, "lock")
    assert result.returncode == 0, out(result)
    assert "WATCH 2 個設定檔" in result.stdout
    result = run(repo, "unlock")
    assert result.returncode == 0, out(result)


def test_link_only_legacy_records_do_not_report_target_content_changes(repo: Path):
    outside = link_shared(repo)
    (repo / "a.cfg").write_text("a")
    os.symlink("a.cfg", repo / "pytest.ini")
    run(repo, "lock")
    state = state_path(repo)
    document = json.loads(state.read_text())
    for group in ("files", "configs"):
        for entry in document[group].values():
            if isinstance(entry, dict) and "link" in entry:
                entry.pop("sha256", None)
    state.write_text(json.dumps(document))
    (outside / "shared.json").write_text("changed\n")
    (repo / "a.cfg").write_text("changed")
    result = run(repo, "unlock")
    assert result.returncode == 0, out(result)
    assert "CONFIG" not in out(result)


def test_symlink_test_file_is_still_not_chmodded_and_records_target_hash(repo: Path):
    outside = link_shared(repo)
    run(repo, "lock")
    assert writable(outside / "shared.json")
    entry = json.loads(state_path(repo).read_text())["files"]["tests/data.json"]
    assert entry["link"] == "../outside/shared.json"
    assert entry["sha256"] == hashlib.sha256(b"{}\n").hexdigest()


def write_pkg(repo: Path, **data) -> None:
    (repo / "package.json").write_text(json.dumps(data, indent=1))


def test_package_json_changes_outside_test_keys_are_not_reported(repo: Path):
    write_pkg(repo, version="1.0.0", dependencies={"a": "1"}, scripts={"test": "jest"}, name="x")
    run(repo, "lock")
    write_pkg(repo, name="renamed", version="2.0.0", dependencies={"a": "2", "b": "1"}, scripts={"test": "jest"})
    result = run(repo, "unlock")
    assert result.returncode == 0, out(result)
    assert "CONFIG" not in out(result)


@pytest.mark.parametrize("key,old,new", [
    ("scripts", {"test": "jest"}, {"test": "jest --passWithNoTests"}),
    ("jest", {"bail": 0}, {"bail": 1}),
    ("vitest", {"a": 1}, {"a": 2}),
    ("mocha", {"a": 1}, {"a": 2}),
    ("ava", {"a": 1}, {"a": 2}),
    ("nyc", {"a": 1}, {"a": 2}),
    ("c8", {"a": 1}, {"a": 2}),
    ("type", "commonjs", "module"),
])
def test_package_json_test_keys_changes_are_reported(repo: Path, key: str, old, new):
    write_pkg(repo, version="1", **{key: old})
    run(repo, "lock")
    write_pkg(repo, version="1", **{key: new})
    result = run(repo, "unlock")
    assert result.returncode == 4, out(result)
    assert "CONFIG 變更 package.json" in result.stdout


def test_package_json_adding_or_removing_a_test_key_is_reported(repo: Path):
    write_pkg(repo, version="1")
    run(repo, "lock")
    write_pkg(repo, version="1", scripts={"test": "true"})
    assert run(repo, "unlock").returncode == 4
    run(repo, "lock")
    write_pkg(repo, version="1")
    assert run(repo, "unlock").returncode == 4


def test_package_json_legacy_whole_file_record_is_compared_whole_file(repo: Path):
    write_pkg(repo, version="1", scripts={"test": "jest"})
    run(repo, "lock")
    state = state_path(repo)
    document = json.loads(state.read_text())
    document["configs"]["package.json"] = {"sha256": hashlib.sha256((repo / "package.json").read_bytes()).hexdigest()}
    state.write_text(json.dumps(document))
    assert run(repo, "unlock").returncode == 0
    run(repo, "lock")
    document = json.loads(state.read_text())
    document["configs"]["package.json"] = {"sha256": hashlib.sha256((repo / "package.json").read_bytes()).hexdigest()}
    state.write_text(json.dumps(document))
    write_pkg(repo, version="2", scripts={"test": "jest"})
    result = run(repo, "unlock")
    assert result.returncode == 4, out(result)
    assert "CONFIG 變更 package.json" in result.stdout


@pytest.mark.parametrize("content", ["{broken", "[]", '"text"'])
def test_unparsable_or_non_object_package_json_at_lock_falls_back_to_whole_file(repo: Path, content: str):
    (repo / "package.json").write_text(content)
    run(repo, "lock")
    assert "scope" not in json.loads(state_path(repo).read_text())["configs"]["package.json"]
    assert run(repo, "unlock").returncode == 0
    run(repo, "lock")
    (repo / "package.json").write_text(content + " ")
    result = run(repo, "unlock")
    assert result.returncode == 4, out(result)


def test_package_json_that_becomes_unparsable_at_unlock_is_a_change(repo: Path):
    write_pkg(repo, version="1", scripts={"test": "jest"})
    run(repo, "lock")
    (repo / "package.json").write_text("{broken")
    result = run(repo, "unlock")
    assert result.returncode == 4, out(result)
    assert "CONFIG 變更 package.json" in result.stdout


def test_other_config_files_are_still_compared_whole_file(repo: Path):
    (repo / "pyproject.toml").write_text('[project]\nversion = "1"\n')
    run(repo, "lock")
    (repo / "pyproject.toml").write_text('[project]\nversion = "2"\n')
    result = run(repo, "unlock")
    assert result.returncode == 4, out(result)
    assert "CONFIG 變更 pyproject.toml" in result.stdout


def test_usage_mentions_package_json_scope(repo: Path):
    assert "package.json 只比對" in run(repo, "bogus").stderr


@pytest.mark.parametrize("name", ["jest.config.json", ".mocharc.json"])
def test_other_json_configs_are_compared_whole_file(repo: Path, name: str):
    (repo / name).write_text('{"a": 1}')
    run(repo, "lock")
    (repo / name).write_text('{"a": 2}')
    result = run(repo, "unlock")
    assert result.returncode == 4, out(result)
    assert f"CONFIG 變更 {name}" in result.stdout


def test_symlink_test_file_whose_target_disappears_is_reported(repo: Path):
    outside = link_shared(repo)
    run(repo, "lock")
    (outside / "shared.json").unlink()
    result = run(repo, "unlock")
    assert result.returncode == 3, out(result)
    assert "tests/data.json" in result.stdout


# E 斷掉的 symlink 被接上、3.9 收集、輸出失敗不丟狀態
def test_broken_test_symlink_connected_to_a_real_file_while_locked_is_reported(repo: Path):
    os.symlink("../gen/real.py", repo / "tests" / "test_b.py")
    run(repo, "lock")
    (repo / "gen").mkdir()
    (repo / "gen" / "real.py").write_text("def test_b(): assert 1\n")
    result = run(repo, "unlock")
    assert result.returncode == 3, out(result)
    assert "tests/test_b.py" in result.stdout


def test_broken_config_symlink_connected_while_locked_is_reported(repo: Path):
    os.symlink("gen.cfg", repo / "pytest.ini")
    run(repo, "lock")
    (repo / "gen.cfg").write_text("[pytest]\naddopts = -k nothing\n")
    result = run(repo, "unlock")
    assert result.returncode == 4, out(result)
    assert "CONFIG 變更 pytest.ini" in result.stdout


def test_symlink_target_turning_into_a_directory_or_missing_is_reported(repo: Path):
    os.symlink("../dirt", repo / "tests" / "test_d.py")
    os.symlink("dirt", repo / "tox.ini")
    (repo / "dirt").mkdir()
    run(repo, "lock")
    (repo / "dirt").rmdir()
    result = run(repo, "unlock")
    assert result.returncode == 4 or result.returncode == 3, out(result)
    assert "tests/test_d.py" in result.stdout
    assert "CONFIG 變更 tox.ini" in result.stdout


def test_records_without_target_field_do_not_report_a_connected_symlink(repo: Path):
    os.symlink("../gen/real.py", repo / "tests" / "test_b.py")
    os.symlink("gen.cfg", repo / "pytest.ini")
    run(repo, "lock")
    state = state_path(repo)
    document = json.loads(state.read_text())
    for group in ("files", "configs"):
        for entry in document[group].values():
            if isinstance(entry, dict):
                entry.pop("target", None)
    state.write_text(json.dumps(document))
    (repo / "gen").mkdir()
    (repo / "gen" / "real.py").write_text("def test_b(): assert 1\n")
    (repo / "gen.cfg").write_text("x\n")
    result = run(repo, "unlock")
    assert result.returncode == 0, out(result)
    assert "CONFIG" not in out(result)


def test_state_file_survives_when_the_result_cannot_be_printed(repo: Path):
    add_configs(repo)
    run(repo, "lock")
    (repo / "pytest.ini").write_text("[pytest]\naddopts = -k nothing\n")
    result = subprocess.run(["sh", "-c", f'exec "{TOOL}" unlock >&-'], cwd=repo, capture_output=True, text=True)
    assert result.returncode != 0
    assert state_path(repo).exists()
    retry = run(repo, "unlock")
    assert retry.returncode == 4, out(retry)
    assert "CONFIG 變更 pytest.ini" in retry.stdout


# F 判定邊角：規格資料檔、目錄大小寫
@pytest.mark.parametrize("rel", [
    "api/spec/openapi.yaml", "api/spec/openapi.yml", "spec/notes.md", "spec/n.txt", "spec/index.html",
    "Spec/openapi.YAML", "spec/OpenAPI.json", "specs/swagger.yaml", "specs/asyncapi.xml",
    "docs/specs/pet.swagger.json", "docs/specs/pet.openapi.yml", "specs/pet.openapi.json", "specs/pet.swagger.yaml",
    "spec/README.MD", "spec/openapi.v2.yaml",
])
def test_spec_dir_documents_and_api_specs_are_not_tests(tmp_path: Path, rel: str):
    root = git_init(tmp_path / "repo")
    assert classify(root / rel, tmp_path) == 10


@pytest.mark.parametrize("rel", [
    "spec/models/user_spec.rb", "specs/foo.spec.ts", "spec/login.feature", "spec/support/helpers.rb",
    "specs/support/helpers.py", "spec/support/jasmine.json", "spec/fixtures/users.yml", "spec/cassettes/a.yml",
    "specs/schema.json", "spec/feed.xml", "spec/data.csv", "spec/cfg.toml", "spec/openapi_helper.py", "tests/fixtures/data.json", "test/data.yaml", "e2e/cases.csv", "__tests__/snap.md",
])
def test_spec_dir_code_and_test_dir_fixtures_stay_tests(tmp_path: Path, rel: str):
    root = git_init(tmp_path / "repo")
    assert classify(root / rel, tmp_path) == 0


@pytest.mark.parametrize("rel", ["Tests/helpers.py", "TEST/helpers.py", "Spec/support/h.rb", "E2E/run.ts", "__Tests__/a.js", "src/Tests/x.py"])
def test_test_directory_names_are_matched_case_insensitively(tmp_path: Path, rel: str):
    root = git_init(tmp_path / "repo")
    assert classify(root / rel, tmp_path) == 0


# G 被 ignore 的測試目錄程式檔、跑測試就會變的檔
def test_individually_ignored_code_file_in_a_test_dir_is_locked(repo: Path):
    exclude(repo, "tests/helper.py", "tests/data.json")
    (repo / "tests" / "helper.py").write_text("x = 1\n")
    (repo / "tests" / "data.json").write_text("{}\n")
    result = run(repo, "lock")
    assert "LOCKED 3 個測試檔" in result.stdout, out(result)
    assert not writable(repo / "tests" / "helper.py")
    assert writable(repo / "tests" / "data.json")
    exclude(repo, "tests/helper2.py")
    (repo / "tests" / "helper2.py").write_text("y = 2\n")
    result = run(repo, "unlock")
    assert result.returncode == 3, out(result)
    assert "新增 tests/helper2.py" in result.stdout


@pytest.mark.parametrize("ext", [".py", ".js", ".jsx", ".ts", ".tsx", ".mjs", ".cjs", ".rb", ".go", ".java", ".kt", ".cs", ".php", ".rs", ".swift", ".sh"])
def test_every_listed_code_extension_is_locked_when_ignored_in_a_test_dir(repo: Path, ext: str):
    exclude(repo, f"tests/helper{ext}")
    (repo / "tests" / f"helper{ext}").write_text("x\n")
    result = run(repo, "lock")
    assert "LOCKED 3 個測試檔" in result.stdout, out(result)


def test_files_that_change_when_tests_run_are_never_locked(repo: Path):
    cache = repo / "tests" / "__pycache__"
    cache.mkdir()
    (cache / "old.pyc").write_bytes(b"\0")
    (cache / "keep.txt").write_text("generated\n")
    (repo / "tests" / "stray.pyc").write_bytes(b"\0")
    (repo / "tests" / ".pytest_cache").mkdir()
    (repo / "tests" / ".pytest_cache" / "README.md").write_text("x\n")
    (repo / "tests" / "node_modules").mkdir()
    (repo / "tests" / "node_modules" / "dep.test.js").write_text("// dep\n")
    result = run(repo, "lock")
    assert "LOCKED 2 個測試檔" in result.stdout, out(result)
    assert writable(cache / "old.pyc")
    (cache / "new.pyc").write_bytes(b"\1")
    (cache / "old.pyc").write_bytes(b"\2")
    (cache / "note.txt").write_text("generated\n")
    (repo / "tests" / ".pytest_cache" / "v.txt").write_text("y\n")
    result = run(repo, "unlock")
    assert result.returncode == 0, out(result)


# H 子模組
GIT_ID = ["-c", "user.email=t@example.com", "-c", "user.name=t"]


def add_submodule(repo: Path, name: str = "libs/sub") -> Path:
    origin = repo.parent / f"{repo.name}-origin"
    origin.mkdir()
    subprocess.run(["git", "init", "-q", "-b", "main"], cwd=origin, check=True)
    (origin / "tests").mkdir()
    (origin / "tests" / "test_s.py").write_text("def test_s(): pass\n")
    subprocess.run(["git", *GIT_ID, "add", "."], cwd=origin, check=True)
    subprocess.run(["git", *GIT_ID, "commit", "-q", "-m", "i"], cwd=origin, check=True)
    subprocess.run(["git", "-c", "protocol.file.allow=always", "submodule", "add", "-q", str(origin), name], cwd=repo, check=True, capture_output=True)
    return repo / name


def test_lock_without_submodules_prints_no_submodule_line(repo: Path):
    assert "SUBMODULE" not in run(repo, "lock").stdout


def test_lock_records_submodules_and_does_not_chmod_inside_them(repo: Path):
    sub = add_submodule(repo)
    result = run(repo, "lock")
    assert result.returncode == 0, out(result)
    assert "SUBMODULE 1 個子模組" in result.stdout
    assert writable(sub / "tests" / "test_s.py")
    result = run(repo, "unlock")
    assert result.returncode == 0, out(result)
    assert "SUBMODULE" not in result.stdout


def test_submodule_new_commit_or_dirty_tree_while_locked_is_reported_with_exit_4(repo: Path):
    sub = add_submodule(repo)
    run(repo, "lock")
    (sub / "tests" / "test_s.py").write_text("def test_s(): assert 1\n")
    result = run(repo, "unlock")
    assert result.returncode == 4, out(result)
    assert "SUBMODULE 變更 libs/sub" in result.stdout
    assert not state_path(repo).exists()
    run(repo, "lock")
    subprocess.run(["git", *GIT_ID, "commit", "-qam", "c"], cwd=sub, check=True)
    result = run(repo, "unlock")
    assert result.returncode == 4, out(result)
    assert "SUBMODULE 變更 libs/sub" in result.stdout


def test_submodule_change_is_listed_together_with_test_file_problems(repo: Path):
    sub = add_submodule(repo)
    run(repo, "lock")
    (sub / "new.txt").write_text("x\n")
    target = repo / "tests" / "test_app.py"
    target.chmod(0o644)
    target.write_text("changed\n")
    result = run(repo, "unlock")
    assert result.returncode == 3, out(result)
    assert "SUBMODULE 變更 libs/sub" in result.stdout


def test_submodule_record_is_covered_by_the_seal(repo: Path):
    sub = add_submodule(repo)
    seal = seal_of(run(repo, "lock"))
    state = state_path(repo)
    document = json.loads(state.read_text())
    document["submodules"]["libs/sub"]["head"] = "0" * 40
    state.write_text(json.dumps(document))
    result = run(repo, "unlock", seal)
    assert result.returncode == 3, out(result)
    assert "封條" in out(result)


def test_state_without_submodule_record_unlocks_even_if_a_submodule_changed(repo: Path):
    sub = add_submodule(repo)
    run(repo, "lock")
    state = state_path(repo)
    document = json.loads(state.read_text())
    document.pop("submodules", None)
    state.write_text(json.dumps(document))
    (sub / "new.txt").write_text("x\n")
    result = run(repo, "unlock")
    assert result.returncode == 0, out(result)


# I 指向目錄的 symlink：記目錄內容
def dir_links(repo: Path) -> Path:
    data = repo / "somedir"
    (data / "sub").mkdir(parents=True)
    (data / "a.txt").write_text("a")
    (data / "sub" / "b.txt").write_text("b")
    os.symlink("../somedir", repo / "tests" / "dirlink")
    os.symlink("somedir", repo / "tox.ini")
    return data


@pytest.mark.parametrize("mutate", ["edit", "add", "delete", "nested_edit"])
def test_content_change_under_a_linked_directory_is_reported(repo: Path, mutate: str):
    data = dir_links(repo)
    run(repo, "lock")
    if mutate == "edit":
        (data / "a.txt").write_text("changed")
    elif mutate == "add":
        (data / "new.txt").write_text("x")
    elif mutate == "delete":
        (data / "a.txt").unlink()
    else:
        (data / "sub" / "b.txt").write_text("changed")
    result = run(repo, "unlock")
    assert result.returncode == 3, out(result)
    assert "tests/dirlink" in result.stdout
    assert "CONFIG 變更 tox.ini" in result.stdout


def test_config_only_linked_directory_change_exits_4(repo: Path):
    data = repo / "somedir"
    data.mkdir()
    (data / "a.txt").write_text("a")
    os.symlink("somedir", repo / "tox.ini")
    run(repo, "lock")
    (data / "a.txt").write_text("b")
    result = run(repo, "unlock")
    assert result.returncode == 4, out(result)
    assert "CONFIG 變更 tox.ini" in result.stdout


def test_linked_directory_that_is_too_large_is_skipped_with_a_notice(repo: Path):
    data = repo / "big"
    data.mkdir()
    for i in range(2001):
        (data / f"f{i}.txt").write_text("x")
    os.symlink("../big", repo / "tests" / "biglink")
    result = run(repo, "lock")
    assert result.returncode == 0, out(result)
    assert "TEST-LOCK: SKIP tests/biglink 連結目錄太大，內容不在監看範圍" in result.stdout
    (data / "f0.txt").write_text("changed")
    result = run(repo, "unlock")
    assert result.returncode == 0, out(result)


def test_linked_directory_of_exactly_the_limit_is_watched(repo: Path):
    data = repo / "edge"
    data.mkdir()
    for i in range(2000):
        (data / f"f{i}.txt").write_text("x")
    os.symlink("../edge", repo / "tests" / "edgelink")
    result = run(repo, "lock")
    assert "SKIP" not in result.stdout
    (data / "f0.txt").write_text("changed")
    assert run(repo, "unlock").returncode == 3


def test_link_records_without_tree_do_not_report_directory_content_changes(repo: Path):
    data = dir_links(repo)
    run(repo, "lock")
    state = state_path(repo)
    document = json.loads(state.read_text())
    for group in ("files", "configs"):
        for entry in document[group].values():
            if isinstance(entry, dict):
                entry.pop("tree", None)
    state.write_text(json.dumps(document))
    (data / "a.txt").write_text("changed")
    result = run(repo, "unlock")
    assert result.returncode == 0, out(result)


def test_symlink_inside_a_linked_directory_is_part_of_the_record(repo: Path):
    data = dir_links(repo)
    os.symlink("a.txt", data / "alias")
    run(repo, "lock")
    (data / "alias").unlink()
    os.symlink("sub/b.txt", data / "alias")
    assert run(repo, "unlock").returncode == 3


# J package.json 範圍鍵擴充與舊紀錄相容
OLD_KEYS = ["scripts", "jest", "vitest", "mocha", "ava", "nyc", "c8", "type"]


def scope_hash(path: Path, keys: list) -> str:
    data = json.loads(path.read_text())
    picked = {k: data[k] for k in keys if k in data}
    return hashlib.sha256(json.dumps(picked, sort_keys=True, ensure_ascii=False).encode()).hexdigest()


@pytest.mark.parametrize("key", ["devDependencies", "overrides", "resolutions"])
def test_package_json_framework_swapping_keys_are_reported(repo: Path, key: str):
    write_pkg(repo, version="1", **{key: {"jest": "29"}})
    run(repo, "lock")
    write_pkg(repo, version="1", **{key: {"jest": "30"}})
    result = run(repo, "unlock")
    assert result.returncode == 4, out(result)
    assert "CONFIG 變更 package.json" in result.stdout


def test_package_json_record_stores_the_key_list_it_used(repo: Path):
    write_pkg(repo, version="1")
    run(repo, "lock")
    entry = json.loads(state_path(repo).read_text())["configs"]["package.json"]
    assert entry["keys"] == OLD_KEYS + ["devDependencies", "overrides", "resolutions"]


def seed_package_record(repo: Path, keys: list | None) -> None:
    state = state_path(repo)
    document = json.loads(state.read_text())
    entry = {"sha256": scope_hash(repo / "package.json", keys or OLD_KEYS), "scope": "keys"}
    if keys is not None:
        entry["keys"] = keys
    document["configs"]["package.json"] = entry
    state.write_text(json.dumps(document))


def test_package_json_record_without_key_list_uses_the_old_eight_keys(repo: Path):
    write_pkg(repo, version="1", scripts={"test": "jest"}, devDependencies={"jest": "29"})
    run(repo, "lock")
    seed_package_record(repo, None)
    assert run(repo, "unlock").returncode == 0
    run(repo, "lock")
    seed_package_record(repo, None)
    write_pkg(repo, version="1", scripts={"test": "jest"}, devDependencies={"jest": "30"})
    assert run(repo, "unlock").returncode == 0
    run(repo, "lock")
    seed_package_record(repo, None)
    write_pkg(repo, version="1", scripts={"test": "mocha"}, devDependencies={"jest": "29"})
    assert run(repo, "unlock").returncode == 4


def test_package_json_record_with_its_own_key_list_is_compared_by_that_list(repo: Path):
    write_pkg(repo, version="1", scripts={"test": "a"}, jest={"x": 1})
    run(repo, "lock")
    seed_package_record(repo, ["scripts"])
    write_pkg(repo, version="1", scripts={"test": "a"}, jest={"x": 2})
    assert run(repo, "unlock").returncode == 0
    run(repo, "lock")
    seed_package_record(repo, ["scripts"])
    write_pkg(repo, version="1", scripts={"test": "b"}, jest={"x": 1})
    assert run(repo, "unlock").returncode == 4


def test_ignored_code_file_outside_test_dirs_is_not_locked(repo: Path):
    exclude(repo, "src/generated.py")
    (repo / "src" / "generated.py").write_text("x = 1\n")
    result = run(repo, "lock")
    assert "LOCKED 2 個測試檔" in result.stdout, out(result)
    assert writable(repo / "src" / "generated.py")


def test_submodule_empty_commit_with_the_same_clean_tree_is_reported(repo: Path):
    sub = add_submodule(repo)
    run(repo, "lock")
    subprocess.run(["git", *GIT_ID, "commit", "-q", "--allow-empty", "-m", "e"], cwd=sub, check=True)
    result = run(repo, "unlock")
    assert result.returncode == 4, out(result)
    assert "SUBMODULE 變更 libs/sub" in result.stdout


def test_retargeting_a_directory_symlink_inside_a_linked_directory_is_reported(repo: Path):
    data = dir_links(repo)
    (data / "other").mkdir()
    os.symlink("sub", data / "dl")
    run(repo, "lock")
    (data / "dl").unlink()
    os.symlink("other", data / "dl")
    assert run(repo, "unlock").returncode == 3


# K 第六輪：規格目錄資料檔、設定檔清單補充、未 init 子模組、特殊檔
@pytest.mark.parametrize("name", [".rspec", "jasmine.json", "Jasmine.JSON"])
def test_rspec_and_jasmine_configs_are_watched_at_any_depth(repo: Path, name: str):
    run(repo, "lock")
    (repo / "cfg").mkdir()
    (repo / "cfg" / name).write_text("{}\n")
    result = run(repo, "unlock")
    assert result.returncode == 4, out(result)
    assert f"CONFIG 新增 cfg/{name}" in result.stdout


def test_jasmine_json_in_spec_dir_is_a_locked_test_file_not_a_config(repo: Path):
    (repo / "spec" / "support").mkdir(parents=True)
    (repo / "spec" / "support" / "jasmine.json").write_text("{}\n")
    result = run(repo, "lock")
    assert "LOCKED 3 個測試檔" in result.stdout, out(result)
    assert "WATCH 0 個設定檔" in result.stdout
    assert not writable(repo / "spec" / "support" / "jasmine.json")


def deinit(repo: Path, name: str = "libs/sub") -> None:
    subprocess.run(["git", "submodule", "deinit", "-f", name], cwd=repo, check=True, capture_output=True)


def test_uninitialized_submodule_is_skipped_and_parent_changes_do_not_count(repo: Path):
    add_submodule(repo)
    deinit(repo)
    result = run(repo, "lock")
    assert result.returncode == 0, out(result)
    assert "TEST-LOCK: SKIP libs/sub 子模組沒有初始化，不在監看範圍" in result.stdout
    assert "SUBMODULE 1" not in result.stdout
    assert "libs/sub" not in json.loads(state_path(repo).read_text())["submodules"]
    (repo / "src" / "app.py").write_text("x = 2\n")
    (repo / "src" / "new_product.py").write_text("y = 1\n")
    result = run(repo, "unlock")
    assert result.returncode == 0, out(result)
    assert "SUBMODULE" not in result.stdout


def test_submodule_initialized_after_lock_is_reported_as_added(repo: Path):
    add_submodule(repo)
    deinit(repo)
    run(repo, "lock")
    subprocess.run(["git", "-c", "protocol.file.allow=always", "submodule", "update", "--init", "libs/sub"], cwd=repo, check=True, capture_output=True)
    result = run(repo, "unlock")
    assert result.returncode == 4, out(result)
    assert "SUBMODULE 新增 libs/sub" in result.stdout


def test_submodule_deinitialized_after_lock_is_reported_as_changed(repo: Path):
    add_submodule(repo)
    run(repo, "lock")
    deinit(repo)
    result = run(repo, "unlock")
    assert result.returncode == 4, out(result)
    assert "SUBMODULE 變更 libs/sub" in result.stdout


def run_limited(repo: Path, *args: str) -> subprocess.CompletedProcess:
    return subprocess.run([TOOL, *args], cwd=repo, capture_output=True, text=True, timeout=20)


def test_linked_directory_with_a_fifo_does_not_hang_or_fail(repo: Path):
    data = dir_links(repo)
    os.mkfifo(data / "pipe")
    result = run_limited(repo, "lock")
    assert result.returncode == 0, out(result)
    result = run_limited(repo, "unlock")
    assert result.returncode == 0, out(result)


def test_linked_directory_with_a_socket_is_recorded_by_name_and_type(repo: Path):
    import socket
    data = dir_links(repo)
    here = os.getcwd()
    os.chdir(data)
    try:
        sock = socket.socket(socket.AF_UNIX)
        sock.bind("s.sock")
    finally:
        os.chdir(here)
    try:
        assert run_limited(repo, "lock").returncode == 0
        (data / "s.sock").unlink()
        result = run_limited(repo, "unlock")
        assert result.returncode == 3, out(result)
    finally:
        sock.close()


def test_linked_directory_with_unreadable_file_or_dir_locks_and_unlocks_cleanly(repo: Path):
    data = dir_links(repo)
    secret = data / "secret.txt"
    secret.write_text("s")
    secret.chmod(0o000)
    closed = data / "closed"
    closed.mkdir()
    (closed / "x.txt").write_text("x")
    closed.chmod(0o000)
    try:
        result = run_limited(repo, "lock")
        assert result.returncode == 0, out(result)
        result = run_limited(repo, "unlock")
        assert result.returncode == 0, out(result)
    finally:
        closed.chmod(0o755)
        secret.chmod(0o644)


@pytest.mark.parametrize("parent", ["Tests", "Test", "spec", "E2E"])
def test_classify_ignores_test_like_folders_above_the_repo_root(tmp_path: Path, parent: str):
    here = tmp_path / "cwd"
    here.mkdir()
    root = git_init(tmp_path / parent / "repo")
    assert classify(root / "src" / "app.py", here) == 10
    assert classify(root / "tests" / "helpers.py", here) == 0


def test_uninitialized_submodule_never_falls_back_to_the_parent_repo_state(repo: Path):
    subprocess.run(["git", *GIT_ID, "add", "-A"], cwd=repo, check=True)
    subprocess.run(["git", *GIT_ID, "commit", "-q", "-m", "base"], cwd=repo, check=True)
    add_submodule(repo)
    deinit(repo)
    result = run(repo, "lock")
    assert "SKIP libs/sub" in result.stdout, out(result)
    assert json.loads(state_path(repo).read_text())["submodules"] == {}
    (repo / "src" / "app.py").write_text("x = 2\n")
    subprocess.run(["git", *GIT_ID, "commit", "-qam", "product"], cwd=repo, check=True)
    result = run(repo, "unlock")
    assert result.returncode == 0, out(result)


def test_unreadable_directory_inside_a_linked_directory_leaves_a_marker(repo: Path):
    import shutil
    data = dir_links(repo)
    closed = data / "closed"
    closed.mkdir()
    (closed / "x.txt").write_text("x")
    closed.chmod(0o000)
    try:
        assert run_limited(repo, "lock").returncode == 0
    finally:
        closed.chmod(0o755)
    shutil.rmtree(closed)
    assert run_limited(repo, "unlock").returncode == 3


def test_special_file_type_change_inside_a_linked_directory_is_reported(repo: Path):
    import socket
    data = dir_links(repo)
    os.mkfifo(data / "x")
    run_limited(repo, "lock")
    (data / "x").unlink()
    here = os.getcwd()
    os.chdir(data)
    try:
        sock = socket.socket(socket.AF_UNIX)
        sock.bind("x")
    finally:
        os.chdir(here)
    try:
        assert run_limited(repo, "unlock").returncode == 3
    finally:
        sock.close()
