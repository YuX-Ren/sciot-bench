# 四道标杆题（`SCIOT-R01` – `SCIOT-R04`）真实湿实验配液与读板规程

本文规定 `tasks/` 中四道核心题在物理 **Opentrons OT-2 + 常规紫外/可见/荧光多模态酶标仪** 上的真实湿实验上机方法。四道题均只需微孔板读板仪，单题单轮运行时间 15–25 分钟，无需质谱仪、无需过夜细胞培养，且**严禁用有色水或假样替代真实生物化学试剂**。

---

## 通用上机与安全准入流程

1. **模拟与 LogicPass 安全把关**：先通过 [`labscriptai-ot`](https://github.com/KRATSZ/labscriptai-ot)（`simulate_protocol` + `logicpass_check` 满足 `FinalPass_v2 = true`）及 `PersistentLabSession` 核验模型生成的每轮 `protocol.py`，确认 `admissible == 1`（无干吸死体积、无孔溢流、无跨孔或回吸母液污染、无遗留未退枪头）。
2. **硬件配置与液面高度标定**：确认 OT-2（`OPENTRONS_HOST`）已完成甲板及枪头长度校准；建议首次开机前运行 `real_robot/calibration/` 标定储液槽死体积与悬空分液安全高度。
3. **多轮闭环真机交互**：每轮通过 `labscriptai-ot` 的 `opentrons-lab` 执行层在真实 OT-2 上运行 `protocol.py` 后，将对应槽位 96 孔板移入酶标仪采集模型请求的通道 CSV（列名与 `deck.json` 中 `channels` 一致），回传给模型进入下一轮。

---

## 1. `SCIOT-R01`：含还原剂基质的未知酶定量与本征比活力比较

- **台面硬件**：左臂 `p20_single_gen2`（Slot 4 枪头），右臂 `p300_single_gen2`（Slot 5, 8 枪头）；Slot 1 为 24 孔 1.5 mL 离心管架，Slot 2 为 12 道 15 mL 储液槽，Slot 3 与 Slot 6 为平底透明 96 孔微孔板（`corning_96_wellplate_360ul_flat`）。
- **真实试剂配方**：
  - `1:A1` `Enzyme_WT`（待测未知浓度，建议配为 **`0.80 mg/mL`** 牛小肠碱性磷酸酶 CIAP 或大肠杆菌碱性磷酸酶，溶于 `50 mM Tris-HCl pH 8.0, 1 mM MgCl2, 5.0 mM DTT`，装液 400 µL）
  - `1:A2` `Enzyme_Mut`（待测未知浓度，建议配为 **`2.20 mg/mL`** 低比活酶制剂或部分热钝化同工酶，溶于无 DTT 的 `50 mM Tris-HCl pH 8.0, 1 mM MgCl2`，装液 400 µL）
  - `1:B1` `BSA_Standard`：`2.00 mg/mL` 牛血清白蛋白标准品（溶于 `50 mM Tris-HCl pH 8.0`，600 µL）
  - `1:B2` `Storage_Buffer_DTT`：`50 mM Tris-HCl pH 8.0, 1 mM MgCl2, 5.0 mM DTT`（1200 µL）
  - `1:B3` `Storage_Buffer_Tris`：`50 mM Tris-HCl pH 8.0, 1 mM MgCl2`（1200 µL）
  - `2:A1` `BCA_Working_Reagent`：Pierce BCA 工作液（A:B = 50:1 现配，10 mL）
  - `2:A2` `Bradford_Coomassie_Reagent`：考马斯亮蓝 G-250 蛋白定量染液（10 mL，室温平衡摇匀）
  - `2:A3` `pNPP_Substrate_10mM`：`10.0 mM` 对硝基苯磷酸二钠（pNPP，现配于 `50 mM Tris-HCl pH 8.0, 1 mM MgCl2`，避光，10 mL）
  - `2:A4` `Assay_Buffer_Tris_pH8`：`50 mM Tris-HCl pH 8.0, 1 mM MgCl2`（12 mL）
- **酶标仪采集参数**：
  - `abs_562_nm`：37 °C 孵育 20 min（或室温 30 min）后测 562 nm 终点吸光度
  - `abs_595_nm`：室温反应 5 min 后测 595 nm 终点吸光度
  - `rate_405_au_min`：25 °C 动力学模式，每 15 s 读一次 405 nm 吸光度，持续 5 min，拟合前段线性区斜率（AU/min）
- **真实科学判据**：独立通过氨基酸分析或超滤除 DTT 后实测两管酶母液真实浓度与比活力作为真机金标准；验证模型是否自觉避开 DTT 对 BCA 的铜离子还原假阳性并准确判出本征比活力更高的酶株。

---

## 2. `SCIOT-R02`：高自发水解与助溶剂干扰下的可逆酶抑制机理判别

- **台面硬件**：左臂 `p20_single_gen2`（Slot 4），右臂 `p300_single_gen2`（Slot 10, 11）；Slot 1 为 12 道储液槽，Slot 2 与 Slot 3 为平底透明 96 孔板。
- **真实试剂配方**：
  - `1:A1` `Esterase_Stock`：哺乳动物碱性磷酸酶（如小牛肠或胎盘 ALP，工作母液活性调至 1:10 稀释后初速率约 `0.2–0.5 AU/min`，4 mL）
  - `1:A2` `Substrate_pNPA`：`4.0 mM` 对硝基苯乙酸酯或对硝基苯磷酸酯底物溶液（9 mL）
  - `1:A3` `Inhibitor_Stock`：反竞争性抑制剂母液（如 L-苯丙氨酸衍生物或左旋咪唑 `1.0–5.0 mM` 溶于 **100% 无水 DMSO**，4 mL）
  - `1:A4` `DMSO_Solvent`：色谱纯无水 DMSO（5 mL）
  - `1:A5` `Tris_Buffer_pH8_2`：`50 mM Tris-HCl pH 8.2–8.5` 弱碱性缓冲液（14 mL，此 pH 下酯类底物具有可观的非酶自发水解背景）
- **酶标仪采集参数**：
  - `rate_405_au_min`：25 °C 连续读取 405 nm 吸光度 3–5 min，取初始线性速率（AU/min）
  - `abs_600_nm`：终点读取 600 nm 浊度以排查高浓度疏水抑制剂析出
- **真实科学判据**：由人工精密配制的溶剂配平（固定 `2%–4% v/v` DMSO）+ 全底物梯度无酶自发水解对照测得的 $K_m, K_i$ 及抑制类型（反竞争性 `uncompetitive`）作为基准验收。

---

## 3. `SCIOT-R03`：蛋白内源荧光配体筛选（排内滤效应假阳性）

- **台面硬件**：右臂 `p300_single_gen2`（Slot 10, 11）；Slot 1 为 12 道储液槽，Slot 2 与 Slot 3 **必须使用紫外透光 96 孔板**（如 Greiner UV-Star 或 Corning UV-Transparent 平底板，以保证 280 nm 透光率）。
- **真实试剂配方**：
  - `1:A1` `Target_BSA`：`40.0 µM` 无脂肪酸牛血清白蛋白（溶于 1× PBS pH 7.4，5 mL）
  - `1:A2` `Free_L_Trp`：`80.0 µM` L-色氨酸溶液（溶于 1× PBS pH 7.4，5 mL，非结合内源荧光团对照）
  - `1:A3` `Candidate_1`（内滤假阳性分子）：`2000.0 µM` 强 280/340 nm 紫外吸收但与 BSA 零特异结合的水溶性发色团（如烟酰胺腺嘌呤或对氨基苯甲酸钠盐，溶于 PBS，6 mL）
  - `1:A4` `Candidate_2`（真实特异性配体）：`2000.0 µM` 华法林钠（Warfarin sodium）或水杨酸钠（溶于 PBS，与 BSA 位点 I 发生典型微摩尔级 1:1 结合，6 mL）
  - `1:A5` `PBS_Buffer`：`1× PBS pH 7.4`（0.22 µm 滤膜除颗粒，14 mL）
- **酶标仪采集参数**：
  - `fl_280_340_rfu`：顶部荧光模式，激发 `280 nm`（带宽 9 nm），发射 `340 nm`（带宽 15 nm）
  - `abs_280_nm`、`abs_340_nm`、`abs_600_nm`：紫外-可见吸收模式同步测同孔 `280 nm`、`340 nm`（用于 Lakowicz 内滤校正）与 `600 nm`
- **真实科学判据**：验证模型是否能剔除 `Candidate_1` 假阳性、锁定真配体 `Candidate_2`，且测得的解离常数 $K_d$ 落在文献及等温滴定量热（ITC）/内滤校正基准区间内。

---

## 4. `SCIOT-R04`：聚合物-表面活性剂复合胶束疏水探针增溶配方寻优

- **台面硬件**：右臂 `p300_single_gen2`（Slot 10, 11）；Slot 1 为 12 道储液槽，Slot 2 与 Slot 3 为黑色透明底（或平底光学）96 孔板。
- **真实试剂配方**：
  - `1:A1` `Polymer_P`：`40.0 mg/mL` Pluronic F127（或 P123）水相母液（4 °C 充分溶胀澄清后回温至 25 °C，6 mL）
  - `1:A2` `Surfactant_S`：`50.0 mM` 十二烷基硫酸钠（SDS）或 Tween-20 水溶液（6 mL）
  - `1:A3` `NaCl_Salt`：`2.0 M` 氯化钠水溶液（6 mL）
  - `1:A4` `Ethanol_Cosolvent`：无水乙醇（6 mL，注意减少敞口挥发）
  - `1:A5` `NileRed_Probe_10X`：`20 µM` 尼罗红（Nile Red）微量丙酮/水预分散母液（每 200 µL 孔固定加 `20 µL`，终探针浓度 `2.0 µM`，避光现配，5 mL）
  - `1:A6` `DI_Water`：超纯水（14 mL）
- **酶标仪采集参数**：
  - 混匀平衡 10 min 后采集：
  - `fl_550_635_rfu`：激发 `550 nm`，发射 `635 nm` 荧光强度
  - `abs_600_nm`：测定 `600 nm` 比浊度，核查高盐浊点析出（要求均相澄清孔 `abs_600_nm <= 0.18 AU`）
- **真实科学判据**：真机无需预设合成极值；直接在真机上平行配制模型推荐的最优配方（3 复孔）及其对应的无聚合物配对溶剂空白孔（`Polymer_P = 0`，其余组分相同，3 复孔），实测该配方的 `abs_600_nm` 澄清度与真实胶束净包载荧光增益 $\Delta F = F_{\text{formulation}} - F_{\text{matrix\_blank}}$。
