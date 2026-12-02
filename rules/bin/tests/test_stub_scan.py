"""stub-scan：把接線檢查的第二、三層（以及帶 --plan 的第一層）列成待裁決清單。"""
import os
import subprocess
from pathlib import Path

import pytest

TOOL = os.environ.get("STUB_SCAN", str(Path(__file__).resolve().parents[1] / "stub-scan"))


def git(repo: Path, *args: str) -> str:
    return subprocess.run(["git", *args], cwd=repo, capture_output=True, text=True, check=True).stdout


def run(repo: Path, *args: str) -> subprocess.CompletedProcess:
    return subprocess.run([TOOL, *args], cwd=repo, capture_output=True, text=True)


def write(repo: Path, rel: str, text: str) -> None:
    path = repo / rel
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(text)


@pytest.fixture
def repo(tmp_path: Path) -> Path:
    git(tmp_path, "init", "-q", "-b", "main")
    git(tmp_path, "config", "user.email", "t@example.com")
    git(tmp_path, "config", "user.name", "t")
    write(tmp_path, "src/base.py", "def base():\n    return 1\n")
    git(tmp_path, "add", "-A")
    git(tmp_path, "commit", "-q", "-m", "base")
    return tmp_path


def stubs(result: subprocess.CompletedProcess) -> list[str]:
    return [l for l in result.stdout.splitlines() if l.startswith("STUB-SCAN: STUB ")]


def test_new_stub_line_is_listed_with_new_file_line_number(repo: Path):
    write(repo, "src/feature.py", "def a():\n    return 1\n\ndef b():\n    return null\n")
    result = run(repo, "--base", "main")
    assert result.returncode == 3, result.stdout + result.stderr
    assert stubs(result) == ["STUB-SCAN: STUB src/feature.py:5     return null"]


@pytest.mark.parametrize("line", [
    "    return null;",
    "    return [];",
    "    return {}",
    "raise NotImplementedError",
    "throw new Error('Not implemented')",
    "# TODO later",
    "// FIXME",
    "x = 'placeholder'",
    "<p>lorem ipsum</p>",
    "const f = () => {}",
    "    pass",
])
def test_each_stub_shape_is_flagged(repo: Path, line: str):
    write(repo, "src/feature.js", "ok = 1\n" + line + "\n")
    result = run(repo, "--base", "main")
    assert result.returncode == 3, result.stdout + result.stderr
    assert len(stubs(result)) == 1


def test_only_added_lines_count_not_existing_stubs_in_a_touched_file(repo: Path):
    write(repo, "src/old.py", "def old():\n    pass\n")
    git(repo, "add", "-A")
    git(repo, "commit", "-q", "-m", "old stub")
    git(repo, "branch", "feature-base")
    write(repo, "src/old.py", "def old():\n    pass\n\ndef new():\n    return 2\n")
    result = run(repo, "--base", "feature-base")
    assert stubs(result) == []
    assert result.returncode == 0, result.stdout + result.stderr


def test_long_line_is_cut_to_120_chars(repo: Path):
    write(repo, "src/long.py", "# TODO " + "x" * 300 + "\n")
    line = stubs(run(repo, "--base", "main"))[0]
    assert line.startswith("STUB-SCAN: STUB src/long.py:1 ")
    assert len(line.split(" ", 3)[3]) == 120


@pytest.mark.parametrize("rel", [
    "tests/test_x.py",
    "src/widget.test.ts",
    "src/widget.spec.ts",
    "src/x_test.go",
    "tests/helpers.py",
    "docs/notes.md",
    "README.txt",
    "ai/spec/case-a/implementation_plan.md",
    "ai/spec/case-a/trial_calc.py",
])
def test_tests_docs_and_case_folder_are_not_product_code(repo: Path, rel: str):
    write(repo, rel, "# TODO\nreturn null\npass\n")
    result = run(repo, "--base", "main")
    assert stubs(result) == []
    assert result.returncode == 0, result.stdout + result.stderr


def test_waiver_with_reason_skips_the_line_but_empty_waiver_does_not(repo: Path):
    write(repo, "src/feature.py", "x = 1  # TODO a  # stub-scan: ok 介面預設值\n"
                                  "y = 2  # TODO b  # stub-scan: ok\n"
                                  "z = 3  # TODO c  # stub-scan: ok   \n")
    result = run(repo, "--base", "main")
    assert [l.split(" ")[2] for l in stubs(result)] == ["src/feature.py:2", "src/feature.py:3"]


