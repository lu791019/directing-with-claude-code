"""ac-trace 的測試：一律經子程序呼叫工具，只看 exit 碼與輸出。"""
from __future__ import annotations

import subprocess
import sys
from pathlib import Path

import pytest

TOOL = Path(__file__).resolve().parent.parent / "ac-trace"

PLAN = """# 計畫

## 驗收條件

- AC1 Given 有訂單 When 匯出 Then 回傳 CSV
- AC2 Given 無訂單 When 匯出 Then 只有表頭

### AC 追溯（每條 AC 都對到 task 與測試）

| AC | task 編號 | 測試名稱（含檔案） |
|----|-----------|--------------------|
| AC1 | T1-1 | `test_a` (tests/test_x.py) |
| AC2 | T1-2 | `test_b` (tests/test_x.py) |
"""

TASK = """# task

- [ ] T1-1 寫匯出（AC1）
- [x] T1-2 空區間（AC2）
"""

WALK = """# walkthrough

| AC | 結果 | 證據 |
|----|------|------|
| AC1 表頭 | ✅ | `test_a` 綠 |
| AC2 空區間 | ✅ | `test_b` 綠 |
"""


def run(tmp_path: Path, plan: str = PLAN, task: str = TASK, walk: str | None = None):
    p, t = tmp_path / "implementation_plan.md", tmp_path / "task.md"
    p.write_text(plan, encoding="utf-8")
    t.write_text(task, encoding="utf-8")
    cmd = [sys.executable, str(TOOL), "--plan", str(p), "--task", str(t)]
    if walk is not None:
        w = tmp_path / "walkthrough.md"
        w.write_text(walk, encoding="utf-8")
        cmd += ["--walkthrough", str(w)]
    r = subprocess.run(cmd, capture_output=True, text=True)
    return r.returncode, r.stdout, r.stderr


def lines(out: str) -> list[str]:
    return [ln for ln in out.splitlines() if ln.startswith("AC-TRACE:")]


def test_fixture_files_are_collected_and_written(tmp_path):
    assert "AC1" in PLAN and "AC2" in TASK and TOOL.name == "ac-trace"


def test_all_covered_exits_0_and_prints_ok_count(tmp_path):
    code, out, err = run(tmp_path)
    assert (code, lines(out)) == (0, ["AC-TRACE: OK 2 條 AC"]), (code, out, err)


def test_plan_without_any_ac_exits_2(tmp_path):
    code, out, err = run(tmp_path, plan="# 計畫\n\n沒有驗收條件\n")
    assert code == 2, (code, out, err)
    assert lines(out) == []


def test_plan_without_trace_table_exits_2(tmp_path):
    plan = PLAN.split("### AC 追溯")[0]
    code, out, err = run(tmp_path, plan=plan)
    assert code == 2, (code, out, err)


@pytest.mark.parametrize("empty", ["", " ", "-", "—", "TBD", "tbd", "待補"])
def test_empty_task_cell_in_trace_is_no_task(tmp_path, empty):
    plan = PLAN.replace("| AC2 | T1-2 |", "| AC2 | %s |" % empty)
    code, out, err = run(tmp_path, plan=plan)
    assert code == 3, (code, out, err)
    assert lines(out) == ["AC-TRACE: NO-TASK AC2 追溯表 task 欄是空的"]


@pytest.mark.parametrize("empty", ["", "-", "—", "TBD", "待補"])
def test_empty_test_cell_in_trace_is_no_test(tmp_path, empty):
    plan = PLAN.replace("| `test_b` (tests/test_x.py) |", "| %s |" % empty)
    code, out, err = run(tmp_path, plan=plan)
    assert code == 3, (code, out, err)
    assert lines(out) == ["AC-TRACE: NO-TEST AC2 追溯表測試欄是空的"]


