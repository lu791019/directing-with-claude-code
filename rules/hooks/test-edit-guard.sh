#!/bin/bash
# PreToolUse（matcher: Write|Edit|NotebookEdit）：子代理改測試檔一律記錄；派工單第一行是 TESTS=locked 時擋下。
# 測試：bash ~/.claude/hooks/tests/test-edit-guard.test.sh
# 用途：寫程式的代理不能為了轉綠去改測試（2026-10-26 依〈從怎麼測試到該怎麼測試〉補強）。
# 不擋：主 session（沒有 agent_type）、沒標 TESTS=locked 的子代理（紅燈輪要新增測試）。
# 已知漏洞：Bash 的 sed／重導向寫檔不經過這裡，複驗時仍要看 git diff。
LOG="${TEST_EDIT_GUARD_LOG:-$HOME/.claude/logs/test-edits.jsonl}"
input=$(cat)
agent_type=$(printf '%s' "$input" | jq -r '.agent_type // empty')
[ -n "$agent_type" ] || exit 0
path=$(printf '%s' "$input" | jq -r '.tool_input.file_path // .tool_input.notebook_path // empty')
base=$(basename "$path")
[ -n "$path" ] || exit 0
cwd=$(printf '%s' "$input" | jq -r '.cwd // empty')
# 判定只在 ~/bin/test-lock classify（exit 0＝測試檔、10＝不是；其他值＝不能用）；它不能用時退回下面的 bash 判定並出聲
is_test=""
if [ -x "$HOME/bin/test-lock" ]; then
  "$HOME/bin/test-lock" classify "$path" 2>/dev/null
  case $? in 0) is_test=true ;; 10) is_test=false ;; esac
fi
classifier=test-lock
rel_root=n/a
path_for_check="$path"
if [ -z "$is_test" ]; then
  rel_root=none
  classifier=fallback
  echo "test-edit-guard：~/bin/test-lock classify 不能用，改用 hook 內建的判定（可能和 test-lock 不一致）" >&2
  # 只看 repo 根（git 根，否則 cwd）以下的相對路徑，上層資料夾叫 Tests／spec 不能影響判定；拿不到根時維持整條路徑並標 rel_root=none
  probe=$(dirname "$path")
  while [ ! -d "$probe" ] && [ "$probe" != "/" ] && [ "$probe" != "." ]; do probe=$(dirname "$probe"); done
  if [ -d "$probe" ] && [ "$probe" != "." ]; then
    real_full="$(cd "$probe" && pwd -P)${path#"$probe"}"
    root=$(git -C "$probe" rev-parse --show-toplevel 2>/dev/null)
    if [ -z "$root" ] && [ -n "$cwd" ] && [ -d "$cwd" ]; then root="$cwd"; rel_root=cwd; else rel_root=git; fi
    if [ -d "$root" ]; then
      root=$(cd "$root" && pwd -P)
      case "$real_full" in "$root"/*) path_for_check="/${real_full#"$root"/}" ;; *) rel_root=none ;; esac
    else
      rel_root=none
    fi
  fi
  ai_dir=$(jq -r '.paths.caseRoot // empty' "$cwd/.claude/project.json" 2>/dev/null)
  in_case=false
  case "$path_for_check" in */ai/spec/*|*/ai_docs/spec/*|ai/spec/*|ai_docs/spec/*) in_case=true ;; esac
  [ -n "$ai_dir" ] && case "$path_for_check" in */"$ai_dir"/spec/*) in_case=true ;; esac
  case "$base" in
    test_*.py|*_test.py|*_test.go|*_test_skeleton.py|*.feature|conftest.py|*.test.*|*.spec.*|*_spec.*) is_test=true ;;
    *) is_test=false ;;
  esac
  if [ "$is_test" = false ] && [ "$in_case" = false ]; then
    lpath=$(printf '%s' "$path_for_check" | tr 'A-Z' 'a-z'); lbase=$(printf '%s' "$base" | tr 'A-Z' 'a-z')
    case "$lpath" in
      */tests/*|*/test/*|*/__tests__/*|*/e2e/*) is_test=true ;;
      */spec/*|*/specs/*) case "$lbase" in
          *.md|*.txt|*.html|openapi|swagger|asyncapi|openapi.*|swagger.*|asyncapi.*|*.openapi.yaml|*.openapi.yml|*.openapi.json|*.swagger.yaml|*.swagger.yml|*.swagger.json) ;;
          *) is_test=true ;;
        esac ;;
    esac
  fi
fi
agent_id=$(printf '%s' "$input" | jq -r '.agent_id // empty')
transcript=$(printf '%s' "$input" | jq -r '.transcript_path // empty')
sub="${transcript%.jsonl}/subagents/agent-${agent_id}.jsonl"
# 只認派工單「第一行」是 TESTS=locked；內文提到這個字（例如「本輪不標 TESTS=locked」）不算
lock_check=ok
if [ "$is_test" = false ] && [ "$classifier" = test-lock ]; then exit 0; fi
if [ ! -f "$sub" ]; then
  lock_check=missing  # 找不到子代理紀錄：放行但記下來，別讓靜默降級看起來像「沒鎖」
  echo "test-edit-guard：找不到子代理紀錄 $sub，無法判斷是否 TESTS=locked（放行並記錄）" >&2
fi
if head -1 "$sub" 2>/dev/null | jq -r '.message.content | if type=="string" then . else (map(.text? // "") | join("\n")) end' 2>/dev/null | head -1 | grep -q '^TESTS=locked'; then
  locked=true
else
  locked=false
fi
mkdir -p "$(dirname "$LOG")"
jq -nc --arg t "$(date -u +%FT%TZ)" --arg type "$agent_type" --arg a "$agent_id" --arg p "$path" \
  --arg tool "$(printf '%s' "$input" | jq -r '.tool_name')" --arg cwd "$cwd" \
  --argjson locked "$locked" --argjson blocked "$([ "$is_test" = true ] && echo "$locked" || echo false)" --arg check "$lock_check" --arg cl "$classifier" --arg rr "$rel_root" \
  '{time:$t,agent_type:$type,agent_id:$a,tool:$tool,path:$p,cwd:$cwd,locked:$locked,blocked:$blocked,lock_check:$check,classifier:$cl,rel_root:$rr}' >> "$LOG"
if [ "$is_test" = true ] && [ "$locked" = true ]; then
  echo "這一輪標了 TESTS=locked，不可修改測試檔 ${path}。測試若真的有錯，停下來在回報寫明哪一條、為什麼錯，由主線決定。" >&2
  exit 2
fi
exit 0
