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

每個路口先根據本地排隊和下游容量提出建議，再由 CoordinationAgent 處理回堵、救護車優先，以及本地分數接近時的全網走廊共識。之後可以把本地提案與協調分別替換成 LLM Agent。

## SUMO 接法

`FourIntersectionSimulator` 是快速原型；`SumoTrafficSimulator` 已維持相同的 `observe()` 與 `run()` 概念，並透過 TraCI：

- 讀取 lane queue、waiting time、speed 和 occupancy。
- 使用 trafficlight API 修改號誌狀態。
- 使用 simulation step 推進時間。
- 將每回合結果轉成相同的 `NetworkState` 與 `RunMetrics`。

目前 SUMO 實作也加入三項安全與公平性限制：

- 綠燈切換前保留 3 秒黃燈。
- 綠燈至少維持 10 秒，避免控制器每秒反覆切換。
- 同一 scenario 與 seed 會為三種控制器產生完全相同的到車序列。
- 下游車道平均占有率以 35% 作為此路網的實用飽和點，再轉成 0 到 1 的回堵比例；這是目前待用真實 VD 資料校準的實驗假設。

這樣可先測試決策邏輯，再把底層模擬器替換成 SUMO。

