#!/bin/bash
# test-edit-guard.sh 的情境測試。用法：bash hooks/tests/test-edit-guard.test.sh
# 用暫存 log，不寫進正式的 ~/.claude/logs/test-edits.jsonl
HOOK="${HOOK:-$(cd "$(dirname "$0")/.." && pwd)/test-edit-guard.sh}"
T=$(mktemp -d); trap 'rm -rf "$T"' EXIT
mkdir -p "$T/sess/subagents"
export TEST_EDIT_GUARD_LOG="$T/log.jsonl"
# hook 呼叫 $HOME/bin/test-lock：測試時指向 repo 內的副本，不依賴已安裝的版本
REPO_TOOL="$(cd "$(dirname "$0")/../.." && pwd)/bin/test-lock"
if [ -x "$REPO_TOOL" ]; then mkdir -p "$T/home/bin"; ln -s "$REPO_TOOL" "$T/home/bin/test-lock"; export HOME="$T/home"; fi
mk(){ jq -nc --arg c "$2" '{type:"user",message:{role:"user",content:$c}}' > "$T/sess/subagents/agent-$1.jsonl"; }
mk L $'TESTS=locked\n你的任務：修正輪'
mk U $'紅燈輪：寫測試'
mk M $'你的任務：紅燈輪。注意本輪不標 TESTS=locked，因為要新增測試'
J(){ printf '{"tool_name":"Edit","agent_type":"%s","agent_id":"%s","transcript_path":"%s/sess.jsonl","cwd":"/x","tool_input":{"file_path":"%s"}}' general "$1" "$T" "$2"; }
fail=0
case_(){ printf '%s' "$2" | bash "$HOOK" >/dev/null 2>"$T/err"; got=$?
  if [ "$got" = "$3" ]; then echo "PASS $1"; else echo "FAIL $1（exit=$got 期望 $3）"; fail=1; fi; }
