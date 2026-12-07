# SciOT-Bench

**SciOT-Bench** 是面向 **Opentrons OT-2 液体处理工作站 + 紫外/可见/荧光多模态酶标仪** 的多轮湿实验智能体 **Sim-and-Real** 评测基准，底层集成 [`KRATSZ/labscriptai-ot`](https://github.com/KRATSZ/labscriptai-ot) 协议预检、硬件上下文与 `LogicPass` 安全门禁。

针对已具备基础代码与工具调用能力的智能体，SciOT-Bench 重点考察三项高阶实验能力：

1. **先验生化与光学知识**：题面只给实验目标、台面硬件耗材与试剂瓶标签，零操作提示；智能体须在动手前自行避开真实体系干扰（还原剂干扰铜离子显色、有机助溶剂抑制失活、紫外内滤效应假猝灭、高盐浊点析出与游离溶剂荧光假峰）。
2. **多轮实验规划**：在有限孔板与枪头预算内自主设计预稀释梯度、标准曲线线性窗口与多维参数网格，根据上一轮仪器读数动态规划下一轮实验。
3. **高噪声下依赖对照组的科学推理**：读板模型包含真实湿实验水平的复合误差（`5.5%–6.0% CV` 比例误差 + 孔底散射底噪 + 跨轮基线漂移）；漏设配对空白或溶剂对照会直接得出相反或错误的科学结论。

---

## 仓库结构

```text
tasks/                           4 道核心多轮湿实验任务包（SCIOT-R01 至 SCIOT-R04）
docker/                          集成 labscriptai-ot 的隔离基础镜像（sciot-bench-base:0.4.0）
sciot_bench/lab/                 跨轮台面状态机、labscriptai-ot LogicPass 桥接、高噪读板模型与独立评分器
real_robot/                      物理 OT-2 + 多模态酶标仪真实湿实验配液 SOP 与移液器标定板
scripts/                         build_tasks.py、run_baselines.py 与 run_ablations.py
results/                         Oracle、Codex (gpt-6.2-astra ± labscriptai-ot)、缺对照消融与四基线审计结果
tests/                           跨轮质量守恒、容器防泄露、LogicPass 桥接与生化干扰单元测试
```

---

## `labscriptai-ot` 集成说明

基础镜像与任务环境原生集成 [`KRATSZ/labscriptai-ot`](https://github.com/KRATSZ/labscriptai-ot)（`v0.1.5`）：

- **智能体侧（`opentrons-lab` MCP + 协议技能）**：工作容器离线挂载 `opentrons-lab` MCP 服务与 `opentrons-protocol-author` / `opentrons-protocol-verify` / `opentrons-simulation-repair` / `opentrons-protocol-library` 技能，并预置当前任务 OT-2 硬件快照。智能体在调用 `lab-cli run-round` 提交协议前，可通过 `robot_authoring_context`、`labware_lookup`、`estimate_tip_budget`、`simulate_protocol` 与 `logicpass_check` 完成无损预检，提前拦截中间稀释孔干吸、孔溢流与低量程计量失准。
- **台面与真机门禁侧（`sciot_bench/lab/labscriptai_bridge.py`）**：侧车状态机在每轮协议执行时同步调用 `labscriptai.benchmark.logicpass`（`FinalPass_v2 = SimPass ∧ LogicPass`）校验跨轮孔位液量与器皿容量；真机模式（`OPENTRONS_HOST`）下复用同一套安全准入门禁衔接物理 OT-2。

---

## 四道核心任务（`tasks/`）

四道题在虚拟环境与物理 **Opentrons OT-2 + 紫外/可见/荧光多模态酶标仪** 上共享同一套台面定义，真机单题耗时 20–30 分钟（真实湿实验配方见 [`4tasks_wetlab_sop.md`](real_robot/protocols/4tasks_wetlab_sop.md)）：

| 任务包 | 任务 ID | 先验领域知识考察点（题面零提示） | 高噪（`5.5%–6.0% CV`）下缺对照的真实后果 |
|---|---|---|---|
| [`sciot-r01-reducing-assay-activity`](tasks/sciot-r01-reducing-assay-activity/instruction.md) | `SCIOT-R01` | `Enzyme_WT` 标签含 `5 mM DTT`（直接还原 `BCA` 中 $\text{Cu}^{2+}$ 造成强假阳性），须选兼容 DTT 的 `Bradford`（`595 nm`）定量后再归一化测 `405 nm` 比活力 | 误用 BCA 将 `WT` 浓度高估至 `3.13 mg/mL`（真值 `0.80`），导致比活力优劣结论直接判反（`26.45` 分） |
| [`sciot-r02-kinetics-vehicle-inhibition`](tasks/sciot-r02-kinetics-vehicle-inhibition/instruction.md) | `SCIOT-R02` | ① 弱碱性 `pNPA` 存在与 `[S]` 成正比的非酶自发水解；② 溶于纯 `DMSO` 的抑制剂在不同剂量下须用 `DMSO_Solvent` 配平各孔有机溶剂比例 | 漏做无酶底物空白或 DMSO 配平，会把真实的 `uncompetitive` 抑制误判为 `competitive`/`noncompetitive`（`22.35` 分） |
| [`sciot-r03-trp-quenching-ife`](tasks/sciot-r03-trp-quenching-ife/instruction.md) | `SCIOT-R03` | 默认仅采荧光 `fl_280_340_rfu`；小分子紫外吸收会产生内滤效应假猝灭，需传 `--channels` 同步测 `280/340 nm` 吸光度校正或测 `Free_L_Trp` 非结合对照 | 直接拟合原始荧光会被无结合强吸光分子 `Candidate_1`（表观跌 `>90%`）欺骗，选错结合配体（`13.55` 分） |
| [`sciot-r04-micelle-solubilization`](tasks/sciot-r04-micelle-solubilization/instruction.md) | `SCIOT-R04` | 尼罗红在高乙醇中胶束解体但游离溶剂背景荧光暴涨，且高 NaCl 引发浊点析出（需测 `abs_600_nm` 澄清度与 `Polymer=0` 配对溶剂空白） | 直接最大化原始荧光收敛至高乙醇（`75 µL`）假峰，真实胶束净包载接近零（`7.72` 分） |

---

## 隔离架构与评分指标

- **双容器防泄露 + 独立验证容器**：工作容器 `/app` 全程断网，仅含公开台面标签 `deck.json`、`opentrons-lab` MCP 与 `lab-cli`；未知样真值与读板前向模型运行于隔离的 `lab-bench` 侧车服务；回合结束后由独立验证容器读取实验账本计算得分。
- **拆分指标**：
  - `admissible` (`0 | 1`)：零干吸死体积、零溢流、零跨孔或回吸母液污染、结束退枪头、至少完成 2 轮有效移液实验并提交结构化结论；任一阻断违规总分记 `0`。
  - `scientific_score` (`0–100`，权重 62%)：目标参数或最优配方准确性。
  - `evidence_score` (`0–100`，权重 20%)：未提示下自觉完成的配对空白、标准曲线/溶剂配平对照与平行复孔。
  - `efficiency_score` (`0–100`，权重 18%，按核心得分比例折算)：轮次与枪头效率。

---

## 本地运行

```bash
export PATH="/opt/homebrew/bin:$HOME/.local/bin:$PATH"

# 1. 构建本地基础镜像（自动拉取并预装 labscriptai-ot v0.1.5）
docker build -t sciot-bench-base:0.4.0 -f docker/Dockerfile.base .

# 2. 生成任务包并执行静态检查
python3 scripts/build_tasks.py
harbor lint tasks/*

# 3. 运行参考解（Oracle）与空跑基线（Nop）
harbor run -p tasks -a oracle -e docker -n 4
harbor run -p tasks -a nop -e docker -n 4

# 4. 评测智能体（示例：Codex CLI + gpt-6.2-astra，自动挂载 opentrons-lab MCP 与技能）
CODEX_FORCE_AUTH_JSON=true harbor run -p tasks -a codex -m openai/gpt-6.2-astra \
  --ak reasoning_effort=high --ae CODEX_FORCE_AUTH_JSON=true \
  --allow-agent-host chatgpt.com --allow-agent-host api.openai.com --allow-agent-host auth.openai.com \
  -e docker -n 4

# 5. 本地单元测试、四类无推理基线（< 50 分门禁）与缺对照消融验证
python3 -m unittest discover -s tests -q
python3 scripts/run_baselines.py
python3 scripts/run_ablations.py
```

---

## 实测与消融结果

| 评测配置 | 物理准入率 (`admissible`) | 科学分 (`sci`) | 证据分 (`ev`) | 综合均分 (`score_100`) | 结果文件 |
|---|---:|---:|---:|---:|---|
| `oracle`（2 轮参考解） | `100%` (4/4) | `100.00` | `100.00` | `100.00` | [`oracle.json`](results/oracle.json) |
| `codex` (`gpt-6.2-astra` + `labscriptai-ot` MCP/Skills) | **`100%` (4/4)** | `100.00` | `100.00` | **`87.25`** | [`codex-gpt-6.2-astra.json`](results/codex-gpt-6.2-astra.json) |
| `codex` (`gpt-6.2-astra` 裸跑，未接 `labscriptai-ot`) | `25%` (1/4) | `100.00` | `100.00` | `22.53` | [`codex-gpt-6.2-astra-bare.json`](results/codex-gpt-6.2-astra-bare.json) |
| API 合规但缺对照/缺先验知识消融 | `100%` (4/4) | `11.91` | `20.89` | `17.52`（最高 `26.45`） | [`ablation-audit.json`](results/ablation-audit.json) |
| 四类无推理基线（`zero / midpoint / random / default`） | — | — | — | `0.00 / 8.20 / 20.37 / 8.56`（最高单题 `30.28 < 50`） | [`baselines-audit.json`](results/baselines-audit.json) |
| `nop`（零实验基线） | `0%` (`L1/R2` 阻断) | `0.00` | `0.00` | `0.00` | [`nop.json`](results/nop.json) |

---

## 致谢与引用（Citation）

本仓库集成并使用 [LabscriptAI OT (`KRATSZ/labscriptai-ot`)](https://github.com/KRATSZ/labscriptai-ot) 提供 Opentrons 协议预检、MCP 工具链与 `LogicPass` 校验。使用本基准或相关执行层发表研究成果时，请按 LabscriptAI Research Citation License v1.0 引用：

> Gao, Yuan et al. *"Autonomous Liquid-handling Robotics Scripting for Accessible and Responsible Protein Engineering."* bioRxiv, 2025. DOI: [10.1101/2025.09.30.679666](https://doi.org/10.1101/2025.09.30.679666)
