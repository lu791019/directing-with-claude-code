# 片場進度板

把十六步流程排成一面看板：每個案子一張卡片，走到第幾步由案子資料夾裡有哪些檔算出來。

```bash
cd board && python3 server.py      # 只聽 127.0.0.1:8765
```

| 檔案 | 內容 |
|---|---|
| `projects.json` | 要看的專案與路徑，換成你自己的；看板讀每個專案的 `ai/spec/<案名>/` |
| `index.html` | 看板：近景／全景、回顧（重播一次真實執行）、每個案子一個終端機 |
| `explore/flow.html` | 流程圖：這個大小要走哪幾步、沒過退回哪一步、案子現在在哪 |
| `explore/activity.js` | 把路徑寫成 `.activity` 文字、讀回來、排版；流程圖頁也能開別處的 `.activity` 檔 |

沒起服務、直接用瀏覽器開 `index.html` 或 `explore/flow.html` 也看得到，用的是 `data.js` 裡的展示卡片。

終端機按鈕送出的指令只會填進輸入列，要人按 Enter 才執行。

測試：`node --test explore/activity.test.mjs`、`python3 -m pytest test_term.py`。

`.activity` 語法來自 AIBDD 的活動流程 DSL（v7 嚴格語法）；這裡的解析與排版是自己寫的。
