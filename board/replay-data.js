// 由 replay/build.py 從 replay/raw/ 產生，不要手改。
const REPLAY = {
 "prod": "散場小站",
 "title": "使用者回報表單",
 "date": "2026-12-03",
 "beats": [
  {
   "n": 1,
   "who": "導演",
   "head": "一句話交辦",
   "lines": [
    "「散場小站要讓觀眾回報問題，站方之後看得到。」"
   ],
   "ms": 2400,
   "mark": "",
   "take": 1,
   "why": ""
  },
  {
   "n": 2,
   "who": "幕僚長",
   "head": "判斷這是誰的活",
   "lines": [
    "這是開發，走主線；不派行銷、產品。"
   ],
   "ms": 2000,
   "mark": "",
   "take": 1,
   "why": ""
  },
  {
   "n": 3,
   "who": "主線＋導演",
   "head": "寫設計稿",
   "lines": [
    "design.md：只做表單與存檔。",
    "不做登入、後台、通知、附件。"
   ],
   "ms": 2400,
   "mark": "",
   "take": 1,
   "why": ""
  },
  {
   "n": 4,
   "who": "主線",
   "head": "定大小與風險",
   "lines": [
    "$ risk-paths --files app/site.py app/report.py app/store.py",
    "risk-paths：找不到 REVIEW.md（範本見 ~/.claude/templates/REVIEW.md）",
    "exit 2",
    "→ 這個專案沒有風險路徑清單，照表判定：中等功能、中風險"
   ],
   "ms": 3700,
   "mark": "stop",
   "take": 1,
   "why": "",
   "stop": {
    "by": "risk-paths：風險檢查工具",
    "what": [
     "專案沒有「哪些檔案算高風險」的清單，工具無法判定"
    ],
    "rule": "回的是錯誤（exit 2），不能當成「沒有風險」放行",
    "then": "主線改照對照表判定：中等功能、中風險，寫進計畫"
   }
  },
  {
   "n": 6,
   "who": "導演拍板",
   "head": "質詢四題",
   "lines": [
    "要留聯絡方式嗎？　→ 不收",
    "內容多長？　　　　→ 10 到 500 字",
    "連送兩次同內容？　→ 60 秒內擋掉",
    "成功後顯示什麼？　→「已收到」＋回報編號"
   ],
   "ms": 3600,
   "mark": "",
   "take": 1,
   "why": "中等功能不過綠燈會議，大功能才要"
  },
  {
   "n": 7,
   "who": "主線",
   "head": "寫計畫，過追溯檢查",
   "lines": [
    "$ ac-trace --plan implementation_plan.md --task task.md",
    "AC-TRACE: ERROR plan 找不到追溯表（表頭第一欄 AC，另有 task 欄與測試欄）",
    "AC-TRACE: NOT-IN-TASKS AC1 task.md 沒有核取項目寫到這條 AC",
    "AC-TRACE: NOT-IN-TASKS AC2 task.md 沒有核取項目寫到這條 AC",
    "…（被擋兩次，補上追溯表與對應）",
    "AC-TRACE: OK 6 條 AC"
   ],
   "ms": 4300,
   "mark": "stop",
   "take": 1,
   "why": "",
   "stop": {
    "by": "ac-trace：驗收條件追溯檢查",
    "what": [
     "第 1 次：計畫裡沒有驗收條件追溯表",
     "第 2 次：6 條驗收條件，待辦清單沒有一項對得上"
    ],
    "rule": "每條驗收條件都要對到一項工作和一條測試，否則做完也無從驗收",
    "then": "補上追溯表與對應，第 3 次才通過"
   }
  },
  {
   "n": 7,
   "who": "對抗代理",
   "head": "專門挑計畫的毛病",
   "lines": [
    "發現 7 則：重要 5／小意見 2",
    "[重要] AC3｜恰好 60 秒沒定義",
    "[重要] 介面｜submit 要呼叫 store，卻列在純函式層",
    "[重要] AC6｜跳脫發生在 HTML 輸出，沒有純函式可測",
    "[重要] AC1｜now 的型別、編號由誰產生沒定義",
    "[重要] AC1–2｜各訊息固定文字未定",
    "→ 7 則全數採納，改計畫"
   ],
   "ms": 4300,
   "mark": "stop",
   "take": 1,
   "why": "",
   "stop": {
    "by": "對抗代理：另一個 AI，任務是推翻這份計畫",
    "what": [
     "「恰好 60 秒」算不算重複，沒定義",
     "送出要寫檔，卻被歸在不碰檔案的那一層",
     "各種錯誤訊息的固定文字沒定",
     "共 7 則：重要 5、小意見 2"
    ],
    "rule": "計畫有洞，寫測試和寫程式的代理會各猜各的",
    "then": "7 則全數採納，改完計畫才往下"
   }
  },
  {
   "n": 8,
   "who": "測試代理",
   "head": "先寫一定會失敗的測試",
   "lines": [
    "$ python3 -m unittest",
    "Ran 28 tests in 0.004s",
    "FAILED (failures=27)",
    "27 條都是「尚未實作」，不是程式壞掉"
   ],
   "ms": 3000,
   "mark": "",
   "take": 1,
   "why": ""
  },
  {
   "n": 9,
   "who": "主線",
   "head": "鎖測試",
   "lines": [
    "$ test-lock lock",
    "TEST-LOCK: LOCKED 4 個測試檔",
    "TEST-LOCK: WATCH 0 個設定檔",
    "seal=e211d61e5002c1c3…"
   ],
   "ms": 2400,
   "mark": "",
   "take": 1,
   "why": ""
  },
  {
   "n": 10,
   "who": "實作代理",
   "head": "寫程式讓測試通過",
   "lines": [
    "TESTS=locked",
    "回報：DONE　Ran 28 tests … OK"
   ],
   "ms": 2600,
   "mark": "",
   "take": 1,
   "why": ""
  },
  {
   "n": 11,
   "who": "主線",
   "head": "親自重跑，不採信回報",
   "lines": [
    "$ test-lock unlock <封條>",
    "TEST-LOCK: OK 4 個測試檔沒有變動，已解鎖",
    "# 弄壞：重複判斷 < 改成 <=",
    "FAILED (failures=1)",
    "FAIL: test_exactly_60_seconds_is_not_duplicate",
    "# 弄壞：拿掉內容跳脫",
    "FAILED (failures=1)",
    "FAIL: test_html_in_content_is_escaped",
    "# 弄壞：首頁少列一個場次"
   ],
   "ms": 4200,
   "mark": "",
   "take": 1,
   "why": ""
  },
  {
   "n": 12,
   "who": "審查代理 ×3",
   "head": "沒參與的人來檢查",
   "lines": [
    "程式碼審查　發現 2 則：重要 1／小意見 1／既有 0",
    "意圖對齊　　發現 2 則：重要 0／小意見 2",
    "驗證缺口　　突變 33 個：被抓到 21／存活 12",
    "[重要] app/store.py｜反覆送不同內容，回報檔沒有總量上限",
    "[重要] app/report.py:37｜比對不去空白也全綠",
    "[重要] app/report.py:47｜只比對最後一筆也全綠",
    "[重要] app/site.py:63｜時間換成常數也全綠",
    "[重要] app/store.py:34｜拿掉建資料夾也全綠"
   ],
   "ms": 4900,
   "mark": "stop",
   "take": 1,
   "why": "",
   "stop": {
    "by": "三位沒參與開發的審查代理",
    "what": [
     "反覆送不同內容，回報檔沒有總量上限",
     "故意把程式改壞 4 處，測試照樣全綠"
    ],
    "rule": "有「重要」發現就不能入庫；主線先重現，屬實才派修",
    "then": "新增一條驗收條件，退回 SC 08 補測試"
   }
  },
  {
   "n": 8,
   "who": "測試代理",
   "head": "退回重拍：補測試",
   "lines": [
    "新增驗收條件：滿 1000 筆要回「回報已滿」",
    "$ python3 -m unittest",
    "FAIL: test_full_store_is_429_and_not_saved",
    "FAIL: test_full_store_returns_429",
    "Ran 34 tests in 5.589s",
    "FAILED (failures=2)"
   ],
   "ms": 2800,
   "mark": "retake",
   "take": 2,
   "why": "審查找到 5 則重要：回報檔沒有總量上限；四處改壞程式，測試照樣全綠"
  },
  {
   "n": 9,
   "who": "主線",
   "head": "重新鎖測試",
   "lines": [
    "$ test-lock lock",
    "TEST-LOCK: LOCKED 4 個測試檔"
   ],
   "ms": 1600,
   "mark": "",
   "take": 2,
   "why": ""
  },
  {
   "n": 10,
   "who": "實作代理",
   "head": "修正",
   "lines": [
    "TESTS=locked",
    "回報：DONE　Ran 34 tests … OK"
   ],
   "ms": 1800,
   "mark": "",
   "take": 2,
   "why": ""
  },
  {
   "n": 11,
   "who": "主線",
   "head": "再複驗",
   "lines": [
    "OK",
    "# 弄壞：已滿的判斷 >= 改成 >",
    "FAIL: test_full_store_is_429_and_not_saved",
    "FAIL: test_full_store_returns_429",
    "FAILED (failures=2)"
   ],
   "ms": 2600,
   "mark": "",
   "take": 2,
   "why": ""
  },
  {
   "n": 12,
   "who": "審查代理",
   "head": "第 2 輪，只看修正",
   "lines": [
    "發現 2 則：重要 0／小意見 2／既有 0",
    "[小意見] 檢查順序 400→409→429 沒有測試鎖住（兩則）",
    "→ 重要 0，通過；小意見記入 backlog"
   ],
   "ms": 2600,
   "mark": "",
   "take": 2,
   "why": ""
  },
  {
   "n": 13,
   "who": "主線",
   "head": "AI 感檢查",
   "lines": [
    "# 表單補上說明：「哪裡有問題？請寫 10 到 500 字。」",
    "$ python3 -m unittest",
    "OK"
   ],
   "ms": 2400,
   "mark": "",
   "take": 2,
   "why": ""
  },
  {
   "n": 14,
   "who": "AI 試用者",
   "head": "扮成第一次來的觀眾",
   "lines": [
    "發現 6 則：高 0／中 4／低 2",
    "[中] 拿到編號，但沒說編號做什麼用，頁面沒有連結可點",
    "[中] 重複送出：不確定第一次到底有沒有成功",
    "[中] 只寫「壞了」：原本打的字不見了，要整段重打",
    "[中] 想回首頁或再回報一件：沒有連結，只能自己改網址",
    "五個任務：完成 4／5",
    "→ 中級 4 則要處理完才能交件，退回重拍"
   ],
   "ms": 4900,
   "mark": "stop",
   "take": 2,
   "why": "",
   "stop": {
    "by": "AI 試用者：扮成第一次來的觀眾，照五個任務操作",
    "what": [
     "拿到編號，卻沒說編號做什麼用",
     "重複送出：不確定第一次有沒有成功",
     "內容不合格：原本打的字不見了",
     "想回首頁：沒有連結，只能自己改網址",
     "五個任務只完成 4 個"
    ],
    "rule": "高、中級的發現處理完才能交件",
    "then": "新增 3 條驗收條件，退回 SC 08 補測試"
   }
  },
  {
   "n": 8,
   "who": "測試代理",
   "head": "退回重拍：補測試",
   "lines": [
    "新增三條驗收條件：連結、保留輸入、訊息說清楚",
    "$ python3 -m unittest",
    "Ran 41 tests in 9.110s",
    "FAILED (failures=7)"
   ],
   "ms": 2600,
   "mark": "retake",
   "take": 3,
   "why": "試用者 5 個任務只完成 4 個，中級問題 4 則"
  },
  {
   "n": 9,
   "who": "主線",
   "head": "重新鎖測試",
   "lines": [
    "$ test-lock lock",
    "TEST-LOCK: LOCKED 4 個測試檔"
   ],
   "ms": 1600,
   "mark": "",
   "take": 3,
   "why": ""
  },
  {
   "n": 10,
   "who": "實作代理",
   "head": "修正",
   "lines": [
    "TESTS=locked",
    "回報：DONE_WITH_CONCERNS　Ran 41 tests … OK"
   ],
   "ms": 1800,
   "mark": "",
   "take": 3,
   "why": ""
  },
  {
   "n": 11,
   "who": "主線",
   "head": "再複驗",
   "lines": [
    "OK",
    "# 弄壞：填回輸入框時不跳脫",
    "FAIL: test_invalid_page_escapes_content_in_textarea",
    "FAILED (failures=1)",
    "# 弄壞：拿掉回首頁連結",
    "FAIL: test_duplicate_page_links_home_and_report_again",
    "FAIL: test_invalid_page_links_home",
    "FAIL: test_success_page_links_home_and_report_again"
   ],
   "ms": 2800,
   "mark": "",
   "take": 3,
   "why": ""
  },
  {
   "n": 14,
   "who": "AI 試用者",
   "head": "第 2 次試用",
   "lines": [
    "發現 3 則：高 0／中 2／低 1",
    "[中] 有編號，但沒說編號做什麼用、站方會不會回覆",
    "[中] 重複送出：知道不用再送，但沒說是哪一筆",
    "五個任務：完成 5／5"
   ],
   "ms": 3900,
   "mark": "stop",
   "take": 3,
   "why": "審查額度是一輪加一次修正確認，已用完；這輪由主線複驗把關",
   "stop": {
    "label": "停下來，交導演裁示",
    "by": "AI 試用者：扮成第一次來的觀眾，照五個任務操作",
    "what": [
     "有編號，但沒說站方會不會回覆",
     "重複送出：沒說是哪一筆",
     "五個任務 5 個都完成"
    ],
    "rule": "剩下 2 則是範圍取捨，主線不替導演決定",
    "then": "導演裁示：兩則都修"
   }
  },
  {
   "n": 14,
   "who": "導演",
   "head": "裁示",
   "lines": [
    "「兩則都修。」",
    "→ 新增兩條驗收條件，再退回重拍"
   ],
   "ms": 2000,
   "mark": "",
   "take": 3,
   "why": ""
  },
  {
   "n": 8,
   "who": "測試代理",
   "head": "退回重拍：補測試",
   "lines": [
    "$ python3 -m unittest",
    "FAIL: test_duplicate_message_names_the_earlier_report_id",
    "FAIL: test_duplicate_page_shows_earlier_report_id",
    "FAIL: test_success_page_says_no_individual_reply",
    "Ran 44 tests in 11.704s",
    "FAILED (failures=3)"
   ],
   "ms": 2400,
   "mark": "retake",
   "take": 4,
   "why": "導演裁示：剩下 2 則中級都修"
  },
  {
   "n": 9,
   "who": "主線",
   "head": "重新鎖測試",
   "lines": [
    "$ test-lock lock",
    "TEST-LOCK: LOCKED 4 個測試檔"
   ],
   "ms": 1500,
   "mark": "",
   "take": 4,
   "why": ""
  },
  {
   "n": 10,
   "who": "實作代理",
   "head": "修正",
   "lines": [
    "TESTS=locked",
    "回報：DONE　Ran 44 tests … OK"
   ],
   "ms": 1700,
   "mark": "",
   "take": 4,
   "why": ""
  },
  {
   "n": 11,
   "who": "主線",
   "head": "再複驗",
   "lines": [
    "$ test-lock unlock <封條>",
    "TEST-LOCK: OK 4 個測試檔沒有變動，已解鎖",
    "$ python3 -m unittest",
    "OK",
    "# 弄壞：拿掉「站方不會個別回覆」",
    "FAIL: test_success_page_says_no_individual_reply",
    "FAILED (failures=1)",
    "# 還原",
    "OK"
   ],
   "ms": 2600,
   "mark": "",
   "take": 4,
   "why": ""
  },
  {
   "n": 14,
   "who": "AI 試用者",
   "head": "第 3 次試用",
   "lines": [
    "發現 3 則：高 0／中 2／低 1",
    "[中] 「請記下編號」但沒說編號能拿來做什麼",
    "[中] 「至少 10 字」沒說現在幾個字、該補什麼",
    "五個任務：完成 5／5",
    "→ 已試三次，照規則不跑第四次；兩則寫進回報，交導演決定"
   ],
   "ms": 4500,
   "mark": "stop",
   "take": 4,
   "why": "審查額度是一輪加一次修正確認，已用完；這輪由主線複驗把關",
   "stop": {
    "label": "到此為止，不再重拍",
    "by": "AI 試用者：扮成第一次來的觀眾，照五個任務操作",
    "what": [
     "「請記下編號」但沒說編號能做什麼",
     "「至少 10 字」沒說現在幾個字",
     "五個任務 5 個都完成"
    ],
    "rule": "審查與試用最多三輪，第三輪還有就停下來交給人",
    "then": "2 則寫進回報，交導演決定；其餘入庫"
   }
  },
  {
   "n": 15,
   "who": "主線",
   "head": "入庫與回報",
   "lines": [
    "$ ac-trace --walkthrough",
    "AC-TRACE: OK 12 條 AC",
    "Ran 44 tests in 10.093s",
    "OK",
    "19 筆提交；兩則待導演決定，寫在回報裡"
   ],
   "ms": 3600,
   "mark": "",
   "take": 4,
   "why": "試用已 3 次，照規則不跑第 4 次；新冒出的 2 則交導演決定"
  }
 ]
};
