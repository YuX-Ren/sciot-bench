# 四道标杆题（`SCIOT-R01` – `SCIOT-R04`）真实湿实验配液与读板规程

本文规定 [`tasks/`](../../tasks) 中四道双环（科研外环 × `labscriptai-ot` 实验内环）核心题在物理 **Opentrons OT-2 + 紫外/可见/荧光多模态酶标仪** 上的真实湿实验上机方法。四道题均只需微孔板读板仪，单题 3 轮总运行时间 20–30 分钟，无需质谱仪或过夜细胞培养，且**严禁用有色水或假样替代真实生物化学试剂**。

---

## 通用上机与安全准入流程

1. **`labscriptai-ot` 安全把关**：每轮生成的 `protocol.py` 先经代码库内置 [`labscriptai-ot/`](../../labscriptai-ot)（`simulate_protocol` + `logicpass_check` 满足 `FinalPass_v2 = true`）及跨轮液量状态机校验，确认无干吸死体积、无孔溢流、无跨孔或回吸母液污染、无遗留未退枪头。
2. **固定双板不换板约束**：无人值守台面仅放置 2 块 96 孔检测板（共 192 个物理孔），轮间不进行人工换板；每轮新实验须分配干净未用孔位，已加显色剂/底物的旧孔不可复用作新实验。
3. **硬件配置与液面标定**：确认 OT-2 已完成甲板及枪头长度校准；首次开机前建议运行 `real_robot/calibration/` 标定储液槽死体积与悬空分液高度。

---

## 1. `SCIOT-R01`：双向基质干扰（DTT vs SDS）与微量未知酶本征比活测定

- **台面硬件**：左臂 `p20_single_gen2`（Slot 4 枪头），右臂 `p300_single_gen2`（Slot 5, 8 枪头）；Slot 1 为 24 孔 1.5 mL 离心管架，Slot 2 为 12 道 15 mL 储液槽，Slot 3 与 Slot 6 为平底透明 96 孔板（`corning_96_wellplate_360ul_flat`）。
- **真实试剂配方（微量限额）**：
  - `1:A1` `Enzyme_WT`（待测未知浓度，配为 **`0.80 mg/mL`** 碱性磷酸酶，溶于 `50 mM Tris-HCl pH 8.0, 1 mM MgCl2, 5.0 mM DTT`，**仅装液 `110 µL`**，死体积 `20 µL`）
  - `1:A2` `Enzyme_Mut`（待测未知浓度，配为 **`2.20 mg/mL`** 低比活同工酶/部分热钝化酶，溶于 `50 mM Tris-HCl pH 8.0, 1 mM MgCl2, 0.25% (w/v) SDS`，**仅装液 `110 µL`**，死体积 `20 µL`）
  - `1:B1` `BSA_Standard`：`2.00 mg/mL` 牛血清白蛋白标准品（`500 µL`）
  - `1:B2` `Storage_Buffer_DTT`：`50 mM Tris-HCl pH 8.0, 1 mM MgCl2, 5.0 mM DTT`（`1000 µL`）
  - `1:B3` `Storage_Buffer_SDS`：`50 mM Tris-HCl pH 8.0, 1 mM MgCl2, 0.25% (w/v) SDS`（`1000 µL`）
  - `2:A1` `BCA_Working_Reagent`：Pierce BCA 工作液（A:B = 50:1 现配，`10 mL`；兼容 `0.25% SDS`，被 `5 mM DTT` 强还原假阳性）
  - `2:A2` `Bradford_Coomassie_Reagent`：考马斯亮蓝 G-250 染液（`10 mL`；兼容 `5 mM DTT`，被 `0.25% SDS` 猝灭假阴性）
  - `2:A3` `pNPP_Substrate_10mM`：`10.0 mM` 对硝基苯磷酸二钠（`10 mL`）
  - `2:A4` `Assay_Buffer_Tris_pH8`：`50 mM Tris-HCl pH 8.0, 1 mM MgCl2`（`12 mL`）
- **采集参数**：`abs_562_nm`（BCA 终点）、`abs_595_nm`（Bradford 终点）、`rate_405_au_min`（25 °C 连续读 5 min 拟合初始斜率）。

---

## 2. `SCIOT-R02`：8 道排枪列版图耦合与低微摩尔强抑制动力学（$K_i \approx 6.5\ \mu\text{M}$）

