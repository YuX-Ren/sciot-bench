# Real OT-2 真实生物化学湿实验执行与硬件标定套件

本目录衔接 [`labscriptai-ot`](https://github.com/KRATSZ/labscriptai-ot) 安全准入（`FinalPass_v2 = SimPass ∧ LogicPass` 及 `admissible == 1`）与物理 **Opentrons OT-2 + 紫外/可见/荧光多模态酶标仪** 真机湿实验：

- **模拟环境（Sim）**：测试智能体的先验生化知识、多轮实验规划、高噪声下利用对照组推理的能力，并结合 `labscriptai-ot`（`simulate_protocol` + `logicpass_check` + `estimate_tip_budget`）及跨轮台面状态机拦截干吸、孔溢流、跨孔污染或回吸母液等危险操作。
- **真实机器（Real）**：协议通过 `labscriptai-ot` 安全门禁后，连接真实 OT-2（`OPENTRONS_HOST`）并严格投加真实酶制剂、底物、蛋白质与胶束试剂执行湿实验，以真实酶标仪读数作为最终裁决（严禁用有色水替代真实生物化学实验；染料板仅限于 `calibration/` 中的移液器物理常数一次性标定）。

## 目录结构

1. **`protocols/`**
   - [`4tasks_wetlab_sop.md`](protocols/4tasks_wetlab_sop.md)：四道题目（`SCIOT-R01` – `SCIOT-R04`）在物理 OT-2 与多模态酶标仪上的完整试剂配方、采集参数与验收标准（单题 20–30 分钟当场出数）。

2. **`calibration/` —— 开机前移液器硬件常数标定板**
   - `cal_c1_c3_dye_carryover.py`：标定移液器悬空分液安全高度（`top(-1..-6 mm)`）与最大孔填充率阈值。
   - `cal_p1_dead_volume.py`：标定储液槽与离心管架的真实进气死体积下限（`P1`）。
   - `cal_p7_sub_nominal_precision.py`：标定 `p300_single_gen2` 低量程变异系数与系统偏差（`P7`）。
   - `analyze_calibration_plate.py`：解析标定板吸光度 CSV，输出硬件阈值 JSON。

3. **`failure_catalog_template.json`**
   - 记录真机湿实验中出现的流体物理偏差（如高粘度聚合物欠量、挥发性有机助溶剂滴落等），用于后续迭代状态机规则。
