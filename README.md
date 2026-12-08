# Traffic Agent Project

這是「AI 智慧交通號誌控制」期末專案的程式碼。研究目標是比較固定號誌、單一 Agent 與多 Agent 協調，在一般車流、尖峰、事故及高左轉情境下的差異。目前的 Agent 是會感知、決策、行動並接收回饋的規則式自主 Agent，不是 LLM，也尚未進行強化學習訓練。

目前同時提供不需安裝套件的快速原型，以及可透過 TraCI 控制的真實 SUMO 四路口模擬。兩者共用固定號誌、單一 Agent 與多 Agent 控制器介面。

## 目前完成

- 2 x 2 四路口簡化模擬器
- 固定號誌基準
- 單一 Agent 全域控制器
- 多 Agent 路口提案與協調器
- 一般、尖峰、事故、高左轉四種情境
- 等待時間、最大排隊、通過車輛數與切換次數統計
- CSV 實驗輸出與自動測試
- SUMO 1.28.0 的 2 x 2 號誌路網與八條雙向車流路線
- TraCI 控制迴圈、黃燈與全紅轉換、最短綠燈與事故降速情境
- 雙車道路網、左轉專用時相與左轉量偏高情境
- 雨天低速車種：降低最高車速、加減速能力並拉長安全車距
- 大型活動車流：第 45–240 秒將場館周邊指定路線到車率提高 2.6 倍
- 適合上台操作的 SUMO-GUI DEMO 與 MP4 錄製工具
- 不需額外 Web 框架的本機網站儀表板，按下執行後由後端實際呼叫 SUMO
- 網站可檢視本次 SUMO 的 Agent 感知、局部提案、協調覆寫、安全相位執行與結果回饋

## 快速開始

需要 Python 3.11 以上，不需要額外套件。

```powershell
python scripts/run_experiment.py --steps 180 --seeds 1 2 3
```

執行後會在 `results/summary.csv` 產生比較結果。

執行測試：

```powershell
python -m unittest discover -s tests -v
```

## SUMO 實驗

期末上台建議先啟動網站版 DEMO：

```powershell
python scripts/web_demo.py
```

在目前的 Windows 專案資料夾，也可以直接雙擊 `啟動網站DEMO.bat`，它會啟動伺服器並自動開啟瀏覽器。

接著用瀏覽器開啟 `http://127.0.0.1:8000`。網站可選擇三種控制器與六種路況，並顯示實際 SUMO 回傳的排隊、通行率、最大排隊、切換次數與最近 12 筆 Agent 決策紀錄。網頁道路動畫只是狀態示意，不代替 SUMO 結果。

安裝 [SUMO](https://sumo.dlr.de/docs/Downloads.php) 後設定 `SUMO_HOME`，或將 Windows 可攜版解壓縮到 `.tools/sumo-win64-1.28.0`。接著執行：

```powershell
python scripts/run_sumo_experiment.py --steps 450 --seeds 1 2 3 4 5 6 7 8 9 10
```

程式預設仍針對一般、尖峰、事故與高左轉四種正式情境，依序比較三種控制方法，並把結果寫入 `results/sumo_summary.csv`。到車事件使用固定 seed 產生，因此不同控制器會收到相同的車流，可公平比較。雨天與活動情境目前可在網站或 `--scenarios rain event` 中單獨執行，但尚未納入既有 120 次正式結果。

直接開啟 SUMO-GUI 視窗版 DEMO：

```powershell
python scripts/demo.py --controller multi_agent --scenario left_turn --steps 600
```

可把 `multi_agent` 改成 `single_agent` 或 `fixed_time`，情境可選 `normal`、`peak`、`incident`、`left_turn`、`rain` 或 `event`。

錄製多代理人 SUMO 示範影片（需先在本機環境提供 `imageio-ffmpeg`）：

```powershell
python scripts/record_sumo_demo.py --scenario left_turn --steps 240 --fps 12
```

## 專案結構

```text
traffic-agent-project/
├─ src/traffic_agents/       核心模擬器、控制器與實驗程式
├─ scripts/                  執行入口
├─ sumo/                     四路口路網、路線與模擬設定
├─ web/                      期末展示用網站
├─ tests/                    自動測試
├─ docs/                     架構與實驗設計
└─ results/                  實驗輸出
```

## 正式結果

120 組正式 SUMO 實驗與十次平均整理在 [`docs/experiment_results.md`](docs/experiment_results.md)。法規限制、已完成項目與後續範圍整理在 [`docs/regulatory_design.md`](docs/regulatory_design.md)。

## 下一階段

1. 加入 LLM adapter，比較快速型與推理型模型。
2. 匯入 TDX 或桃園 VD 資料，校準每五分鐘到車率。
3. 將事故與救護車情境改成可視化示範。

SUMO 的 Python 控制方式依照官方 [TraCI 文件](https://sumo.dlr.de/docs/TraCI/Interfacing_TraCI_from_Python.html) 實作。