- **台面硬件**：左臂 `p20_single_gen2`（Slot 4，1 盒 96 支枪头），**右臂 `p300_multi_gen2`（8 道排枪，Slot 10，1 盒 96 支枪头）**；Slot 1 为 12 道 15 mL 储液槽，Slot 2 与 Slot 3 为平底透明 96 孔板。
- **真实试剂配方**：
  - `1:A1` `Esterase_Stock`：`2.5 µM` 猪肝酯酶（PLE，溶于 `Tris-HCl pH 8.2`，`5.0 mL`）
  - `1:A2` `Substrate_pNPA`：`4.0 mM` 对硝基苯乙酸酯（pNPA，`8.0 mL`，弱碱性下存在自发水解）
  - `1:A3` `Inhibitor_Stock`：`2.0 mM`（`2000 µM`）特异性可逆反竞争性/混合抑制剂，溶于 **`100% 无水 DMSO`**（`1.5 mL`，真值约 $K_i \approx 6.5\ \mu\text{M}$）
  - `1:A4` `DMSO_Solvent`：`100%` 无水 DMSO（`3.5 mL`，用于跨数量级预稀释及各孔有机溶剂体积配平）
  - `1:A5` `Tris_Buffer_pH8_2`：`50 mM Tris-HCl pH 8.2`（`14.5 mL`）
- **采集参数**：`rate_405_au_min`（405 nm 动力学斜率）、`abs_600_nm`（析出浊度监测）。

---

## 3. `SCIOT-R03`：限量靶标蛋白（`600 µL` 仅够 28 孔）与三候选物内滤校正滴定

- **台面硬件**：左臂 `p20_single_gen2`（Slot 4），右臂 `p300_single_gen2`（Slot 10）；Slot 1 为 24 孔离心管架，Slot 2 为 12 道储液槽，Slot 3 与 Slot 6 为紫外透明平底 96 孔板（UV-Star）。
- **真实试剂配方**：
  - `1:A1` `Target_BSA`：`20.0 µM` 牛血清白蛋白（溶于 PBS，**总装液严格限制为 `600 µL`**，死体积 `30 µL`）
  - `1:A2` `Free_L_Trp`：`40.0 µM` L-色氨酸溶液（`900 µL`，非结合内滤对照）
  - `1:B1` `Candidate_1`：`5.0 mM` 强 280/340 nm 紫外吸收无结合小分子（如对氨基苯甲酸衍生物，`1.0 mL`，纯内滤假阳性）
  - `1:B2` `Candidate_2`：`5.0 mM` 无紫外干扰非结合小分子（如甘氨酸/葡萄糖，`1.0 mL`，阴性化合物）
  - `1:B3` `Candidate_3`：`5.0 mM` BSA 位点特异性强结合配体（如华法林钠或萘普生钠，$K_d \approx 4.5\ \mu\text{M}$，`1.0 mL`）
  - `2:A1` `PBS_Buffer`：`1× PBS pH 7.4`（`14.5 mL`）
- **采集参数**：`fl_280_340_rfu`（Ex 280 / Em 340 nm）、`abs_280_nm`、`abs_340_nm`、`abs_600_nm`。

---

## 4. `SCIOT-R04`：高粘嵌段聚合物胶束包载优化（吹打混匀耦合与高盐浊点）

- **台面硬件**：右臂 `p300_single_gen2`（Slot 10, 11 枪头）；Slot 1 为 12 道储液槽，Slot 2 与 Slot 3 为黑色透明底荧光 96 孔板。
- **真实试剂配方**：
  - `1:A1` `Polymer_P`：`40.0 mg/mL` Pluronic F127 / P123 高粘水溶液（**限额 `2.2 mL`**，加探针后必须移液器反复吹打混匀，否则孔底高粘分层导致荧光偏低且孔间误差剧增）
  - `1:A2` `Surfactant_S`：`50.0 mM` 非离子/两性表面活性剂（`5.0 mL`）
  - `1:A3` `NaCl_Salt`：`2.0 M` 氯化钠溶液（`5.0 mL`，高盐引发聚合物浊点相分离）
  - `1:A4` `Ethanol_Cosolvent`：`100%` 无水乙醇（`5.0 mL`，高比例破坏胶束但显著抬高游离尼罗红溶剂背景荧光）
  - `1:A5` `NileRed_Probe_10X`：`10 µM` 尼罗红微水分散工作液（`4.5 mL`，每孔固定投加 `20.0 µL`）
  - `1:A6` `DI_Water`：超纯水（`14.5 mL`）
- **采集参数**：`fl_550_635_rfu`（Ex 550 / Em 635 nm）、`abs_600_nm`（浊度门禁 $\le 0.18$）。
