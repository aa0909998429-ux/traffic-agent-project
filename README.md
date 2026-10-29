# Traffic Agent Project

這是「AI 智慧交通號誌控制」期末專案的程式碼。研究目標是比較固定號誌、單一 Agent 與多 Agent 協調，在一般車流、尖峰及事故情境下的差異。

目前版本先提供一個不需要安裝 SUMO 就能執行的四路口原型。原型使用和 SUMO 版本相同的控制器介面，之後可以把模擬器替換成 TraCI adapter，不需要重寫實驗程式。

## 目前完成

- 2 x 2 四路口簡化模擬器
- 固定號誌基準
- 單一 Agent 全域控制器
- 多 Agent 路口提案與協調器
- 一般、尖峰、事故三種情境
- 等待時間、最大排隊、通過車輛數與切換次數統計
- CSV 實驗輸出與自動測試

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

## 專案結構

```text
traffic-agent-project/
├─ src/traffic_agents/       核心模擬器、控制器與實驗程式
├─ scripts/                  執行入口
├─ tests/                    自動測試
├─ docs/                     架構與實驗設計
└─ results/                  實驗輸出
```

## 下一階段

1. 安裝 SUMO 與 TraCI。
2. 建立四路口 `.net.xml`、車流 route 與號誌設定。
3. 實作 `SumoTrafficSimulator`，把相同控制器接到真實 SUMO 模擬。
4. 加入 LLM adapter，比較快速型與推理型模型。
5. 匯入 TDX 或桃園 VD 資料，校準每五分鐘到車率。

SUMO 的 Python 控制方式會依照官方 [TraCI 文件](https://sumo.dlr.de/docs/TraCI/Interfacing_TraCI_from_Python.html) 實作。

