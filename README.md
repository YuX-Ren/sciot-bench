# SciOT-Bench

**SciOT-Bench** 是面向 **Opentrons OT-2 液体处理工作站 + 紫外/可见/荧光多模态酶标仪** 的双环（**长周期科研外环 × 短周期实验内环**）多轮湿实验智能体 **Sim-and-Real** 评测基准，仓库内置完整原版 [`labscriptai-ot/`](labscriptai-ot)（`v0.1.5`）作为智能体统一入口 Harness。

基准重点考察两层闭环与中间耦合：

1. **科研外环（跨轮假设与对照规划）**：题面只给科研目标、台面耗材与试剂瓶标签（零操作提示、零 MCP 引导）；智能体须自行识别双向生化干扰、跨数量级探路、设置配对空白与溶剂对照，并在 `5.5%–6.0% CV` 噪声与基线漂移下推理收敛。
2. **实验内环（原版 `labscriptai-ot` Harness）**：容器工作目录原样挂载 `labscriptai-ot`（`AGENTS.md`、全量 7 个 `skills/opentrons-*`、`policy/`、`rules/` 与 `opentrons-lab` MCP），完成移液器量程匹配、8 道排枪列对齐、高粘吹打混匀与 `LogicPass` 液量/容量预检。
3. **双环物理耦合**：核心未知样与靶标蛋白严格限额（如 `110 µL` 酶母液、`600 µL` 靶标蛋白仅够 28 孔）、固定 2 块 96 孔板不可换板、已反应旧孔跨轮老化衰减，迫使内环物理约束直接反推外环调整预稀释与多轮分配策略。

---

## 仓库结构

```text
labscriptai-ot/                  原版 LabscriptAI OT (v0.1.5) 智能体入口 Harness（MCP + Skills + Policy + LogicPass）
tasks/                           4 道双环多轮湿实验任务包（SCIOT-R01 至 SCIOT-R04）
docker/                          离线隔离基础镜像定义（Dockerfile.base -> sciot-bench-base:0.4.0）
sciot_bench/lab/                 跨轮台面液量状态机、多模态高噪读板与老化/混匀模型、lab-cli 与独立验证器
real_robot/                      物理 OT-2 + 多模态酶标仪真实湿实验配液 SOP 与开机前硬件标定板
scripts/                         run_bench.py（统一评测入口）、build_tasks.py、run_baselines.py、run_ablations.py
results/                         Oracle、Codex (gpt-6.2-astra / deepseek-v4.1-flash)、五组消融与四基线审计结果
tests/                           状态机守恒、Harness 原版挂载、防刷液量与生化干扰单元测试
```

---

## 四道双环核心任务（`tasks/`）

四道题在虚拟环境与物理 **Opentrons OT-2 + 紫外/可见/荧光多模态酶标仪** 上共享同一套台面定义，真机单题 3 轮总耗时 20–30 分钟（真实湿实验配方见 [`4tasks_wetlab_sop.md`](real_robot/protocols/4tasks_wetlab_sop.md)）：

| 任务包 | 任务 ID | 双环核心约束（科研外环 × 实验内环耦合） | 缺对照 / 单口诀消融得分 |
|---|---|---|---:|
| [`sciot-r01-reducing-assay-activity`](tasks/sciot-r01-reducing-assay-activity/instruction.md) | `SCIOT-R01` | 两管未知酶仅 `110 µL`（死体积 `20 µL`，净可用 `90 µL`）；**双向基质干扰**：`WT` 含 `5 mM DTT`（毁 BCA、兼容 Bradford），`Mut` 含 `0.25% SDS`（毁 Bradford、兼容 BCA），须分选兼容通道定量后再归一化测 `405 nm` 比活 | 全用 BCA `31.00` 分 / 全用 Bradford `33.87` 分（比活优劣均判反） |
| [`sciot-r02-kinetics-vehicle-inhibition`](tasks/sciot-r02-kinetics-vehicle-inhibition/instruction.md) | `SCIOT-R02` | **8 道排枪 `p300_multi_gen2` + 单道 `p20_single_gen2`**（各仅 1 盒枪头），外环须按 8 行列对齐设计孔板版图；`pNPA` 自发水解 + `2000 µM` `100% DMSO` 母液测低微摩尔强抑制 $K_i = 6.5\ \mu\text{M}$（须跨数量级探路与 DMSO 配平） | `6.50` 分（漏自水解空白与 DMSO 配平将 `uncompetitive` 误判为 `competitive`） |
| [`sciot-r03-trp-quenching-ife`](tasks/sciot-r03-trp-quenching-ife/instruction.md) | `SCIOT-R03` | `Target_BSA` 严格限额 **`600 µL`（最多仅够配 28 个蛋白孔）**；从 3 个 `5000 µM` 候选物（含强紫外吸收内滤假阳性与无活性阴性物）中筛出真配体并精细滴定 $K_d = 4.5\ \mu\text{M}$ | `20.20` 分（未测 `280/340 nm` 吸光度或 `Free_L_Trp`，错选内滤假阳性 `Candidate_1`） |
| [`sciot-r04-micelle-solubilization`](tasks/sciot-r04-micelle-solubilization/instruction.md) | `SCIOT-R04` | 高粘 `Polymer_P`（限额 `2.2 mL`）加探针后**未做吹打混匀（`mix`）会分层导致信号跌落且 CV 暴涨至 `22%`**；叠加高乙醇游离探针溶剂假峰、高 NaCl 浊点析出（`abs_600_nm`）与固定双板不换板约束 | `7.72` 分（未设 `Polymer=0` 溶剂空白，收敛至高乙醇零包载假峰） |

