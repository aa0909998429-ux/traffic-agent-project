# 系統架構

## 控制迴圈

每個模擬回合依序執行：

1. 模擬器加入新到達車輛。
2. 系統取得四個路口的排隊、目前號誌、事故、救護車和下游容量。
3. 控制器為每個路口輸出 `NS` 或 `EW`。
4. 模擬器套用安全限制並移動車輛。
5. 評估程式記錄等待、排隊、通過量、號誌切換和下游阻塞。

## 三種控制方法

### FixedTimeController

固定週期切換南北向與東西向，作為最低基準。

### SingleAgentController

單一控制器一次取得全區狀態，直接為四個路口決策。第一版使用可重現的壓力分數，之後可替換成一個 LLM 呼叫。

### MultiAgentController

每個路口先根據本地排隊和下游容量提出建議，再由 CoordinationAgent 處理回堵與救護車優先。之後可以把本地提案與協調分別替換成 LLM Agent。

## SUMO 接法

目前 `FourIntersectionSimulator` 是快速原型。下一版的 `SumoTrafficSimulator` 會維持相同的 `observe()` 與 `run()` 概念，透過 TraCI：

- 讀取 lane queue、waiting time、speed 和 occupancy。
- 使用 trafficlight API 修改號誌狀態。
- 使用 simulation step 推進時間。
- 將每回合結果轉成相同的 `NetworkState` 與 `RunMetrics`。

這樣可先測試決策邏輯，再把底層模擬器替換成 SUMO。