def test_ac_without_trace_row_is_no_row(tmp_path):
    plan = PLAN.replace("| AC2 | T1-2 | `test_b` (tests/test_x.py) |\n", "")
    code, out, err = run(tmp_path, plan=plan)
    assert code == 3, (code, out, err)
    assert lines(out) == ["AC-TRACE: NO-ROW AC2 追溯表沒有這條 AC 的列"]


def test_trace_columns_found_by_header_not_position(tmp_path):
    plan = PLAN.replace("| AC | task 編號 | 測試名稱（含檔案） |", "| AC | 測試名稱 | task 編號 |").replace(
        "| AC2 | T1-2 | `test_b` (tests/test_x.py) |", "| AC2 | `test_b` | - |")
    code, out, err = run(tmp_path, plan=plan)
    assert code == 3, (code, out, err)
    assert lines(out) == ["AC-TRACE: NO-TASK AC2 追溯表 task 欄是空的"]


def test_ac_missing_from_task_checklist_is_not_in_tasks(tmp_path):
    code, out, err = run(tmp_path, task="- [ ] T1-1 寫匯出（AC1）\n")
    assert code == 3, (code, out, err)
    assert lines(out) == ["AC-TRACE: NOT-IN-TASKS AC2 task.md 沒有核取項目寫到這條 AC"]


def test_ac_mentioned_outside_checkbox_does_not_count(tmp_path):
    task = "# AC2 的說明\n\n- 備註 AC2\n- [ ] T1-1 寫匯出（AC1）\n"
    code, out, err = run(tmp_path, task=task)
    assert code == 3, (code, out, err)
    assert lines(out) == ["AC-TRACE: NOT-IN-TASKS AC2 task.md 沒有核取項目寫到這條 AC"]


@pytest.mark.parametrize("rng", ["AC1～AC2", "AC1-AC2", "AC1~2", "AC1 到 AC2", "AC1~AC2", "AC1－AC2"])
def test_range_in_task_is_reported_once_and_covers_nothing(tmp_path, rng):
    code, out, err = run(tmp_path, task="- [ ] T1-1 全部做完（%s）\n" % rng)
    assert code == 3, (code, out, err)
    got = lines(out)
    assert sum(1 for ln in got if ln.startswith("AC-TRACE: RANGE ")) == 1, got
    assert "AC-TRACE: NOT-IN-TASKS AC1 task.md 沒有核取項目寫到這條 AC" in got
    assert "AC-TRACE: NOT-IN-TASKS AC2 task.md 沒有核取項目寫到這條 AC" in got
    assert len(got) == 3, got


def test_undefined_ac_in_task_is_reported(tmp_path):
    code, out, err = run(tmp_path, task=TASK + "- [ ] T9 多的（AC7）\n")
    assert code == 3, (code, out, err)
    assert lines(out) == ["AC-TRACE: UNDEFINED AC7 task.md 出現 plan 沒定義的 AC"]


def test_undefined_ac_in_trace_table_is_reported(tmp_path):
    plan = PLAN + "| AC9 | T1-3 | `test_z` |\n"
    code, out, err = run(tmp_path, plan=plan)
    assert code == 3, (code, out, err)
    assert lines(out) == ["AC-TRACE: UNDEFINED AC9 plan 追溯表出現 plan 沒定義的 AC"]


def test_ac1_is_not_satisfied_by_ac10(tmp_path):
    plan = PLAN + "- AC10 Given x When y Then z\n"
    plan = plan.replace("| AC2 | T1-2 | `test_b` (tests/test_x.py) |\n", "| AC2 | T1-2 | `test_b` |\n| AC10 | T1-4 | `test_c` |\n")
    task = "- [ ] T1-2（AC2）\n- [ ] T1-4（AC10）\n"
    code, out, err = run(tmp_path, plan=plan, task=task)
    assert code == 3, (code, out, err)
    assert lines(out) == ["AC-TRACE: NOT-IN-TASKS AC1 task.md 沒有核取項目寫到這條 AC"]


