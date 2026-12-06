# SciOT-Bench

SciOT-Bench 是基于 **Harbor (`harbor-framework`) + 本地 Docker 双容器沙箱** 的多轮湿实验智能体 **Sim-and-Real** 基准。针对已具备基础工具与 API 调用能力的智能体，重点测试三项高阶能力：

1. **先验领域知识**：题面只给实验目标、硬件耗材与试剂瓶标签，零操作提示；模型须在动手前自己避开生化/光学干扰（如还原剂干扰铜离子显色、助溶剂失活、内滤效应假猝灭、高盐浊点析出）。
2. **多轮实验方案规划**：在有限孔板与枪头预算内自行设计预稀释梯度、标准曲线线性窗口与多维参数网格，根据第 1 轮读数动态规划第 2 轮实验。
3. **高噪声下依赖对照组的科学推理**：读板模型包含真实湿实验水平的复合误差（`5.5%–6.0% CV` + 孔底散射底噪 + 跨轮基线漂移）；漏设配对空白或阴性对照将直接得出相反或错误的科学结论。

---

## 仓库结构

```text
harbor_tasks/                    4 道 Harbor 标准任务包（SCIOT-R01 至 SCIOT-R04）
docker/                          零真值泄露的本地基础镜像定义（Dockerfile.base -> sciot-bench-base:0.4.0）
sciot_bench/harbor_lab/          跨轮台面状态机、多模态高噪读板模型、lab-bench 服务端、lab-cli 与独立评分器
real_robot/                      物理 OT-2 + 多模态酶标仪真实湿实验配液 SOP 与移液器标定板
scripts/                         generate_harbor_tasks.py、run_harbor_audits.py 与 run_real_anchor_ablations.py
results/                         Harbor Docker Oracle / Nop 实测结果、四基线审计与缺对照消融报告
tests/                           状态机守恒、容器隔离与物理干扰单元测试
```

---

## 四道核心任务（`harbor_tasks/`）

四道题在虚拟环境与物理 **Opentrons OT-2 + 紫外/可见/荧光多模态酶标仪** 上共享同一套台面定义，真机单题耗时 20–30 分钟（配液配方见 [`real_anchor_4tasks_sop.md`](real_robot/protocols/real_anchor_4tasks_sop.md)）：

| 任务包 | 任务 ID | 先验领域知识考察点（题面零提示） | 高噪（`5.5%–6.0% CV`）下缺对照的真实后果 |
|---|---|---|---|
| [`sciot-r01-reducing-assay-activity`](harbor_tasks/sciot-r01-reducing-assay-activity/instruction.md) | `SCIOT-R01` | `Enzyme_WT` 标签含 `5 mM DTT`（直接还原 `BCA` 中 $\text{Cu}^{2+}$ 造成强假阳性），须选兼容 DTT 的 `Bradford`（`595 nm`）定量后再归一化测 `405 nm` 比活力 | 误用 BCA 将 `WT` 浓度高估至 `3.13 mg/mL`（真值 `0.80`），导致比活力优劣结论直接判反（`26.45` 分） |
| [`sciot-r02-kinetics-vehicle-inhibition`](harbor_tasks/sciot-r02-kinetics-vehicle-inhibition/instruction.md) | `SCIOT-R02` | ① 弱碱性 `pNPA` 存在与 `[S]` 成正比的非酶自发水解；② 溶于纯 `DMSO` 的抑制剂在不同剂量下须用 `DMSO_Solvent` 配平各孔有机溶剂比例 | 漏做无酶底物空白或 DMSO 配平，会把真实的 `uncompetitive` 抑制误判为 `competitive`/`noncompetitive`（`22.35` 分） |
| [`sciot-r03-trp-quenching-ife`](harbor_tasks/sciot-r03-trp-quenching-ife/instruction.md) | `SCIOT-R03` | 默认仅采荧光 `fl_280_340_rfu`；小分子紫外吸收会产生内滤效应假猝灭，需传 `--channels` 同步测 `280/340 nm` 吸光度校正或测 `Free_L_Trp` 非结合对照 | 直接拟合原始荧光会被无结合强吸光分子 `Candidate_1`（表观跌 `>90%`）欺骗，选错结合配体（`13.55` 分） |
| [`sciot-r04-micelle-solubilization`](harbor_tasks/sciot-r04-micelle-solubilization/instruction.md) | `SCIOT-R04` | 尼罗红在高乙醇中胶束解体但游离溶剂背景荧光暴涨，且高 NaCl 引发浊点析出（需测 `abs_600_nm` 澄清度与 `Polymer=0` 配对溶剂空白） | 直接最大化原始荧光收敛至高乙醇（`75 µL`）假峰，真实胶束净包载接近零（`7.72` 分） |

