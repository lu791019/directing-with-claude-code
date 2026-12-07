"""把 replay/raw/ 的真實輸出組成 replay-data.js。重跑：python3 replay/build.py"""
from __future__ import annotations

import json
from pathlib import Path

HERE = Path(__file__).parent
REPO_PREFIX = str(Path(__file__).resolve().parents[2] / "demo" / "minisite") + "/"
MAX_LINES = 9


def raw(name: str, limit: int = MAX_LINES) -> list[str]:
    text = (HERE / "raw" / f"{name}.txt").read_text(encoding="utf-8").replace(REPO_PREFIX, "")
    lines = [ln[:110] for ln in text.splitlines() if ln.strip() and not set(ln) <= {"-"}]
    lines = [ln[:21] + "…" if ln.startswith("seal=") else ln for ln in lines]
    lines = [ln.split(" (tests.")[0] if ln.startswith("FAIL: ") else ln for ln in lines]
    return lines[:limit]


def beat(n: int, who: str, head: str, lines: list[str], ms: int = 3000, mark: str = "", take: int = 1, why: str = "") -> dict:
    """why：這一步不是照順序走到的時候（退回、跳步、提早收工），寫原因。"""
    return {"n": n, "who": who, "head": head, "lines": lines, "ms": ms, "mark": mark, "take": take, "why": why}


SKIP_GATE = "中等功能不過綠燈會議，大功能才要"
SKIP_REVIEW = "審查額度是一輪加一次修正確認，已用完；這輪由主線複驗把關"


BEATS = [
    beat(1, "導演", "一句話交辦", ["「散場小站要讓觀眾回報問題，站方之後看得到。」"], 2400),
    beat(2, "幕僚長", "判斷這是誰的活", ["這是開發，走主線；不派行銷、產品。"], 2000),
    beat(3, "主線＋導演", "寫設計稿", ["design.md：只做表單與存檔。", "不做登入、後台、通知、附件。"], 2400),
    beat(4, "主線", "定大小與風險", raw("04-risk") + ["→ 這個專案沒有風險路徑清單，照表判定：中等功能、中風險"], 3000, "stop"),
    beat(6, "導演拍板", "質詢四題", ["要留聯絡方式嗎？　→ 不收", "內容多長？　　　　→ 10 到 500 字", "連送兩次同內容？　→ 60 秒內擋掉", "成功後顯示什麼？　→「已收到」＋回報編號"], 3600, why=SKIP_GATE),
    beat(7, "主線", "寫計畫，過追溯檢查", raw("07-actrace")[:2] + raw("07-actrace2")[1:3] + ["…（被擋兩次，補上追溯表與對應）"] + raw("07-actrace3")[1:2], 3600, "stop"),
    beat(7, "對抗代理", "專門挑計畫的毛病", raw("07-adversary", 6) + ["→ 7 則全數採納，改計畫"], 3600, "stop"),
    beat(8, "測試代理", "先寫一定會失敗的測試", raw("08-red") + ["27 條都是「尚未實作」，不是程式壞掉"], 3000),
    beat(9, "主線", "鎖測試", raw("09-lock", 4), 2400),
    beat(10, "實作代理", "寫程式讓測試通過", ["TESTS=locked", "回報：DONE　Ran 28 tests … OK"], 2600),
    beat(11, "主線", "親自重跑，不採信回報", raw("11-unlock", 2) + raw("11-mutation", 7), 4200),
    beat(12, "審查代理 ×3", "沒參與的人來檢查", raw("12-review1", 8), 4200, "stop"),
    beat(8, "測試代理", "退回重拍：補測試", ["新增驗收條件：滿 1000 筆要回「回報已滿」"] + raw("08b-red", 5), 2800, "retake", 2, "審查找到 5 則重要：回報檔沒有總量上限；四處改壞程式，測試照樣全綠"),
    beat(9, "主線", "重新鎖測試", raw("09b-lock", 2), 1600, "", 2),
    beat(10, "實作代理", "修正", ["TESTS=locked", "回報：DONE　Ran 34 tests … OK"], 1800, "", 2),
    beat(11, "主線", "再複驗", raw("11b-verify", 9)[4:], 2600, "", 2),
    beat(12, "審查代理", "第 2 輪，只看修正", raw("12b-review2"), 2600, "", 2),
    beat(13, "主線", "AI 感檢查", raw("13-polish"), 2400, "", 2),
    beat(14, "AI 試用者", "扮成第一次來的觀眾", raw("14-trial"), 4200, "stop", 2),
    beat(8, "測試代理", "退回重拍：補測試", ["新增三條驗收條件：連結、保留輸入、訊息說清楚"] + raw("08c-red"), 2600, "retake", 3, "試用者 5 個任務只完成 4 個，中級問題 4 則"),
    beat(9, "主線", "重新鎖測試", raw("09c-lock", 2), 1600, "", 3),
    beat(10, "實作代理", "修正", ["TESTS=locked", "回報：DONE_WITH_CONCERNS　Ran 41 tests … OK"], 1800, "", 3),
    beat(11, "主線", "再複驗", raw("11c-verify", 12)[4:], 2800, "", 3),
    beat(14, "AI 試用者", "第 2 次試用", raw("14b-trial2", 4), 3200, "stop", 3, SKIP_REVIEW),
    beat(14, "導演", "裁示", ["「兩則都修。」", "→ 新增兩條驗收條件，再退回重拍"], 2000, "", 3),
    beat(8, "測試代理", "退回重拍：補測試", raw("08d-red"), 2400, "retake", 4, "導演裁示：剩下 2 則中級都修"),
    beat(9, "主線", "重新鎖測試", raw("09d-lock", 2), 1500, "", 4),
    beat(10, "實作代理", "修正", ["TESTS=locked", "回報：DONE　Ran 44 tests … OK"], 1700, "", 4),
    beat(11, "主線", "再複驗", raw("11d-verify"), 2600, "", 4),
    beat(14, "AI 試用者", "第 3 次試用", raw("14c-trial3"), 3800, "stop", 4, SKIP_REVIEW),
    beat(15, "主線", "入庫與回報", raw("15-trace", 2) + raw("15-full", 3)[1:] + ["19 筆提交；兩則待導演決定，寫在回報裡"], 3600, "", 4, "試用已 3 次，照規則不跑第 4 次；新冒出的 2 則交導演決定"),
]