def test_ac_inside_code_fence_is_not_a_definition(tmp_path):
    plan = PLAN + "\n```markdown\n- AC3 Given 範例 When 寫法 Then 不算定義\n```\n"
    code, out, err = run(tmp_path, plan=plan)
    assert (code, lines(out)) == (0, ["AC-TRACE: OK 2 條 AC"]), (code, out, err)


def test_ac_in_task_code_fence_does_not_count(tmp_path):
    task = "- [ ] T1-1（AC1）\n```\n- [ ] T1-2（AC2）\n```\n"
    code, out, err = run(tmp_path, task=task)
    assert code == 3, (code, out, err)
    assert lines(out) == ["AC-TRACE: NOT-IN-TASKS AC2 task.md 沒有核取項目寫到這條 AC"]


def _raw(*args):
    r = subprocess.run([sys.executable, str(TOOL), *args], capture_output=True, text=True)
    return r.returncode, r.stdout, r.stderr


def test_missing_file_exits_2_without_traceback(tmp_path):
    code, out, err = _raw("--plan", str(tmp_path / "no.md"), "--task", str(tmp_path / "no2.md"))
    assert code == 2, (code, out, err)
    assert "Traceback" not in err
    assert lines(out) == []


def test_directory_or_non_utf8_input_exits_2_not_1(tmp_path):
    bad = tmp_path / "bad.md"
    bad.write_bytes(b"\xff\xfe\x00bad")
    for plan in (tmp_path, bad):
        code, out, err = _raw("--plan", str(plan), "--task", str(bad))
        assert code == 2, (plan, code, out, err)
        assert "Traceback" not in err


def test_usage_error_exits_2(tmp_path):
    code, out, err = _raw()
    assert code == 2, (code, out, err)


def test_walkthrough_all_pass_is_ok(tmp_path):
    code, out, err = run(tmp_path, walk=WALK)
    assert (code, lines(out)) == (0, ["AC-TRACE: OK 2 條 AC"]), (code, out, err)


def test_walkthrough_missing_row_is_no_result(tmp_path):
    code, out, err = run(tmp_path, walk=WALK.replace("| AC2 空區間 | ✅ | `test_b` 綠 |\n", ""))
    assert code == 3, (code, out, err)
    assert lines(out) == ["AC-TRACE: NO-RESULT AC2 walkthrough 結果表沒有這條 AC 的列"]


def test_walkthrough_result_not_check_or_cross_is_no_result(tmp_path):
    code, out, err = run(tmp_path, walk=WALK.replace("| AC2 空區間 | ✅ |", "| AC2 空區間 | 待驗 |"))
    assert code == 3, (code, out, err)
    assert lines(out) == ["AC-TRACE: NO-RESULT AC2 walkthrough 結果欄不是 ✅ 或 ❌"]


@pytest.mark.parametrize("empty", ["", "-", "—", "TBD", "待補"])
def test_walkthrough_empty_evidence_is_no_evidence(tmp_path, empty):
    code, out, err = run(tmp_path, walk=WALK.replace("`test_a` 綠", empty))
    assert code == 3, (code, out, err)
    assert lines(out) == ["AC-TRACE: NO-EVIDENCE AC1 walkthrough 證據欄是空的"]


def test_walkthrough_failed_ac_is_listed(tmp_path):
    code, out, err = run(tmp_path, walk=WALK.replace("| AC2 空區間 | ✅ |", "| AC2 空區間 | ❌ |"))
    assert code == 3, (code, out, err)
    assert lines(out) == ["AC-TRACE: FAILED AC2 walkthrough 結果是 ❌"]


def test_walkthrough_without_result_table_exits_2(tmp_path):
    code, out, err = run(tmp_path, walk="# walkthrough\n\n沒有表\n")
    assert code == 2, (code, out, err)


OLD_CMD = "diff <(grep -oE 'AC[0-9]+' {p} | sort -u) <(grep -oE 'AC[0-9]+' {t} | sort -u)"


