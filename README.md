<div align="center">

# `math-modeling-frontier`

**面向新一代旗舰模型的极简双层数模竞赛工程 Skill（v2.4）**
*Rule #0 First · Substantive Math & Narrative · O(1) Relay & Catchup · Wave Parallelism · Evidence-Before-Claim · Zero-Transcription LaTeX*

[![CI](https://github.com/monesy231/math-modeling-frontier/actions/workflows/ci.yml/badge.svg)](https://github.com/monesy231/math-modeling-frontier/actions/workflows/ci.yml)
[![License: MIT](https://img.shields.io/badge/License-MIT-2B4C7E.svg)](./LICENSE)
[![Core Protocol](https://img.shields.io/badge/SKILL.md-56_Lines-009E73.svg)](./.agents/skills/math-modeling-frontier/SKILL.md)
[![Relay Memory](https://img.shields.io/badge/Relay_Memory-O(1)_%E2%89%A480_Lines-D95F02.svg)](#2-o1-分层接力记忆与零-token-断点恢复跨模型切换不失忆不爆上下文)
[![Works With](https://img.shields.io/badge/Agents-Antigravity%20%7C%20Codex%20%7C%20Claude%20Code%20%7C%20Cursor-7570B3.svg)](#五-一键安装与本地自测)

</div>

---

## 为什么做这个 Skill？（给旗舰模型摘掉“辅助轮”）

市面上绝大多数高星数模 Skill，本质是在给上一代弱模型打补丁：动辄几千行保姆式 SOP、硬编码“评价题必用熵权法+TOPSIS”的套路表。把这套紧箍咒套在当代顶级推理模型上，**不仅白白吃掉上下文，还会把模型原生的数学直觉和创新上限反向锁死**。

而直接裸跑顶级模型打 72–99 小时数模竞赛，又必然踩中四个真实痛点：
1. **死磕单题卡死全局**：遇到非凸优化不收敛或病态求解器，反复修到第 8 遍把后面几问拖烂尾；
2. **通篇防御废话或“审计日志化”**：要么在摘要和结果段疯狂自我捅刀，要么把微观校验过程（`LOO-45`、`2×2` 析因、补丁探针）写成流水账，丢掉摘要叙事张力、正文数学推导厚度与文献参数依据；
3. **重工程轻正文 / 180 页代码倾倒**：把全套画图/排版/打包脚本一股脑倾倒入 PDF 附录，却忽视题面本身的核心提问与正规竞赛排版规范；
4. **长程漂移与“手抄幻觉”**：切模型忘上下文、半夜改代码重跑后论文里残留旧数字、默认 Matplotlib 廉价丑图、匿名/查重低级失误。

**`math-modeling-frontier` v2.4 的核心哲学：**
> **以“题目要求、官方规则与问题回答”为最大优先（Rule #0），将 99% 建模创造力还给旗舰模型；融合 GitHub 高星 Agent 工作流工程范式（`superpowers`、`planning-with-files`、`get-shit-done`、`compound-engineering`、`gstack`、`agentskills.io`），把防卡死、零 Token 断点恢复、Wave 并行、反借口铁律、洁净支撑包打包审计与“摘要叙事张力 + 数学推导厚度 + 参数文献依据 + 精简附录”全部压进 56 行极简协议与 6 个有完整 E2E 测试与 CI 保障的 Python 脚本。**

---

## 一、 架构全景与大刊级出图实拍

<p align="center">
  <img src="./assets/workflow_pipeline_showcase.png" alt="Dual-Tier Frontier Mathematical Modeling Workflow" width="96%" />
</p>

> 上图直接由内置 [plot_style.py](./.agents/skills/math-modeling-frontier/scripts/plot_style.py) 的 `plot_pipeline_diagram()` 矢量渲染生成——零 AI 生图乱码，可直接作为论文 **Figure 1 整体技术路线图**。

<p align="center">
  <img src="./assets/nature_3panel_showcase.png" alt="Nature/Science 3-Panel Publication Showcase" width="96%" />
</p>

> 上图为 `python plot_style.py --self-test` 一键生成的 *Nature/Science* 双栏（`7.2 in`）三联图实拍：粗体 `a, b, c` 面板标识、纯黑 `#000000` 坐标与轴线、无框图例、95% CI 置信带、灵敏度龙卷风图、零中心自动反色 `RdBu_r` 热力图，支持中英文一键切换。

---

## 二、 八大核心亮点（v2.4 实质学术力 × 高星工作流工程范式）

### 0. 最高优先级原则（Rule #0）与 `agentskills.io` CSO 触发规范
- **`00_problem/` 绝对压倒一切通用默认**：无论是正文与附录的分开页限、纯黑白排版还是彩色要求、支撑包是否禁止附带原题原始数据，还是某道小问指定的指标口径，**均以 `00_problem/` 实时提取规则为最高准绳**。
- **CSO 触发型 Frontmatter（防跳过正文陷阱）**：借鉴 `obra/superpowers` 与 `agentskills.io` 规范，`SKILL.md` 的 YAML `description` 仅写中英双语触发条件（`MCM/ICM`、`CUMCM`、`APMCM`、`数模竞赛`、`MM Step 1–6`、`MM Catchup`、`MM Compound`），**绝不在摘要中剧透内部流程**，避免模型偷懒跳过协议正文；并配备完整 `license` / `compatibility` / `metadata.version`。
- **`Prompt Sub-Question & Requirement Traceability Checklist`**：在 `00_plan.md` 强制建立“题面明示/隐含子问题 → 模型/指标 → 正文小节 → 核验状态”全链路对照表，防止沉迷工程自证而跑偏或漏答核心赛题。

### 1. 旗舰思考 × Wave 并行执行 × 三透镜红队审查（零负担 `MM Step 1–6`）
- **旗舰 `[F]` 零负载裸跑**：`MM Step 1` 与 `MM Step 4` **不加载任何额外参考文件**，只看 56 行 `SKILL.md`，彻底释放原厂高智商。
- **Step 3 Wave 分波并行 & 独立文件归属（借鉴 GSD）**：在 `00_plan.md` Sec. 5 按依赖波次（`W0` EDA → `W1` 主升级/基线对比 → `W2` 互不冲突的消融/压力/时间切分并行扫描 → `W3` 同步指标与出图）划分独立脚本与指标文件，支持干净上下文子 Agent 并行执行，每过一波即做一次原子 `git commit`。
- **三透镜独立对抗审查（借鉴 `compound-engineering`）**：`Gate R`（Step 4）与 `Gate W-Audit`（Step 6）按 **Lens A 题面与赛规 / Lens B 数学推导与参数溯源 / Lens C 复现统计与 PDF 视觉工艺** 三条正交视角审查（支持只读子 Agent 并行，或单会话分轮隔离），杜绝“自己夸自己过关”。

### 2. O(1) 分层接力记忆与零 Token 断点恢复：跨模型切换不失忆、不爆上下文
| 温度层 | 文件 | 读写规则 | 为什么永远不膨胀？ |
| :--- | :--- | :--- | :--- |
| **热层 (HOT)** | `handoff.md` | **每次切模型唯一必读文件** | **默认硬上限 ≤ 80 行（支持 `--max-lines`），每次交接直接覆写**，并由 `audit_paper.py --check-handoff` 校验行数、禁贴代码块与指针真实性。 |
| **基准层 (CANONICAL)** | `00_plan.md` | 按需读对应小节 | 存动态提取赛制红线（`--plan` 硬拦截未清除占位符）、**题面问题对照清单**、`Q1→Qn` **数学推导主脊**、**3 级参数/权重溯源表**、Wave 任务验收矩阵与门禁状态。 |
| **冷层 (COLD)** | `01_log.md` | **默认绝不加载**（只追加） | 存 EDA 统计细节、**真实文献 DOI/URL 与数据出处**、熔断档案与 **赛内/赛后复用教训表（Compound）**，排错或写文献时按需检索。 |
| **零拷贝指针 + 落盘规则** | `03_outputs/metrics/` & `figs/` | 仅传路径与一行指标 | 严禁粘贴大表/代码；借鉴 `planning-with-files` 2-Action 原则，每 2 次读数据/查文献/看图后立即将精确结论落盘至 `01_log.md`/`00_plan.md`。 |
| **零 Token 恢复 & 倒推门禁** | [session_catchup.py](./.agents/skills/math-modeling-frontier/scripts/session_catchup.py) | 崩溃/压缩/交接前运行 | 0.2 秒扫磁盘与 `git status` 输出 O(1) 现状面板；`--gate 1..6` 按**目标倒推（Goal-Backward）**校验真实磁盘产物与新鲜度，未达标返回退出码 `2`。 |

### 3. 四大实质写作与推导硬校准（告别“高工程分、低学术观感”）
经过多轮真题盲审打磨，自 v2.0 起在 [writing.md](./.agents/skills/math-modeling-frontier/references/writing.md)、[audit.md](./.agents/skills/math-modeling-frontier/references/audit.md) 与 [audit_paper.py](./.agents/skills/math-modeling-frontier/scripts/audit_paper.py) 中同步落地四项实质标准（**Stage 2 自动信号 + 5 轴评分表**）：
1. **摘要四拍叙事张力（`ABS-ARC` / `[ABSTRACT_AUDIT_CLUTTER]`）**：禁止把摘要写成审计报告流水账（堆砌 `LOO-expID 45`、`2×2` 析因、Holm 微观参数或 `"assumed function / candidate for field testing"`）；强制采用 **“核心冲突立意 → 统一机理主线+旗舰量化成果 → 紧凑稳健性包络 → 明确可落地决策”** 四拍结构。
2. **正文数学推导厚度（`MATH-DEPTH` / `[THIN_MATH_DERIVATION]`）**：禁止“丢一个孤立公式+二十行 CV 刷分表”或零公式建模节；要求每道核心题遵循 **“第一性原理 → 分步推演至编号控制方程/似然/目标 → 解析性质/可识别性/闭式推论 → 求解收敛判据”** 四步弧线，`audit_paper.py` 自动盘点正文各节显示公式数量。
3. **权重与物理参数 3 级文献溯源（`PARAM-GROUND` / `[UNGROUNDED_PARAM_WEIGHT]`）**：严禁无依据的魔数公式（如手拍指数或任意效用权重）；所有权重与物理参数必须明确标定为 **Tier 1 数据识别**（MLE/CV/CRITIC 附 SE/CI）、**Tier 2 物理定律/真实文献引用**（`\cite{...}` 记录于 `01_log.md`）或 **Tier 3 边界情景先验**（附带单纯形/敏感性扫面证明排序不变性）。
4. **精简策划型 PDF 附录（`APP-LEAN` / `[APPENDIX_BLOAT]` / `[APPENDIX_BOILERPLATE_CODE]`）**：PDF 附录默认精选 **1 页复现清单 + 扩展证明/表 + 核心建模求解模块**（除非 `00_problem/` 明示要求全源码附入论文）；将 `build_report.py`、`plot_style.py`、`package_support.py`、`audit_paper.py` 等工程脚手架与完整可运行工程留在独立 **支撑包 ZIP**（并按赛规剔除官方原题与原始数据）。

### 4. 3-Strike 根因阶梯、反借口铁律与 `AUTO-FIX / ASK` 分流
- **3-Strike 根因调试阶梯 + 赛内复利**：全题 Baseline 贯通前禁止单问死磕；排错严禁原地微调复试（**Strike 1** 最小复现+单点根因修复 → **Strike 2** 结构/算法换道 → **Strike 3** 审视数据/模型前提与小规模解析校验 → **禁止第 4 次**，交回 `[F]` 按 `L1 → L2 → L3` 降级），并将根因沉淀进 `handoff.md` 的 `Do-Not-Repeat` 与 `01_log.md` 复用教训表。
- **证据优先铁律 & 5 条反借口对照表（借鉴 `superpowers`）**：`IDENTIFY → RUN fresh → READ full output & exit code → CITE artifact → PASS`，当场拦截“只改了一行不用重跑审计 / Baseline 太简单直接跳过 / 这个权重是常识不用引用 / 上一轮说过了”等高频偷懒话术。
- **机械直修 vs. 人工升级分流 + 破坏性命令防线（借鉴 `gstack`）**：`sync_metrics` 同步、图例重叠、CSV BOM、断链等机械问题直接 `AUTO-FIX` 并重验；选题、Strike-3 降级、核心权重/范围取舍与 `<8h` 压缩交付则给出 A/B/C 权衡请求确认。严禁 `git reset --hard` 或无副本修改已封存交付物。
- **单源配置 & 零手抄同步**：超参调优结果从唯一配置源传遍所有重抽样（禁静默回退默认值）；[sync_metrics.py](./.agents/skills/math-modeling-frontier/scripts/sync_metrics.py) 自动生成 `generated_metrics.tex`（全深度数组 `NaN/Inf` 校验 + 中文键唯一 ASCII 宏）与 Booktabs 三线表，配合 `audit_paper.py` 新鲜度/孤儿表门禁彻底杜绝旧数漂移。

### 5. 大刊科研审美 & 纯黑正式竞赛排版双模态
- **默认正式竞赛纯黑学术排版（`DOCUMENT_PALETTE_MONOCHROME`）**：正文/Word/TeX 默认纯黑 `#000000` 字体与 Booktabs 三线表、纯白 `#FFFFFF` 底色，零装饰色块；交互式 HTML 看板或现代技术报告可选用 `DOCUMENT_PALETTE`（Charcoal-Ink + Oxford Slate-Navy）。
- **图件代码防重叠与纯黑白灰度双切换（`plot_style.py`）**：坐标轴/刻度/面板字母统一纯黑 `#000000`，支持 `apply_academic_style(..., monochrome=True)` 一键切为纯黑白灰度+线型循环（适配强制黑白图赛规），内置 `plot_with_ci()`、`plot_delta_bars()`、`plot_tornado()`、`plot_diverging_heatmap()`、`plot_pipeline_diagram()`、`group_close_points()`，且 `check_figure_layout()` 自动检测 **图例越界裁剪与标注撞图例**。

### 6. 实战淬炼的自动化红队、洁净支撑包 ZIP 与真 LaTeX 编译 CI（v2.4 实战增强）
- **一键洁净支撑包打包与预检防漏（`package_support.py` + `--check-zip`）**：自动打包可运行源码、清洗数据、图表与交付表并生成逐字节可复现 ZIP 与无痕 `README_REPRO.md`；采用临时文件原子落盘防止超限残包，内置与终审一致的打包前预检（`[PREFLIGHT FAIL]`）及 **CRLF/LF 双 SHA-256 哈希级原始数据自动剔除**，支持 `--max-mb` / `--max-zip-mb` 容量上限门禁。
- **BibTeX 引用闭合、多文件 `\input` 展开、`\Val*` 宏接线与 PDF `??`/`[?]` 未解引用硬拦截**：自动展开多文件 LaTeX（`\input{sections/...}`）进行跨文件引用、推导厚度与附录审计；核查所有 `\cite{...}` 是否在 `.bib` / `\bibitem` 中定义（智能剥离行内未转义 `%` 注释，保留 `\%` 与 `\url{...%20...}`），校验所有 `\Val*` 指标宏接线与 JSON/CSV 全链路 `NaN/Inf` 拦截，并在终稿 PDF 页面硬拦截 `Table ??` / `Fig. ??` / `[?]`（`[PDF_UNRESOLVED_REF_OR_CITE]`）。
- **`--body-start-page` & `--max-appendix-pages` + 分节精准附录代码豁免**：按正式竞赛规范精准区分封面/目录/正文/附录页码（兼容单行带标题附录头）；自动识别附录源码清单节并在进入后续非代码附录节时自动恢复公式与未解引用扫描。
- **全平台 UTF-8-BOM 免疫 + AST 级核验器审计 + 目标倒推门禁**：全套 6 个脚本对 Windows 记事本/PowerShell `utf-8-sig` BOM 100% 零报错兼容（同时保留交付 CSV 的 `--strict-csv` BOM 拦截）；用 Python `ast` 核查 `verify.py` 跨行 `zip(..., strict=True)`；`session_catchup.py --gate 1..6` / `--refresh-handoff` / `--compound` 提供跨目录路径解析、损坏接力包自愈与赛后复利总结。
- **全链路 CI（Ubuntu 真编 `pdflatex` + Windows 矩阵）**：[tests/test_e2e_pipeline.py](./tests/test_e2e_pipeline.py) 覆盖 18 组端到端正反用例（含 CSO 契约、支撑包原子打包与自锁回归、多文件 LaTeX、全原语纯黑白出图、PDF 分节附录、BOM 免疫与 6 级倒推门禁自检）。

---

## 三、 横向对比

| 维度 | 直接裸跑顶级模型 | 传统重型数模 Skill | `math-modeling-frontier` v2.4 |
| :--- | :--- | :--- | :--- |
| **规则优先级与建模自由度** | 0 约束，易漏答核心小问 | 数千行 SOP + 套路表，锁死上限 | **Rule #0 赛题/规则压倒一切 + 56 行极简协议 + CSO 触发**，旗舰思考期零参考负载 |
| **实质学术深度与叙事张力** | 易写流水账或魔数拍脑袋 | 堆砌套话，缺严格证明 | **4 拍摘要 + 4 步推导弧线 + 3 级参数文献溯源 + 精简策划型附录** |
| **切模型记忆与防卡死机制** | 上下文腐烂、死磕单题 | 粘贴大段日志爆窗口 | **O(1) `handoff.md` 自愈 + `session_catchup.py` 零 Token 恢复/倒推门禁 + Wave 并行 + 3-Strike 阶梯** |
| **数据一致性与红队终审** | 手抄旧数、支撑包误塞原题与内部日志 | 无测试无 CI，正则易误报 | **零手抄宏/BibTeX/多文件 TeX 校验 + SHA-256 洁净支撑包 ZIP + 三透镜红队 + 18 组 CI E2E 测试** |

---

## 四、 仓库结构

```text
.
├── .github/workflows/ci.yml                             # GitHub Actions 跨平台 CI（Ubuntu + Windows, Py3.11/3.12）
├── tests/test_e2e_pipeline.py                           # 全链路自动化测试（18 组正反用例 + CSO/ZIP/多文件TeX/BOM + 真 LaTeX 编译）
├── assets/                                              # README 实拍效果图（均由内置 plot_style.py 生成）
├── .agents/skills/math-modeling-frontier/
│   ├── SKILL.md                                         # [56行] 主控：CSO 触发、Rule #0、O(1) 接力、Wave 并行、3-Strike 与反借口铁律
│   ├── references/
│   │   ├── visual.md                                    # [11行] 仅 Step 3 加载：Nature/Science 纯黑/灰度切换、图例防撞与 PNG 落盘核查
│   │   ├── writing.md                                   # [47行] 仅 Step 5 加载：Rule #0、4 拍摘要、推导弧线、3 级参数溯源、精简附录与打包
│   │   └── audit.md                                     # [42行] 仅 Step 6 加载：三透镜独立两阶段红队终审 + 5 轴评分表 + AUTO-FIX/ASK 分流
│   └── scripts/
│       ├── init_project.py                              # 一键建目录、Rule #0 问题对照表、Wave 验收矩阵、复利教训表与 raw 封条
│       ├── session_catchup.py                           # 零 Token 断点恢复、`--refresh-handoff` 自愈、`--gate 1..6` 与 `--compound` 复盘
│       ├── plot_style.py                                # Nature/Science 绘图、彩色/纯黑白双模、图例防撞与散点聚类原语库
│       ├── sync_metrics.py                              # JSON/CSV → LaTeX 数值宏与 Booktabs 三线表零手抄同步（全深度禁 NaN）
│       ├── package_support.py                           # 逐字节可复现洁净支撑包 ZIP 生成（打包前预检 + 双哈希剔除原数据）
│       └── audit_paper.py                               # v2.4 终审：多文件 TeX、分页限、BibTeX/宏接线、PDF ??/[?]、`--check-zip` 与 PDF 转 PNG
├── LICENSE
└── README.md
```

---

## 五、 一键安装与本地自测

### 安装到全局（Antigravity / Codex / Claude Code / Cursor）
```powershell
# Windows PowerShell（Antigravity 全局 skills 目录，支持首次安装与覆盖升级，防嵌套目录）
$dst = "$env:USERPROFILE\.gemini\config\skills"
New-Item -ItemType Directory -Force $dst | Out-Null
if (Test-Path "$dst\math-modeling-frontier") { Remove-Item -Recurse -Force "$dst\math-modeling-frontier" }
Copy-Item -Recurse -Force ".\.agents\skills\math-modeling-frontier" "$dst\math-modeling-frontier"
```
```bash
# macOS / Linux（按需替换为 ~/.claude/skills 或 ~/.codex/skills，支持首次安装与覆盖升级）
mkdir -p ~/.gemini/config/skills && rm -rf ~/.gemini/config/skills/math-modeling-frontier && cp -r .agents/skills/math-modeling-frontier ~/.gemini/config/skills/
```

### 运行全链路自测（确认本机可用）
```bash
python -m unittest discover -s tests -v
```

---

## 六、 开赛即用的 1 行极简切换口令（告别粘贴长提示词）

把本次比赛最新要求文件和原始数据放进 `00_problem/` 与 `01_data/raw/` 后，每切换一个会话只需粘贴 **1 行**（`handoff.md` 末尾也会自动给出下一棒口令）：

| 步骤 | 推荐模型 | 1 行启动口令（直接复制） | 自动行为与门禁 |
| :--- | :--- | :--- | :--- |
| **断点恢复** | 任意 | `使用 math-modeling-frontier 执行 MM Catchup` | 零 Token 运行 `session_catchup.py .` → 扫 `handoff.md`、`00_plan.md`、磁盘产物与 `git status` |
| **Step 0→1** | `[F]` 旗舰 | `使用 math-modeling-frontier 执行 MM Step 1（先初始化并从 00_problem/ 提取最新规则）` | 提规、建问题对照表、EDA、推导主脊与 Wave 验收表 → 过 `--gate 1` 停在 **Gate M** |
| **Step 2** | `[W]` 主力 | `使用 math-modeling-frontier 执行 MM Step 2` | 读 `handoff.md` → 清洗、单源配置与全题 Baseline → 过 `--gate 2` + 原子提交 **Gate P1** |
| **Step 3** | `[W]` 主力 | `使用 math-modeling-frontier 执行 MM Step 3` | 加载 `visual.md` → Wave 1/2/3 分波并行消融、同步与出图 → 过 `--gate 3` 达 **Gate P2** |
| **Step 4** | `[F]` 旗舰 | `使用 math-modeling-frontier 执行 MM Step 4` | 零参考负载三透镜总审 → 核查题面覆盖、推导厚度、文献溯源与边界 → `--gate 4` **Gate R** |
| **Step 5** | `[W]`/`[F]` | `使用 math-modeling-frontier 执行 MM Step 5` *(新开干净窗口)* | 仅加载 `writing.md` → 4 拍摘要 + 推导正文 + 精简附录 + 单源构建 PDF → `--gate 5` |
| **Step 6** | `[F]` 旗舰 | `使用 math-modeling-frontier 执行 MM Step 6` *(另开只读窗口/换另一旗舰)* | 仅加载 `audit.md` → `audit_paper.py` + `--gate 6` → 三透镜 Stage 1 + 5 轴 Stage 2 封存 |
| **赛后复利** | `[F]` 旗舰 | `使用 math-modeling-frontier 执行 MM Compound` *(可选)* | 将 `01_log.md` 与 Step 6 经验沉淀为跨赛复用检查项，越打越快越稳 |

> **可选自动化 Hook（Claude Code / Cursor / Antigravity）**：可直接将 `python <SKILL_DIR>/scripts/session_catchup.py .` 配到 `SessionStart` 钩子，或将 `python <SKILL_DIR>/scripts/session_catchup.py . --gate <N>` 配到阶段完成检查，实现崩溃/压缩后自动零 Token 恢复。

---

## 许可协议

本项目基于 [MIT License](./LICENSE) 开源。
