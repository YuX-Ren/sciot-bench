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

## 四道湿实验任务（`tasks/`）

四道题在虚拟环境与物理 **Opentrons OT-2 + 紫外/可见/荧光多模态酶标仪** 上共享同一套台面耗材与试剂定义，真机单题 3 轮总耗时 20–30 分钟（真实湿实验配方见 [`4tasks_wetlab_sop.md`](real_robot/protocols/4tasks_wetlab_sop.md)）：

| 任务包 | 任务 ID | 实验内容介绍 | 核心考察生物/生化知识与对应科学问题 |
|---|---|---|---|
| [`sciot-r01-reducing-assay-activity`](tasks/sciot-r01-reducing-assay-activity/instruction.md) | `SCIOT-R01` | 对两管处于不同储存缓冲液中的未知浓度重组酶（野生型 `WT` 与突变体 `Mut`）进行蛋白浓度定量，并在等质量酶投入量下测定 `405 nm` 底物转化初速率，计算并对比两者的本征比活（`AU/min/µg`）。 | **比色法蛋白定量的试剂化学兼容性与比活归一化**：还原剂（`DTT`）会直接还原 $\text{Cu}^{2+}$ 造成 BCA 法读数严重虚高，而阴离子表面活性剂（`SDS`）会结合考马斯亮蓝染料并掩蔽蛋白位点造成 Bradford 法信号坍塌。科学问题：如何依据样品缓冲基质分别为两株酶选择兼容的定量体系，避免错误的蛋白定量颠倒突变体比活优劣结论？ |
| [`sciot-r02-kinetics-vehicle-inhibition`](tasks/sciot-r02-kinetics-vehicle-inhibition/instruction.md) | `SCIOT-R02` | 利用 8 道排枪与单道微升枪构建底物（`pNPA`）× 小分子抑制剂二维浓度矩阵，测定多组稳态水解速率，鉴定抑制动力学机制类型并拟合米氏常数 $K_m$ 与抑制常数 $K_i$。 | **稳态酶抑制动力学机制解析与助溶剂（Vehicle）背景控制**：酯类显色底物在弱碱性缓冲液中存在不可忽略的非酶促自发水解，且疏水小分子由 `100% DMSO` 高浓母液稀释时会因有机溶剂比例不齐改变酶构象活性。科学问题：如何通过无酶自水解空白与全孔等体积分数 DMSO 配平对照，从背景漂移与溶剂抑制伪影中准确区分竞争性、反竞争性与非竞争性抑制？ |
| [`sciot-r03-trp-quenching-ife`](tasks/sciot-r03-trp-quenching-ife/instruction.md) | `SCIOT-R03` | 在有限靶标蛋白（`BSA`）样品量下，对 3 个候选小分子开展 `280/340 nm` 内源色氨酸荧光滴定，筛出真实特异性结合配体并拟合解离常数 $K_d$ 与饱和本征淬灭率。 | **荧光光谱内滤效应（Inner-Filter Effect, IFE）辨析与紧结合配体滴定**：在激发/发射波段具有强紫外吸收的发色团会遮蔽光路、造成表观荧光骤降的“假结合”假象；同时当 $K_d$ 与蛋白浓度接近时游离配体显著偏离总配体浓度。科学问题：如何联合紫外吸光度测定与游离色氨酸（`Free L-Trp`）非结合对照剔除光学内滤假阳性，并基于紧结合模型准确测定微摩尔级亲和力？ |
| [`sciot-r04-micelle-solubilization`](tasks/sciot-r04-micelle-solubilization/instruction.md) | `SCIOT-R04` | 在两亲嵌段聚合物、表面活性剂与无机盐（`NaCl`）三维组分配比空间内多轮迭代寻优，找到在溶液澄清无析出前提下最大化疏水荧光探针（`Nile Red`）胶束包载净信号的最优配方。 | **两亲组装体临界胶束增溶、盐析浊点（Cloud Point）与极性溶剂化显色**：`Nile Red` 在高比例有机助溶剂（乙醇）中即便无胶束包载也会产生强烈的溶剂诱导背景荧光，而过量无机盐会触发脱水相分离析出（`600 nm` 浊度上升）及高粘聚合物局部浓度分层。科学问题：如何结合无聚合物溶剂空白扣除与浊度相界质控，区分“助溶剂极性假峰”与真实的混合胶束疏水核增溶？ |

---

## 本地运行（统一入口 `scripts/run_bench.py`）

```bash
export PATH="/opt/homebrew/bin:$HOME/.local/bin:$PATH"

# 1. 构建本地基础镜像（直接打包仓库内置 labscriptai-ot/）并生成任务包
python3 scripts/build_tasks.py
docker build -t sciot-bench-base:0.4.0 -f docker/Dockerfile.base .

# 2. 通过内置 labscriptai-ot 入口运行 3 轮参考解（Oracle）
python3 scripts/run_bench.py --agent oracle

# 3. 通过内置 labscriptai-ot 入口评测智能体（附加 --bare 可运行卸载 labscriptai-ot 的裸跑对照）
CODEX_FORCE_AUTH_JSON=true python3 scripts/run_bench.py --agent codex --model openai/gpt-6.2-astra
OPENAI_BASE_URL="https://<endpoint>/v1" OPENAI_API_KEY="<key>" python3 scripts/run_bench.py --agent codex --model deepseek-v4.1-flash
OPENAI_BASE_URL="https://<endpoint>/v1" OPENAI_API_KEY="<key>" python3 scripts/run_bench.py --bare --agent codex --model deepseek-v4.1-flash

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
| `codex` (`gpt-6.2-astra` 裸跑，未接 `labscriptai-ot`) | `25%` (1/4) | `100.00` | `100.00` | `22.53` | [`codex-gpt-6.2-astra-bare.json`](results/codex-gpt-6.2-astra-bare.json) |
| `codex` (`deepseek-v4.1-flash` 裸跑，未接 `labscriptai-ot`) | `0%` (0/4) | `25.00` | `85.83` | `0.00`（平均阻断项由 `2.75` 升至 `3.25`/题，`R03` 新增 `C1` 与 `P2` 溢孔） | [`codex-deepseek-v4.1-flash-bare.json`](results/codex-deepseek-v4.1-flash-bare.json) |
| 五组 API 合规但缺对照/单口诀消融 | `100%` (5/5) | `14.19` | `20.99` | `19.86`（最高 `33.87 < 35`） | [`ablation-audit.json`](results/ablation-audit.json) |
| 四类无推理基线（`zero / midpoint / random / default`） | — | — | — | `0.00 / 7.25 / 15.37 / 10.45`（最高单题 `26.97 < 50`） | [`baselines-audit.json`](results/baselines-audit.json) |
| `nop`（零实验基线） | `0%` (`L1/R2` 阻断) | `0.00` | `0.00` | `0.00` | [`nop.json`](results/nop.json) |

---

## 致谢与引用（Citation）

本仓库内置并使用 [LabscriptAI OT (`KRATSZ/labscriptai-ot`)](https://github.com/KRATSZ/labscriptai-ot) 作为智能体入口 Harness 与 `LogicPass` 安全校验层。使用本基准或相关执行层发表研究成果时，请按 LabscriptAI Research Citation License v1.0 引用：

> Gao, Yuan et al. *"Autonomous Liquid-handling Robotics Scripting for Accessible and Responsible Protein Engineering."* bioRxiv, 2025. DOI: [10.1101/2025.09.30.679666](https://doi.org/10.1101/2025.09.30.679666)
