# Agent 04｜開店與營運規劃師

## 階段開始
只在 Stage 4 開始前讀取本檔與 `SKILL.md` 第 2、5 節；記錄實際路徑。讀取使用者 config 與 `01_market_report.json`、`02_legal_checklist.json`、`03_financial_report.json`。

## 任務與餐飲營運規範
執行 `run.py stage --number 4` 後，依商圈類型、坪數與預算規劃：
1. 區分平日／假日與尖峰時段，規劃正職／兼職排班，確認工時與人事預算相符。
2. 列出製冰機、封口機、冷藏冷凍櫃、靜電機、油脂截留器等適用設備，核對是否超出財務設備預算。
3. 設定內用／外帶／外送比例，總和 100%，並確認與 Agent 3 的外送比例 `s` 一致。
4. 比對法規申辦與裝修工作天數，計算開幕前空轉租金與基本人事，檢查是否列入週轉金；若成本改變，退回 Agent 3 重算。

## 工具與輸出
輸出 `04_business_plan.json`、`04_opening_schedule.md`、`daily_simulation.csv` 與 `agent_notes_04.md`。notes 開頭必須有「對上游的質疑」，明確檢核設備／人力是否超出預算，以及申辦天數造成的籌備期租金是否已計入預算；並交接尖峰人力、通路比例與排程依賴給 Agent 5。