def _old_check_passes(tmp_path) -> bool:
    cmd = OLD_CMD.format(p=tmp_path / "implementation_plan.md", t=tmp_path / "task.md")
    return subprocess.run(["bash", "-c", cmd], capture_output=True).returncode == 0


def test_old_oneliner_escape_range_line_in_task_is_caught(tmp_path):
    task = "- [ ] T1-1 全部（AC1～AC2）\n"
    code, out, err = run(tmp_path, task=task)
    assert _old_check_passes(tmp_path), "fixture 必須是舊指令放行的案例"
    assert code == 3, (code, out, err)
    assert any(ln.startswith("AC-TRACE: RANGE ") for ln in lines(out))


def test_old_oneliner_escape_empty_trace_table_is_caught(tmp_path):
    plan = PLAN.replace("| AC1 | T1-1 | `test_a` (tests/test_x.py) |", "| AC1 |  |  |").replace(
        "| AC2 | T1-2 | `test_b` (tests/test_x.py) |", "| AC2 |  |  |")
    code, out, err = run(tmp_path, plan=plan)
    assert _old_check_passes(tmp_path), "fixture 必須是舊指令放行的案例"
    assert code == 3, (code, out, err)
    assert len(lines(out)) == 4, out


def test_trace_table_but_no_defined_ac_exits_2(tmp_path):
    plan = "# 計畫\n\n" + PLAN.split("### AC 追溯")[1].split("\n", 1)[1]
    code, out, err = run(tmp_path, plan=plan)
    assert code == 2, (code, out, err)
    assert lines(out) == []


PLACEHOLDERS = ["TODO", "todo", "N/A", "n/a", "NA", "待定", "待填", "無", "none", "None", "?", "？", "–",
                "（待補）", "(TBD)", "（TODO）", "[N/A]", "【待定】", " ( none ) "]


@pytest.mark.parametrize("ph", PLACEHOLDERS)
def test_placeholder_in_trace_task_cell_is_no_task(tmp_path, ph):
    plan = PLAN.replace("| AC2 | T1-2 |", "| AC2 | %s |" % ph)
    code, out, err = run(tmp_path, plan=plan)
    assert code == 3, (code, out, err)
    assert lines(out) == ["AC-TRACE: NO-TASK AC2 追溯表 task 欄是空的"]


@pytest.mark.parametrize("ph", PLACEHOLDERS)
def test_placeholder_in_trace_test_cell_is_no_test(tmp_path, ph):
    plan = PLAN.replace("| `test_b` (tests/test_x.py) |", "| %s |" % ph)
    code, out, err = run(tmp_path, plan=plan)
    assert code == 3, (code, out, err)
    assert lines(out) == ["AC-TRACE: NO-TEST AC2 追溯表測試欄是空的"]


@pytest.mark.parametrize("ph", PLACEHOLDERS)
def test_placeholder_in_walkthrough_evidence_is_no_evidence(tmp_path, ph):
    code, out, err = run(tmp_path, walk=WALK.replace("`test_a` 綠", ph))
    assert code == 3, (code, out, err)
    assert lines(out) == ["AC-TRACE: NO-EVIDENCE AC1 walkthrough 證據欄是空的"]


def test_real_content_that_merely_contains_placeholder_word_is_not_empty(tmp_path):
    plan = PLAN.replace("| AC2 | T1-2 |", "| AC2 | T1-2 無縫接軌 |").replace("`test_b` (tests/test_x.py)", "test_none_case")
    code, out, err = run(tmp_path, plan=plan)
    assert (code, lines(out)) == (0, ["AC-TRACE: OK 2 條 AC"]), (code, out, err)


def _plan3(line: str) -> str:
    return PLAN.replace("- AC2 Given", line + "\n- AC2 Given", 1).replace(
        "| AC2 | T1-2 |", "| AC2 | T1-2 |", 1)