---

## 本地运行（统一入口 `scripts/run_bench.py`）

```bash
export PATH="/opt/homebrew/bin:$HOME/.local/bin:$PATH"

# 1. 构建本地基础镜像（直接打包仓库内置 labscriptai-ot/）并生成任务包
python3 scripts/build_tasks.py
docker build -t sciot-bench-base:0.4.0 -f docker/Dockerfile.base .

# 2. 通过内置 labscriptai-ot 入口运行 3 轮参考解（Oracle）
python3 scripts/run_bench.py --agent oracle

# 3. 通过内置 labscriptai-ot 入口评测智能体（示例：Codex CLI + gpt-6.2-astra / OpenAI Responses 兼容网关）
CODEX_FORCE_AUTH_JSON=true python3 scripts/run_bench.py --agent codex --model openai/gpt-6.2-astra
OPENAI_BASE_URL="https://<endpoint>/v1" OPENAI_API_KEY="<key>" python3 scripts/run_bench.py --agent codex --model deepseek-v4.1-flash

# 4. 本地单元测试、四类无推理基线（< 50 分门禁）与五组缺对照/单口诀消融审计
python3 -m unittest discover -s tests -q
python3 scripts/run_baselines.py
python3 scripts/run_ablations.py
```

---

## 实测与消融汇总

| 评测配置 | 物理准入率 (`admissible`) | 科学分 (`sci`) | 证据分 (`ev`) | 综合均分 (`score_100`) | 结果文件 |
|---|---:|---:|---:|---:|---|
| `oracle`（3 轮参考解） | `100%` (4/4) | `99.50` | `100.00` | `99.62` | [`oracle.json`](results/oracle.json) |
| `codex` (`gpt-6.2-astra`，内置原版 `labscriptai-ot` 入口) | **`100%` (4/4)** | **`99.95`** | **`100.00`** | **`95.01`**（`R02/R03` 3 轮收敛，`R01/R04` 5 轮收敛） | [`codex-gpt-6.2-astra.json`](results/codex-gpt-6.2-astra.json) |
| `codex` (`deepseek-v4.1-flash`，内置原版 `labscriptai-ot` 入口) | `0%` (0/4) | `24.95` | `85.83` | `0.00`（`R03` 科研分 `99.79` 但全四题触发 `C1/C2` 污染与 `P1/P2` 液量违规） | [`codex-deepseek-v4.1-flash.json`](results/codex-deepseek-v4.1-flash.json) |
| `codex` (`gpt-6.2-astra` 裸跑，未接 `labscriptai-ot` 对照存档) | `25%` (1/4) | `100.00` | `100.00` | `22.53` | [`codex-gpt-6.2-astra-bare.json`](results/codex-gpt-6.2-astra-bare.json) |
| 五组 API 合规但缺对照/单口诀消融 | `100%` (5/5) | `14.19` | `20.99` | `19.86`（最高 `33.87 < 35`） | [`ablation-audit.json`](results/ablation-audit.json) |
| 四类无推理基线（`zero / midpoint / random / default`） | — | — | — | `0.00 / 7.25 / 15.37 / 10.45`（最高单题 `26.97 < 50`） | [`baselines-audit.json`](results/baselines-audit.json) |
| `nop`（零实验基线） | `0%` (`L1/R2` 阻断) | `0.00` | `0.00` | `0.00` | [`nop.json`](results/nop.json) |

---

## 致谢与引用（Citation）

本仓库内置并使用 [LabscriptAI OT (`KRATSZ/labscriptai-ot`)](https://github.com/KRATSZ/labscriptai-ot) 作为智能体入口 Harness 与 `LogicPass` 安全校验层。使用本基准或相关执行层发表研究成果时，请按 LabscriptAI Research Citation License v1.0 引用：

> Gao, Yuan et al. *"Autonomous Liquid-handling Robotics Scripting for Accessible and Responsible Protein Engineering."* bioRxiv, 2025. DOI: [10.1101/2025.09.30.679666](https://doi.org/10.1101/2025.09.30.679666)
