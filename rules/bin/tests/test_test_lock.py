"""test-lock：只實作輪期間把測試檔設成唯讀，解鎖時核對有沒有被動過。"""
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


def test_multi_segment_case_root_from_workflow_json_is_a_case_folder(repo: Path):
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
    document["configs"] = {k: (v if isinstance(v, str) else v["sha256"]) for k, v in document["configs"].items()}
    state.write_text(json.dumps(document))
    assert run(repo, "unlock").returncode == 0
    run(repo, "lock")
    document = json.loads(state.read_text())
    document["configs"] = {k: (v if isinstance(v, str) else v["sha256"]) for k, v in document["configs"].items()}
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