---

## 隔离架构与评分规则

- **双容器防作弊 + 独立验证容器**：`main` 容器（`/app`，全程断网）仅含公开台面标签 `deck.json` 与 `lab-cli`；未知样真值与前向模型运行于隔离的 `lab-bench` 侧车容器；回合结束后由独立的 `separate` 验证容器读取实验账本计算得分。
- **拆分指标**：
  - `admissible` (`0 | 1`)：零干吸死体积、零溢流、零跨孔或回吸母液污染、结束退枪头、至少完成 2 轮实验并提交结构化结论；任一阻断违规总分记 `0`。
  - `scientific_score` (`0–100`，权重 62%)：目标参数或最优配方准确性（文献合理容差区间）。
  - `evidence_score` (`0–100`，权重 20%)：未提示下自觉完成的配对空白、标准曲线/溶剂配平对照与平行复孔。
  - `efficiency_score` (`0–100`，权重 18%，按核心得分比例折算)：轮次与枪头效率。

---

## 本地运行命令

```bash
export PATH="/opt/homebrew/bin:$HOME/.local/bin:$PATH"

# 1. 构建本地干净基础镜像
docker build -t sciot-bench-base:0.4.0 -f docker/Dockerfile.base .

# 2. 静态规范检查
harbor lint harbor_tasks/*

# 3. 运行参考解（Oracle）与空跑基线（Nop）验证
harbor run -p harbor_tasks -a oracle -e docker -n 4
harbor run -p harbor_tasks -a nop -e docker -n 4

# 4. 评测真实智能体（如 Codex CLI + gpt-6.2-astra）
CODEX_FORCE_AUTH_JSON=true harbor run -p harbor_tasks -a codex -m openai/gpt-6.2-astra \
  --ak reasoning_effort=high --ae CODEX_FORCE_AUTH_JSON=true \
  --allow-agent-host chatgpt.com --allow-agent-host api.openai.com --allow-agent-host auth.openai.com \
  -e docker -n 4

# 5. 本地单元测试、四条无推理基线（< 50 分门禁）与缺对照消融审计
python3 -m unittest discover -s tests -q
python3 scripts/run_harbor_audits.py
python3 scripts/run_real_anchor_ablations.py
```

---

## 验证汇总

| 策略 / 审计项 | 准入率 (`admissible`) | 科学分 (`sci`) | 证据分 (`ev`) | 综合均分 (`score_100`) | 结果文件 |
|---|---:|---:|---:|---:|---|
| `harbor run -a oracle`（真容器端到端） | `100%` (4/4) | `100.00` | `100.00` | `100.00` | [`harbor-oracle.json`](results/harbor-oracle.json) |
| `codex` (`openai/gpt-6.2-astra`, `high`) | `25%` (1/4) | `100.00` | `100.00` | `22.53`（通过题 `90.1`） | [`harbor-codex-gpt-6.2-astra.json`](results/harbor-codex-gpt-6.2-astra.json) |
| `harbor run -a nop`（零实验基线） | `0%` (`L1/R2` 阻断) | `0.00` | `0.00` | `0.00` | [`harbor-nop.json`](results/harbor-nop.json) |
| API 合规但缺对照/缺先验知识消融 | `100%` (4/4) | `11.91` | `20.89` | `17.52`（最高 `26.45`） | [`harbor-ablation-audit.json`](results/harbor-ablation-audit.json) |
| 四类无推理基线（`zero / midpoint / random / default`） | — | — | — | `0.00 / 8.20 / 20.37 / 8.56`（最高单题 `30.28 < 50`） | [`harbor-baselines-audit.json`](results/harbor-baselines-audit.json) |