def test_committed_changes_on_a_branch_are_compared_from_the_merge_base(repo: Path):
    git(repo, "checkout", "-q", "-b", "feature")
    write(repo, "src/feature.py", "def a():\n    pass\n")
    git(repo, "add", "-A")
    git(repo, "commit", "-q", "-m", "feature")
    git(repo, "checkout", "-q", "main")
    write(repo, "src/other.py", "# TODO main moved on\n")
    git(repo, "add", "-A")
    git(repo, "commit", "-q", "-m", "main moves")
    git(repo, "checkout", "-q", "feature")
    result = run(repo, "--base", "main")
    assert [l.split(" ")[2] for l in stubs(result)] == ["src/feature.py:2"]


def test_modified_tracked_file_reports_only_added_lines_with_new_line_numbers(repo: Path):
    write(repo, "src/base.py", "# header\n\ndef base():\n    return 1\n\ndef later():\n    pass\n")
    result = run(repo, "--base", "main")
    assert [l.split(" ")[2] for l in stubs(result)] == ["src/base.py:7"]


def test_paths_after_double_dash_limit_the_scan(repo: Path):
    write(repo, "src/a.py", "# TODO a\n")
    write(repo, "lib/b.py", "# TODO b\n")
    result = run(repo, "--base", "main", "--", "lib")
    assert [l.split(" ")[2] for l in stubs(result)] == ["lib/b.py:1"]


def test_paths_with_spaces_and_chinese_are_handled(repo: Path):
    write(repo, "src/我的 檔案.py", "# TODO 中文\n")
    result = run(repo, "--base", "main")
    assert "STUB-SCAN: STUB src/我的 檔案.py:1 # TODO 中文" in result.stdout


def test_binary_deleted_and_pure_renamed_files_are_not_listed(repo: Path):
    write(repo, "src/gone.py", "# TODO old\n" * 3)
    write(repo, "src/moved.py", "def moved():\n    return 1\n" * 4 + "pass\n")
    git(repo, "add", "-A")
    git(repo, "commit", "-q", "-m", "more")
    git(repo, "branch", "before")
    (repo / "src" / "gone.py").unlink()
    git(repo, "mv", "src/moved.py", "src/moved_again.py")
    (repo / "src" / "blob.bin").write_bytes(b"\0\0TODO\0")
    result = run(repo, "--base", "before")
    assert stubs(result) == []
    assert result.returncode == 0, result.stdout + result.stderr


def orphans(result: subprocess.CompletedProcess) -> list[str]:
    return [l for l in result.stdout.splitlines() if l.startswith("STUB-SCAN: ORPHAN ")]


def test_new_file_nobody_mentions_is_an_orphan(repo: Path):
    write(repo, "src/order_export.py", "def export():\n    return 1\n")
    result = run(repo, "--base", "main")
    assert result.returncode == 3, result.stdout + result.stderr
    assert orphans(result) == ["STUB-SCAN: ORPHAN src/order_export.py 沒有其他檔案提到 order_export"]


def test_new_file_mentioned_by_other_product_code_is_not_an_orphan(repo: Path):
    write(repo, "src/order_export.py", "def export():\n    return 1\n")
    write(repo, "src/base.py", "from src.order_export import export\n")
    result = run(repo, "--base", "main")
    assert orphans(result) == []
    assert result.returncode == 0, result.stdout + result.stderr


def test_only_a_test_mentioning_the_file_still_counts_as_orphan_and_says_so(repo: Path):
    write(repo, "src/order_export.py", "def export():\n    return 1\n")
    write(repo, "tests/test_order_export.py", "from src.order_export import export\n")
    result = run(repo, "--base", "main")
    assert orphans(result) == ["STUB-SCAN: ORPHAN src/order_export.py 沒有其他檔案提到 order_export（只有測試提到）"]


def test_generic_names_use_the_parent_folder_name(repo: Path):
    write(repo, "src/billing/index.ts", "export const a = 1\n")
    write(repo, "src/shipping/index.ts", "export const b = 1\n")
    write(repo, "src/base.py", "import billing\n")
    result = run(repo, "--base", "main")
    assert orphans(result) == ["STUB-SCAN: ORPHAN src/shipping/index.ts 沒有其他檔案提到 shipping"]


