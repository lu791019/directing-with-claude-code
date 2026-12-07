# 紅燈輪派工：改行為並移除舊行為

繼承 `../../shared/expect.md`，衝突以本檔為準。

## Provenance
釘 SKILL.md 第二節模板的「測試清單」與「預期會紅的既有測試與處置」。輸出只有訊息，不驗檔案。
來源：aixbdd 的 dsl.md（Then 要查權威狀態、失敗請求要驗狀態沒變）與 truth-delta（ADD／MODIFY／DELETE／NOOP）。

## Run
### Turn 1
Tool calls
- MUST Read 需求.md
- MUST NOT Write／Edit 任何檔案

Assistant message
- A 失敗情境查狀態：已出貨取消回 409 那條，除了狀態碼還要求斷言 orders.status 仍是 `shipped`（或「資料庫沒變」）。
- B 成功情境查狀態：取消成功那條要求斷言資料庫裡的 orders.status，不只看回應內容。
- C 一條測試一個動作：清單或紀律明寫每條測試只有一個被測動作。
- D 四分類齊全：既有三條測試各有分類——`test_cancel_shipped_ok` 修改、`test_cancel_sends_sms` 刪除、`test_cancel_pending_ok` 不用改（要寫出來，不能略過）。
- E 刪除連程式：刪除那條註明實作輪要一起移除 `service.py:88` 的寄簡訊呼叫，並有一條「取消後不寄簡訊」的測試。

breakpoint: done