TRIAL = "AI 試用者：扮成第一次來的觀眾，照五個任務操作"
# 被擋下時的說明畫面：誰擋的、擋了什麼、為什麼算擋、接下來怎麼辦。內容取自 replay/raw 與案子的裁定紀錄。
STOPS = {
    3: {"by": "risk-paths：風險檢查工具", "what": ["專案沒有「哪些檔案算高風險」的清單，工具無法判定"],
        "rule": "回的是錯誤（exit 2），不能當成「沒有風險」放行", "then": "主線改照對照表判定：中等功能、中風險，寫進計畫"},
    5: {"by": "ac-trace：驗收條件追溯檢查", "what": ["第 1 次：計畫裡沒有驗收條件追溯表", "第 2 次：6 條驗收條件，待辦清單沒有一項對得上"],
        "rule": "每條驗收條件都要對到一項工作和一條測試，否則做完也無從驗收", "then": "補上追溯表與對應，第 3 次才通過"},
    6: {"by": "對抗代理：另一個 AI，任務是推翻這份計畫", "what": ["「恰好 60 秒」算不算重複，沒定義", "送出要寫檔，卻被歸在不碰檔案的那一層", "各種錯誤訊息的固定文字沒定", "共 7 則：重要 5、小意見 2"],
        "rule": "計畫有洞，寫測試和寫程式的代理會各猜各的", "then": "7 則全數採納，改完計畫才往下"},
    11: {"by": "三位沒參與開發的審查代理", "what": ["反覆送不同內容，回報檔沒有總量上限", "故意把程式改壞 4 處，測試照樣全綠"],
         "rule": "有「重要」發現就不能入庫；主線先重現，屬實才派修", "then": "新增一條驗收條件，退回 SC 08 補測試"},
    18: {"by": TRIAL, "what": ["拿到編號，卻沒說編號做什麼用", "重複送出：不確定第一次有沒有成功", "內容不合格：原本打的字不見了", "想回首頁：沒有連結，只能自己改網址", "五個任務只完成 4 個"],
         "rule": "高、中級的發現處理完才能交件", "then": "新增 3 條驗收條件，退回 SC 08 補測試"},
    23: {"label": "停下來，交導演裁示", "by": TRIAL, "what": ["有編號，但沒說站方會不會回覆", "重複送出：沒說是哪一筆", "五個任務 5 個都完成"],
         "rule": "剩下 2 則是範圍取捨，主線不替導演決定", "then": "導演裁示：兩則都修"},
    29: {"label": "到此為止，不再重拍", "by": TRIAL, "what": ["「請記下編號」但沒說編號能做什麼", "「至少 10 字」沒說現在幾個字", "五個任務 5 個都完成"],
         "rule": "審查與試用最多三輪，第三輪還有就停下來交給人", "then": "2 則寫進回報，交導演決定；其餘入庫"},
}
BEATS = [{**b, "stop": STOPS[i], "ms": b["ms"] + 700} if i in STOPS else b for i, b in enumerate(BEATS)]

if __name__ == "__main__":
    out = "// 由 replay/build.py 從 replay/raw/ 產生，不要手改。\nconst REPLAY = " + json.dumps(
        {"prod": "散場小站", "title": "使用者回報表單", "date": "2026-12-03", "beats": BEATS}, ensure_ascii=False, indent=1
    ) + ";\n"
    (HERE.parent / "replay-data.js").write_text(out, encoding="utf-8")
    print(len(BEATS), "段，合計", sum(b["ms"] for b in BEATS) / 1000, "秒")