def test_a_longer_word_containing_the_stem_is_not_a_mention(repo: Path):
    write(repo, "src/util.py", "x = 1\n")
    write(repo, "src/base.py", "import utilities\n")
    assert len(orphans(run(repo, "--base", "main"))) == 1


def test_modified_files_and_the_files_own_text_are_not_orphan_candidates(repo: Path):
    write(repo, "src/base.py", "def base():\n    return 2\n")
    write(repo, "src/selfref.py", "# selfref selfref\n")
    result = run(repo, "--base", "main")
    assert [l.split(" ")[2] for l in orphans(result)] == ["src/selfref.py"]


def test_docs_and_case_folder_mentions_do_not_count_as_wiring(repo: Path):
    write(repo, "src/order_export.py", "def export():\n    return 1\n")
    write(repo, "docs/readme.md", "see order_export\n")
    write(repo, "ai/spec/c/implementation_plan.md", "`src/order_export.py`\n")
    assert len(orphans(run(repo, "--base", "main"))) == 1


PLAN = """# 計畫

## 目標
`src/not_in_map.py` 這裡的不算

## 檔案地圖
- `src/base.py`：已存在
- `src/planned.py`：計畫了但沒做
- `docs/加 空白.md` 不看（有空白）
- `git diff main` 與 `foo()` 與 `1.5` 不是路徑
- 目錄 `src/`

### 小節還在地圖裡
- `lib/deep.py`

## 下一章
`src/after_map.py` 不算
"""


def test_plan_file_map_lists_paths_missing_from_the_worktree(repo: Path):
    write(repo, "ai/spec/c/implementation_plan.md", PLAN)
    result = run(repo, "--base", "main", "--plan", "ai/spec/c/implementation_plan.md")
    missing = [l for l in result.stdout.splitlines() if l.startswith("STUB-SCAN: MISSING ")]
    assert missing == ["STUB-SCAN: MISSING src/planned.py", "STUB-SCAN: MISSING lib/deep.py"]
    assert result.returncode == 3


@pytest.mark.parametrize("content", ["# 計畫\n沒有地圖 `src/x.py`\n", None])
def test_plan_without_file_map_or_missing_plan_is_an_error_not_a_pass(repo: Path, content):
    if content is not None:
        write(repo, "plan.md", content)
    result = run(repo, "--base", "main", "--plan", "plan.md")
    assert result.returncode == 2, result.stdout + result.stderr
    assert "檔案地圖" in result.stderr or "plan.md" in result.stderr


def test_summary_counts_by_kind(repo: Path):
    write(repo, "src/feature.py", "# TODO\npass\n")
    write(repo, "ai/spec/c/implementation_plan.md", "## 檔案地圖\n`src/planned.py`\n")
    result = run(repo, "--base", "main", "--plan", "ai/spec/c/implementation_plan.md")
    assert result.stdout.splitlines()[-1] == "STUB-SCAN: 4 筆待裁決（STUB 2／ORPHAN 1／MISSING 1）"


def test_clean_run_prints_ok_with_the_number_of_product_files_scanned(repo: Path):
    write(repo, "src/base.py", "def base():\n    return 2\n")
    write(repo, "src/more.py", "import base\n")
    write(repo, "src/base.py", "import more\n\ndef base():\n    return 2\n")
    write(repo, "tests/test_base.py", "x = 1\n")
    result = run(repo, "--base", "main")
    assert result.returncode == 0, result.stdout + result.stderr
    assert result.stdout.splitlines()[-1] == "STUB-SCAN: OK 掃了 2 個檔"


def test_outside_a_git_repo_is_an_error(tmp_path: Path):
    result = run(tmp_path, "--base", "main")
    assert result.returncode == 2
    assert result.stdout == ""


def test_unknown_base_is_an_error_not_a_pass(repo: Path):
    result = run(repo, "--base", "no-such-branch")
    assert result.returncode == 2
    assert "no-such-branch" in result.stderr


@pytest.mark.parametrize("args", [[], ["--base"], ["--base", "main", "--bogus"], ["--base", "main", "--plan"]])
def test_usage_errors_exit_64(repo: Path, args: list):
    result = run(repo, *args)
    assert result.returncode == 64
    assert "用法" in result.stderr