@pytest.mark.parametrize("line", [
    "1. AC3 Given c When d Then e",
    "12) AC3 Given c",
    "* AC3 Given c",
    "+ AC3 Given c",
    "- **AC3** Given c",
    "- __AC3__ Given c",
    "- `AC3` Given c",
    "- [ ] AC3 Given c",
    "- [x] AC3 Given c",
    "### AC3 Given c",
    "## `AC3` Given c",
    "AC3 Given c",
    "   1. **AC3** Given c",
])
def test_other_definition_styles_count_as_defined(tmp_path, line):
    code, out, err = run(tmp_path, plan=_plan3(line))
    assert code == 3, (code, out, err)
    assert lines(out) == ["AC-TRACE: NO-ROW AC3 追溯表沒有這條 AC 的列", "AC-TRACE: NOT-IN-TASKS AC3 task.md 沒有核取項目寫到這條 AC"]


def test_ac_mid_sentence_or_in_table_is_not_a_definition(tmp_path):
    plan = PLAN.replace("- AC2 Given", "見 AC3 的說明\n- AC2 Given", 1)
    code, out, err = run(tmp_path, plan=plan)
    assert (code, lines(out)) == (0, ["AC-TRACE: OK 2 條 AC"]), (code, out, err)


def test_duplicate_definition_is_reported_once(tmp_path):
    plan = PLAN.replace("- AC2 Given", "- AC1 Given 重複定義\n- AC2 Given", 1)
    code, out, err = run(tmp_path, plan=plan)
    assert code == 3, (code, out, err)
    assert lines(out) == ["AC-TRACE: DUPLICATE AC1 plan 定義了 2 次"]


def test_walkthrough_later_row_with_cross_fails_the_ac(tmp_path):
    walk = WALK + "| AC1 | ❌ | 後來壞了 |\n"
    code, out, err = run(tmp_path, walk=walk)
    assert code == 3, (code, out, err)
    assert lines(out) == ["AC-TRACE: FAILED AC1 walkthrough 結果是 ❌"]


def test_walkthrough_second_table_is_also_read(tmp_path):
    walk = WALK + "\n### 第二輪\n\n| AC | 結果 | 證據 |\n|---|---|---|\n| AC2 | ❌ | 第二輪壞了 |\n"
    code, out, err = run(tmp_path, walk=walk)
    assert code == 3, (code, out, err)
    assert lines(out) == ["AC-TRACE: FAILED AC2 walkthrough 結果是 ❌"]


def test_walkthrough_extra_row_with_bad_result_is_no_result(tmp_path):
    walk = WALK + "| AC1 | 待驗 | 還沒跑 |\n"
    code, out, err = run(tmp_path, walk=walk)
    assert code == 3, (code, out, err)
    assert lines(out) == ["AC-TRACE: NO-RESULT AC1 walkthrough 結果欄不是 ✅ 或 ❌"]


def test_walkthrough_extra_row_with_empty_evidence_is_no_evidence(tmp_path):
    walk = WALK + "| AC1 | ✅ | - |\n"
    code, out, err = run(tmp_path, walk=walk)
    assert code == 3, (code, out, err)
    assert lines(out) == ["AC-TRACE: NO-EVIDENCE AC1 walkthrough 證據欄是空的"]


def test_walkthrough_ac_in_second_table_only_is_ok_when_pass(tmp_path):
    walk = WALK.replace("| AC2 空區間 | ✅ | `test_b` 綠 |\n", "") + "\n| AC | 結果 | 證據 |\n|---|---|---|\n| AC2 | ✅ | `test_b` |\n"
    code, out, err = run(tmp_path, walk=walk)
    assert (code, lines(out)) == (0, ["AC-TRACE: OK 2 條 AC"]), (code, out, err)


def test_walkthrough_unrelated_table_is_ignored(tmp_path):
    walk = WALK + "\n| 關卡 | 結果 |\n|---|---|\n| 發想 | 跳過 |\n"
    code, out, err = run(tmp_path, walk=walk)
    assert (code, lines(out)) == (0, ["AC-TRACE: OK 2 條 AC"]), (code, out, err)