case_ "主 session 改測試檔不擋" "$(printf '{"tool_name":"Edit","transcript_path":"%s/sess.jsonl","tool_input":{"file_path":"/r/tests/test_a.py"}}' "$T")" 0
case_ "locked 改 tests/ 擋" "$(J L /r/tests/test_a.py)" 2
case_ "locked 改 foo.spec.ts 擋" "$(J L /r/src/foo.spec.ts)" 2
case_ "locked 改 conftest.py 擋" "$(J L /r/conftest.py)" 2
case_ "locked 改實作檔不擋" "$(J L /r/src/app.py)" 0
case_ "未 locked 改測試不擋" "$(J U /r/tests/test_b.py)" 0
case_ "內文提到 TESTS=locked 但第一行不是＝不擋" "$(J M /r/tests/test_c.py)" 0
case_ "找不到子代理紀錄檔＝不擋但要記 missing" "$(J NOPE /r/tests/test_d.py)" 0
if jq -e 'select(.agent_id=="NOPE") | .lock_check=="missing"' "$TEST_EDIT_GUARD_LOG" >/dev/null 2>&1; then echo "PASS missing 有記進 log"; else echo "FAIL missing 沒記進 log"; fail=1; fi
# 案子資料夾（<caseRoot>/spec/<案名>/，預設 ai、ai_docs）裡的文件與試算腳本不是測試檔；裡面檔名像測試的仍算
case_ "locked 寫案子文件 ai/spec 不擋" "$(J L /r/ai/spec/case-a/sa/bug-analysis.md)" 0
case_ "locked 寫案子文件 ai_docs/spec 不擋" "$(J L /r/ai_docs/spec/case-a/walkthrough.md)" 0
case_ "locked 寫案子資料夾的試算腳本不擋" "$(J L /r/ai/spec/case-a/trial_calc.py)" 0
case_ "locked 寫案子資料夾裡檔名像測試的仍擋" "$(J L /r/ai/spec/case-a/test_probe.py)" 2
case_ "locked 改 spec/ 下的 rspec 檔仍擋" "$(J L /r/spec/models/user_spec.rb)" 2
case_ "locked 改 spec/ 下的輔助程式仍擋" "$(J L /r/spec/support/helpers.rb)" 2
case_ "locked 改 spec/ 下的說明文件不擋" "$(J L /r/spec/README.md)" 0
mkdir -p "$T/repo/.claude"; printf '{"paths":{"caseRoot":"docs_ai"}}' > "$T/repo/.claude/project.json"
JC(){ printf '{"tool_name":"Edit","agent_type":"general","agent_id":"%s","transcript_path":"%s/sess.jsonl","cwd":"%s/repo","tool_input":{"file_path":"%s"}}' "$1" "$T" "$T" "$2"; }
case_ "project.json 自訂的案子資料夾不擋" "$(JC L "$T/repo/docs_ai/spec/case-a/implementation_plan.md")" 0
before=$(wc -l < "$TEST_EDIT_GUARD_LOG")
case_ "未 locked 寫案子文件不擋" "$(J U /r/ai/spec/case-a/implementation_plan.md)" 0
after=$(wc -l < "$TEST_EDIT_GUARD_LOG")
if [ "$before" = "$after" ]; then echo "PASS 案子文件不記進測試編輯紀錄"; else echo "FAIL 案子文件被記成改測試檔"; fail=1; fi
# 案子資料夾裡的規格檔與測試骨架算測試
case_ "locked 改案子資料夾的 .feature 擋" "$(J L /r/ai/spec/case-a/sa/login.feature)" 2
case_ "locked 改案子資料夾的 _test_skeleton.py 擋" "$(J L /r/ai/spec/case-a/sa/login_test_skeleton.py)" 2
# 在真的 git repo 內，以 repo 根目錄算相對路徑（和 test-lock classify 一致）
TP=$(cd "$T" && pwd -P)
for d in ai/spec/proj spec/proj2 repo2; do mkdir -p "$TP/$d" && git init -q "$TP/$d"; done
case_ "repo 放在 ai/spec/ 底下：tests/ 仍擋" "$(J L "$TP/ai/spec/proj/tests/helpers.py")" 2
case_ "repo 放在 ai/spec/ 底下：實作檔不擋" "$(J L "$TP/ai/spec/proj/src/app.py")" 0
case_ "repo 放在 spec/ 底下：實作檔不擋" "$(J L "$TP/spec/proj2/src/app.py")" 0
# project.json 多段路徑，cwd 是 repo 的子目錄
mkdir -p "$TP/repo2/.claude" "$TP/repo2/src"; printf '{"paths":{"caseRoot":"docs/plan"}}' > "$TP/repo2/.claude/project.json"
JD(){ printf '{"tool_name":"Edit","agent_type":"general","agent_id":"%s","transcript_path":"%s/sess.jsonl","cwd":"%s","tool_input":{"file_path":"%s"}}' "$1" "$T" "$2" "$3"; }
case_ "project.json 多段路徑 + cwd 在子目錄不擋" "$(JD L "$TP/repo2/src" "$TP/repo2/docs/plan/spec/case-a/calc.py")" 0
# 判定工具：Python 3.9 環境、工具不存在、工具回傳怪值，都不能讓測試檔被放行
JT(){ printf '{"tool_name":"Edit","agent_type":"general","agent_id":"L","transcript_path":"%s/sess.jsonl","cwd":"/x","tool_input":{"file_path":"%s"}}' "$T" "$1"; }
JQ=$(dirname "$(command -v jq)")
got_h=$(JT /r/tests/test_a.py | PATH="/usr/bin:/bin:$JQ" bash "$HOOK" >/dev/null 2>&1; echo $?)
if [ "$got_h" = 2 ]; then echo "PASS 系統 python 在 PATH 前面仍擋測試檔"; else echo "FAIL 系統 python 在 PATH 前面仍擋測試檔（exit=$got_h 期望 2）"; fail=1; fi
mkdir -p "$T/fakehome"
: > "$TEST_EDIT_GUARD_LOG"
HOME="$T/fakehome" case_ "工具不存在：備援判定擋測試檔" "$(JT /r/tests/test_a.py)" 2
HOME="$T/fakehome" case_ "工具不存在：備援判定放行案子文件" "$(JT /r/ai/spec/case-a/implementation_plan.md)" 0
if [ "$(jq -s '[.[]|select(.classifier=="fallback")]|length' "$TEST_EDIT_GUARD_LOG")" = 2 ]; then echo "PASS 備援判定每次都留紀錄（含非測試檔）"; else echo "FAIL 備援判定沒有為兩次呼叫各留一筆 classifier=fallback"; fail=1; fi
mkdir -p "$T/fakehome2/bin"; printf '#!/bin/sh\nexit 1\n' > "$T/fakehome2/bin/test-lock"; chmod +x "$T/fakehome2/bin/test-lock"
HOME="$T/fakehome2" case_ "工具回傳 1：走備援仍擋測試檔" "$(JT /r/tests/test_a.py)" 2
exit $fail