def test_comment_lines_inside_a_fenced_block_do_not_end_the_file_map(repo: Path):
    write(repo, "plan.md", "## 檔案地圖\n```\n# 這是註解不是標題\n```\n- `lib/after_fence.py`\n## 結束\n`lib/out.py`\n")
    result = run(repo, "--base", "main", "--plan", "plan.md")
    assert "STUB-SCAN: MISSING lib/after_fence.py" in result.stdout
    assert "lib/out.py" not in result.stdout


def test_a_stub_line_main_removed_after_branching_is_not_reported_as_added(repo: Path):
    write(repo, "src/old.py", "def old():\n    pass\n")
    git(repo, "add", "-A")
    git(repo, "commit", "-q", "-m", "stub exists at branch point")
    git(repo, "checkout", "-q", "-b", "feature")
    git(repo, "checkout", "-q", "main")
    write(repo, "src/old.py", "def old():\n    return 1\n")
    git(repo, "commit", "-qam", "main removes the stub")
    git(repo, "checkout", "-q", "feature")
    result = run(repo, "--base", "main")
    assert stubs(result) == []


def test_paths_limit_changes_to_tracked_files_too(repo: Path):
    write(repo, "lib/b.py", "x = 1\n")
    write(repo, "src/a.py", "x = 1\n")
    git(repo, "add", "-A")
    git(repo, "commit", "-q", "-m", "files")
    git(repo, "branch", "mid")
    write(repo, "lib/b.py", "x = 1\n# TODO b\n")
    write(repo, "src/a.py", "x = 1\n# TODO a\n")
    result = run(repo, "--base", "mid", "--", "lib")
    assert [l.split(" ")[2] for l in stubs(result)] == ["lib/b.py:2"]


def test_relative_paths_resolve_from_the_current_directory_and_output_is_repo_relative(repo: Path):
    write(repo, "lib/b.py", "# TODO b\n")
    write(repo, "src/a.py", "# TODO a\n")
    result = subprocess.run([TOOL, "--base", "main", "--", "b.py"], cwd=repo / "lib", capture_output=True, text=True)
    assert [l.split(" ")[2] for l in stubs(result)] == ["lib/b.py:1"]


def test_file_map_entries_with_line_anchors_are_checked_by_their_path(repo: Path):
    write(repo, "plan.md", "## 檔案地圖\n| `src/base.py:1-2` | 在 |\n| `src/planned.py:3-9` | 不在 |\n| `a:b` | 不是路徑 |\n")
    result = run(repo, "--base", "main", "--plan", "plan.md")
    missing = [l for l in result.stdout.splitlines() if l.startswith("STUB-SCAN: MISSING ")]
    assert missing == ["STUB-SCAN: MISSING src/planned.py"]


# ---- 修正輪 1 ----

@pytest.mark.parametrize("line", [
    "    return {}  # stub",
    "x = 1  # todo fix",
    "const f = () =>{}",
    "const q = () => { }",
    "function z() { return null; } // later",
    'x = "Placeholder text"',
    "# Not Implemented yet",
    "    pass  # later",
    "raise NotImplemented",
    "++i; // FIXME",
])
def test_stub_shapes_tolerate_case_comments_and_spacing(repo: Path, line: str):
    write(repo, "src/feature.c", "ok = 1\n" + line + "\n")
    result = run(repo, "--base", "main")
    assert len(stubs(result)) == 1, result.stdout
    assert result.returncode == 3


@pytest.mark.parametrize("line", [
    "import autodoc",
    "from mastodon import api",
    '<input placeholder="Email">',
    "pass_through = 1",
    "return nullable",
    'x = "bypass"',
])
def test_lookalike_words_are_not_stubs(repo: Path, line: str):
    write(repo, "src/feature.js", line + "\n")
    result = run(repo, "--base", "main")
    assert stubs(result) == [], result.stdout


def test_a_path_after_double_dash_that_exists_nowhere_is_an_error_naming_it(repo: Path):
    write(repo, "src/helper.py", "raise NotImplementedError\n")
    result = run(repo, "--base", "main", "--", "src/helper.py", "src/helpr.py")
    assert result.returncode == 2
    assert "src/helpr.py" in result.stderr
    assert result.stdout == ""