@pytest.mark.parametrize("text", ["修 HVAC2 線路", "看 ac2 小寫", "XAC2", "9AC2"])
def test_ac_token_needs_a_word_boundary_and_uppercase(tmp_path, text):
    code, out, err = run(tmp_path, task="- [ ] T1-1（AC1）\n- [ ] %s\n" % text)
    assert code == 3, (code, out, err)
    assert lines(out) == ["AC-TRACE: NOT-IN-TASKS AC2 task.md 沒有核取項目寫到這條 AC"]


HDR = "| AC | task 編號 | 測試名稱（含檔案） |\n|----|-----------|--------------------|\n"


def test_second_row_of_same_ac_with_empty_task_is_reported_with_location(tmp_path):
    plan = PLAN + "| AC2 | TODO | `test_b2` |\n"
    code, out, err = run(tmp_path, plan=plan)
    assert code == 3, (code, out, err)
    assert lines(out) == ["AC-TRACE: NO-TASK AC2 追溯表 task 欄是空的（第 1 張表第 3 列）"]


def test_second_row_of_same_ac_with_empty_test_is_reported_with_location(tmp_path):
    plan = PLAN + "| AC1 | T1-9 | - |\n"
    code, out, err = run(tmp_path, plan=plan)
    assert code == 3, (code, out, err)
    assert lines(out) == ["AC-TRACE: NO-TEST AC1 追溯表測試欄是空的（第 1 張表第 3 列）"]


def test_two_filled_rows_for_same_ac_are_ok(tmp_path):
    plan = PLAN + "| AC2 | T1-9 | `test_b2` |\n"
    code, out, err = run(tmp_path, plan=plan)
    assert (code, lines(out)) == (0, ["AC-TRACE: OK 2 條 AC"]), (code, out, err)


def test_second_trace_table_is_also_read(tmp_path):
    plan = PLAN + "\n### 補充\n\n" + HDR + "| AC2 | - | `test_b3` |\n"
    code, out, err = run(tmp_path, plan=plan)
    assert code == 3, (code, out, err)
    assert lines(out) == ["AC-TRACE: NO-TASK AC2 追溯表 task 欄是空的（第 2 張表第 1 列）"]


def test_acs_split_across_two_trace_tables_are_ok(tmp_path):
    first, second = PLAN.split("| AC2 | T1-2 |")
    plan = first + "\n### 第二張\n\n" + HDR + "| AC2 | T1-2 |" + second
    code, out, err = run(tmp_path, plan=plan)
    assert (code, lines(out)) == (0, ["AC-TRACE: OK 2 條 AC"]), (code, out, err)


def test_ac_absent_from_every_trace_table_is_no_row(tmp_path):
    plan = PLAN.replace("| AC2 | T1-2 | `test_b` (tests/test_x.py) |\n", "") + "\n" + HDR + "| AC1 | T1-8 | `t` |\n"
    code, out, err = run(tmp_path, plan=plan)
    assert code == 3, (code, out, err)
    assert lines(out) == ["AC-TRACE: NO-ROW AC2 追溯表沒有這條 AC 的列"]


def test_one_cell_listing_several_acs_gives_each_a_row(tmp_path):
    plan = PLAN.replace("| AC1 | T1-1 |", "| AC1、AC2 | T1-1 |").replace("| AC2 | T1-2 | `test_b` (tests/test_x.py) |\n", "")
    code, out, err = run(tmp_path, plan=plan)
    assert (code, lines(out)) == (0, ["AC-TRACE: OK 2 條 AC"]), (code, out, err)