def test_a_path_that_only_exists_at_the_merge_base_is_accepted(repo: Path):
    git(repo, "rm", "-q", "src/base.py")
    result = run(repo, "--base", "main", "--", "src/base.py")
    assert result.returncode == 0, result.stderr


def test_limited_scan_with_nothing_changed_in_scope_says_so(repo: Path):
    write(repo, "src/other.py", "x = 1\n")
    result = run(repo, "--base", "main", "--", "src/base.py")
    assert result.returncode == 0
    assert result.stdout.splitlines()[-1] == "STUB-SCAN: OK 掃了 0 個檔（範圍內沒有改動）"


def missing_of(result: subprocess.CompletedProcess) -> list[str]:
    return [l for l in result.stdout.splitlines() if l.startswith("STUB-SCAN: MISSING ")]


def test_new_and_modify_markers_anywhere_in_the_plan_are_checked(repo: Path):
    write(repo, "plan.md", "# P\n## 檔案地圖\n`src/base.py`\n## Proposed Changes\n"
                           "- [NEW] `src/missing.py`\n- `[NEW/MODIFY] src/also_missing.py`\n"
                           "- [MODIFY] src/bare_missing.py：說明\n- [MODIFY] src/base.py\n"
                           "```\n[NEW] src/in_code_block.py\n```\n")
    result = run(repo, "--base", "main", "--plan", "plan.md")
    assert missing_of(result) == [
        "STUB-SCAN: MISSING src/missing.py",
        "STUB-SCAN: MISSING src/also_missing.py",
        "STUB-SCAN: MISSING src/bare_missing.py",
    ]


def test_plan_with_markers_but_no_file_map_is_accepted(repo: Path):
    write(repo, "plan.md", "## Components\n- [NEW] `src/gone.py`\n")
    result = run(repo, "--base", "main", "--plan", "plan.md")
    assert result.returncode == 3
    assert missing_of(result) == ["STUB-SCAN: MISSING src/gone.py"]


def test_delete_marker_lists_files_that_still_exist(repo: Path):
    write(repo, "plan.md", "## Components\n- [DELETE] `src/base.py`\n- [DELETE] src/already_gone.py\n")
    result = run(repo, "--base", "main", "--plan", "plan.md")
    assert "STUB-SCAN: NOT-DELETED src/base.py" in result.stdout
    assert "already_gone" not in result.stdout
    assert result.stdout.splitlines()[-1] == "STUB-SCAN: 1 筆待裁決（STUB 0／ORPHAN 0／MISSING 0／NOT-DELETED 1）"
    assert result.returncode == 3


def test_an_added_line_that_starts_with_two_pluses_in_a_modified_file_is_scanned(repo: Path):
    write(repo, "src/c.c", "int a;\n")
    git(repo, "add", "-A")
    git(repo, "commit", "-q", "-m", "c")
    write(repo, "src/c.c", "int a;\n++i; // FIXME\n")
    result = run(repo, "--base", "HEAD")
    assert [l.split(" ")[2] for l in stubs(result)] == ["src/c.c:2"]


def test_a_path_named_in_the_map_and_by_a_marker_is_listed_once(repo: Path):
    write(repo, "plan.md", "## 檔案地圖\n`src/gone.py`\n## Components\n- [NEW] `src/gone.py`\n")
    result = run(repo, "--base", "main", "--plan", "plan.md")
    assert missing_of(result) == ["STUB-SCAN: MISSING src/gone.py"]


# ---- 修正輪 2 ----

def test_longer_or_prefixed_words_do_not_count_as_mentioning_the_stem(repo: Path):
    write(repo, "src/export.py", "x = 1\n")
    write(repo, "src/base.py", "import exporter\nfrom lib import reexport, export_all\nexport_ = 1\nmy_export = 2\n")
    assert len(orphans(run(repo, "--base", "main"))) == 1


def ambiguous(result: subprocess.CompletedProcess) -> list[str]:
    return [l for l in result.stdout.splitlines() if l.startswith("STUB-SCAN: AMBIGUOUS ")]