def test_one_cell_listing_several_acs_checks_each_against_the_row(tmp_path):
    plan = PLAN.replace("| AC1 | T1-1 | `test_a` (tests/test_x.py) |", "| AC1, AC2 | - | `test_a` |").replace(
        "| AC2 | T1-2 | `test_b` (tests/test_x.py) |\n", "")
    code, out, err = run(tmp_path, plan=plan)
    assert code == 3, (code, out, err)
    assert lines(out) == ["AC-TRACE: NO-TASK AC1 追溯表 task 欄是空的", "AC-TRACE: NO-TASK AC2 追溯表 task 欄是空的"]


@pytest.mark.parametrize("rng", ["AC1～AC2", "AC1-AC2", "AC1~2", "AC1 到 AC2"])
def test_range_in_trace_ac_cell_is_range_and_covers_nothing(tmp_path, rng):
    plan = PLAN.replace("| AC1 | T1-1 |", "| %s | T1-1 |" % rng).replace("| AC2 | T1-2 | `test_b` (tests/test_x.py) |\n", "")
    code, out, err = run(tmp_path, plan=plan)
    assert code == 3, (code, out, err)
    got = lines(out)
    assert [g for g in got if " RANGE " in g] == ["AC-TRACE: RANGE %s 追溯表用範圍寫法，不算對到任何一條，請逐條列出" % rng], got
    assert "AC-TRACE: NO-ROW AC1 追溯表沒有這條 AC 的列" in got and "AC-TRACE: NO-ROW AC2 追溯表沒有這條 AC 的列" in got
    assert len(got) == 3, got


def test_undefined_ac_in_multi_ac_cell_is_reported_once(tmp_path):
    plan = PLAN + "| AC8、AC9 | T1-9 | `t` |\n"
    code, out, err = run(tmp_path, plan=plan)
    assert code == 3, (code, out, err)
    assert lines(out) == ["AC-TRACE: UNDEFINED AC8 plan 追溯表出現 plan 沒定義的 AC", "AC-TRACE: UNDEFINED AC9 plan 追溯表出現 plan 沒定義的 AC"]


def test_single_row_ac_in_second_table_with_empty_cell_reports_location(tmp_path):
    first, second = PLAN.split("| AC2 | T1-2 |")
    plan = first + "\n### 第二張\n\n" + HDR + "| AC2 | - | `test_b` |\n"
    code, out, err = run(tmp_path, plan=plan)
    assert code == 3, (code, out, err)
    assert lines(out) == ["AC-TRACE: NO-TASK AC2 追溯表 task 欄是空的（第 2 張表第 1 列）"]


PLAN13 = """# 計畫

- AC1 Given a When b Then c
- AC3 Given d When e Then f

| AC | task 編號 | 測試名稱（含檔案） |
|----|-----------|--------------------|
| %s | T1 | `test_a` |
"""
TASK13 = "- [ ] T1（AC1）\n- [ ] T2（AC3）\n"
NOROW1 = ["AC-TRACE: NO-ROW AC1 追溯表沒有這條 AC 的列"]


@pytest.mark.parametrize("cell", [
    "AC3（AC1 的邊界）", "AC3(AC1 的邊界)", "AC3 (見 AC1)", "AC3，同 AC1 的做法", "AC3, 同 AC1 的做法",
    "AC3 同 AC1 的做法", "AC3 參考 AC1", "AC3：AC1 的補充",
])
def test_mention_of_another_ac_does_not_give_it_a_row(tmp_path, cell):
    code, out, err = run(tmp_path, plan=PLAN13 % cell, task=TASK13)
    assert code == 3, (code, out, err)
    assert lines(out) == NOROW1


@pytest.mark.parametrize("cell", [
    "AC1、AC3", "AC1，AC3", "AC1,AC3", "AC1, AC3", "AC1 AC3", "AC1/AC3", "AC1／AC3", "AC1與AC3", "AC1和AC3", "AC1及AC3",
    "AC1 與 AC3", "AC1、 AC3 邊界", "**AC1**、AC3",
])
def test_separator_listing_covers_each_ac(tmp_path, cell):
    code, out, err = run(tmp_path, plan=PLAN13 % cell, task=TASK13)
    assert (code, lines(out)) == (0, ["AC-TRACE: OK 2 條 AC"]), (code, out, err)


def test_walkthrough_mention_of_another_ac_does_not_give_it_a_row(tmp_path):
    walk = "| AC | 結果 | 證據 |\n|--|--|--|\n| AC3（AC1 的邊界） | ✅ | e |\n"
    plan = PLAN13 % "AC1、AC3"
    code, out, err = run(tmp_path, plan=plan, task=TASK13, walk=walk)
    assert code == 3, (code, out, err)
    assert lines(out) == ["AC-TRACE: NO-RESULT AC1 walkthrough 結果表沒有這條 AC 的列"]


def test_walkthrough_listing_cell_covers_each_ac(tmp_path):
    walk = "| AC | 結果 | 證據 |\n|--|--|--|\n| AC1、AC3 | ✅ | e |\n"
    code, out, err = run(tmp_path, plan=PLAN13 % "AC1、AC3", task=TASK13, walk=walk)
    assert (code, lines(out)) == (0, ["AC-TRACE: OK 2 條 AC"]), (code, out, err)


def test_walkthrough_listing_cell_with_cross_fails_each_ac(tmp_path):
    walk = "| AC | 結果 | 證據 |\n|--|--|--|\n| AC1、AC3 | ❌ | e |\n"
    code, out, err = run(tmp_path, plan=PLAN13 % "AC1、AC3", task=TASK13, walk=walk)
    assert code == 3, (code, out, err)
    assert lines(out) == ["AC-TRACE: FAILED AC1 walkthrough 結果是 ❌", "AC-TRACE: FAILED AC3 walkthrough 結果是 ❌"]


@pytest.mark.parametrize("text", ["AC1 - 3 次", "AC1 ~ 3 次", "AC1-3 times", "AC1－3次"])
def test_ac_followed_by_dash_number_and_words_is_not_a_range_in_task(tmp_path, text):
    code, out, err = run(tmp_path, task="- [ ] T1（%s）\n- [ ] T2（AC2）\n" % text)
    assert (code, lines(out)) == (0, ["AC-TRACE: OK 2 條 AC"]), (code, out, err)


def test_ac_followed_by_dash_number_and_words_is_not_a_range_in_trace(tmp_path):
    plan = PLAN.replace("| AC1 | T1-1 |", "| AC1 - 3 次 | T1-1 |")
    code, out, err = run(tmp_path, plan=plan)
    assert (code, lines(out)) == (0, ["AC-TRACE: OK 2 條 AC"]), (code, out, err)


@pytest.mark.parametrize("text", ["AC1-2", "AC1~2。", "AC1～2）", "AC1 - 2，其餘", "AC1-AC2 次"])
def test_pure_number_range_still_a_range_when_not_followed_by_words(tmp_path, text):
    code, out, err = run(tmp_path, task="- [ ] T1（%s）\n" % text)
    assert code == 3, (code, out, err)
    assert sum(1 for ln in lines(out) if " RANGE " in ln) == 1, out


@pytest.mark.parametrize("cell", ["AC1（見 AC9）、AC3", "AC1(見 AC9)、AC3", "（舊 AC9）AC1、AC3", "(舊 AC9) AC1、AC3"])
def test_bracketed_text_is_skipped_before_and_inside_a_listing(tmp_path, cell):
    code, out, err = run(tmp_path, plan=PLAN13 % cell, task=TASK13)
    assert (code, lines(out)) == (0, ["AC-TRACE: OK 2 條 AC"]), (code, out, err)


def test_cell_not_starting_with_an_ac_gives_no_row(tmp_path):
    code, out, err = run(tmp_path, plan=PLAN13 % "AC3" + "| 見 AC1 | T9 | `t` |\n", task=TASK13)
    assert code == 3, (code, out, err)
    assert lines(out) == NOROW1