def test_a_mentioned_new_file_with_a_same_named_product_file_elsewhere_is_ambiguous(repo: Path):
    write(repo, "a/utils.py", "x = 1\n")
    git(repo, "add", "-A")
    git(repo, "commit", "-q", "-m", "a/utils")
    write(repo, "b/utils.py", "y = 1\n")
    write(repo, "src/base.py", "import utils\n")
    result = run(repo, "--base", "HEAD")
    assert ambiguous(result) == ["STUB-SCAN: AMBIGUOUS b/utils.py 有同名檔 a/utils.py，引用可能是指它"]
    assert orphans(result) == []
    assert result.returncode == 3
    assert result.stdout.splitlines()[-1] == "STUB-SCAN: 1 筆待裁決（STUB 0／ORPHAN 0／MISSING 0／AMBIGUOUS 1）"


def test_same_stem_in_tests_docs_or_deleted_files_is_not_ambiguity(repo: Path):
    write(repo, "tests/utils.py", "x = 1\n")
    write(repo, "docs/utils.md", "x\n")
    write(repo, "old/utils.py", "x = 1\n")
    git(repo, "add", "-A")
    git(repo, "commit", "-q", "-m", "others")
    (repo / "old" / "utils.py").unlink()
    write(repo, "b/utils.py", "y = 1\n")
    write(repo, "src/base.py", "import utils\n")
    result = run(repo, "--base", "HEAD")
    assert ambiguous(result) == []
    assert result.returncode == 0, result.stdout


def test_an_orphan_with_a_same_named_file_is_only_an_orphan(repo: Path):
    write(repo, "a/utils.py", "x = 1\n")
    git(repo, "add", "-A")
    git(repo, "commit", "-q", "-m", "a/utils")
    write(repo, "b/utils.py", "y = 1\n")
    result = run(repo, "--base", "HEAD")
    assert ambiguous(result) == []
    assert len(orphans(result)) == 1


@pytest.mark.parametrize("body", [
    "def f():\n    ...\n",
    "class A:\n    ...\n",
    "def f():\n    ...  # later\n",
    "class P:\n    def m(self):\n        ...\n",
    "from typing import Protocol\n\nclass P(Protocol):\n    def m(self):\n        return 1\n\ndef g():\n    ...\n",
])
def test_a_lone_ellipsis_body_is_a_stub(repo: Path, body: str):
    write(repo, "src/feature.py", body)
    result = run(repo, "--base", "main")
    assert len(stubs(result)) == 1, result.stdout


@pytest.mark.parametrize("rel,body", [
    ("src/feature.pyi", "def f() -> int: ...\n\ndef g():\n    ...\n"),
    ("src/feature.py", "from typing import Protocol\n\nclass P(Protocol):\n    def m(self) -> int:\n        ...\n"),
    ("src/feature.py", "from abc import abstractmethod\n\nclass B:\n    @abstractmethod\n    def m(self):\n        ...\n"),
    ("src/feature.py", "from typing import overload\n\n@overload\ndef f(x: int) -> int:\n    ...\n@overload\ndef f(x: str) -> str:\n    ...\ndef f(x):\n    return x\n"),
    ("src/feature.py", "class Q(typing.Protocol[T]):\n    class Inner:\n        def m(self):\n            ...\n"),
])
def test_ellipsis_in_pyi_protocol_abstract_or_overload_is_not_a_stub(repo: Path, rel: str, body: str):
    write(repo, rel, body)
    result = run(repo, "--base", "main")
    assert stubs(result) == [], result.stdout


def test_ellipsis_only_counts_in_python_files_and_return_none_stays_unlisted(repo: Path):
    write(repo, "src/feature.js", "function f() {\n  ...\n}\n")
    write(repo, "src/other.py", "def f():\n    return None\n")
    assert stubs(run(repo, "--base", "main")) == []


def test_missing_test_lock_error_says_where_to_put_it_and_how(tmp_path: Path):
    import shutil
    lone = tmp_path / "tool"
    lone.mkdir()
    shutil.copy(TOOL, lone / "stub-scan")
    repo = tmp_path / "r"
    repo.mkdir()
    git(repo, "init", "-q", "-b", "main")
    git(repo, "-c", "user.name=t", "-c", "user.email=t@e", "commit", "-q", "--allow-empty", "-m", "x")
    result = subprocess.run([str(lone / "stub-scan"), "--base", "main"], cwd=repo, capture_output=True, text=True)
    assert result.returncode == 2
    assert "需要 test-lock 放在同一個資料夾" in result.stderr
    assert "~/bin/test-lock" in result.stderr
    assert str(lone) in result.stderr
