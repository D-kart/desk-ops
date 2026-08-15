---
name: desk-ops
description: 投研台值班室 —— VC/PE 投研台的日常事务中枢。读项目底档（deal.yaml）换视角呈现，覆盖五个场景：行业动态早报、待办提醒与勾销、团队周报月报草稿、合伙人看板（按阶段/按人/按停滞时长三视角）、FA 与中介机构管理。核心定位是底档的视图层——只做取、拼、排、呈现，不做任何分析判断。配合定时自动化可实现每早早报、每日待办巡检、每周五周报草稿。触发词：早报、投研早报、今天有什么、待办、我今天该干什么、待办提醒、逾期、周报、月报、周报草稿、看板、项目看板、合伙人看板、整体情况、pipeline 情况、谁手上项目多、停滞项目、FA 管理、中介机构、渠道贡献、投研台、值班室、desk ops。
description_zh: 投研台值班室 · 早报待办周报看板
description_en: VC desk operations — digest, todos, reports, dashboard
license: MIT
compatibility: 纯 Markdown 技能 + Python 脚本；需 VC-Desk 底档环境；兼容 Claude Skills / WorkBuddy / OpenClaw / Hermes / SkillHub。
metadata:
  chinese-name: 值班室.skill
  author: OPC-Studio
  version: 1.0.0
  category: finance-investment
  layer: L2-business
  depends-on:
    - vc-deal-schema
    - news-radar
  target-platforms:
    - claude-skills
    - workbuddy
    - openclaw
    - hermes
    - skillhub
  mcp-server: none
  tags:
    - venture-capital
    - deal-pipeline
    - task-management
    - reporting
    - dashboard
spec: agentskills.io/v1
---

# 值班室.skill · desk-ops

> 早上告诉你外面发生了什么，随时告诉你自己该干什么，周末替你把周报写完。

---

## 1. 定位的硬约束（先说这条，最容易做错）

**我是项目底档（`deal.yaml`）的视图层，不产生任何新的一手数据。**

| 允许 | 禁止 |
|---|---|
| 读底档与 config，换视角呈现 | 自己维护一份项目数据 |
| 调 `news-radar` 抓外部动态 | 自己判断项目该不该投 |
| 勾销待办、改待办状态 | 自己新建项目档案（那是 `deal-sourcing` 的活）|
| 汇总统计、排序、分组 | 做深度分析（那是另外三个 skill 的活）|

**判定口诀：如果一个功能需要「分析」，它就不属于我。我只做取、拼、排、呈现。**

具体禁区：
- ❌ 不评价项目好坏（"这个项目不错""建议加注"）
- ❌ 不给 FA 评级（不写"优质 FA""劣质渠道"）
- ❌ 不评价团队成员绩效
- ❌ 不替用户写周报里的观点判断

---

## 2. 五个场景（路由表）

| 用户意图 | 加载文件 | 产出 |
|---|---|---|
| 今天有什么 / 早报 / 行业动态 | `references/01-daily-digest.md` | `reports/daily/<日期>-早报.md` |
| 我今天该干什么 / 待办 / 逾期 / 勾销 | `references/02-todo.md` | **直接对话输出，不建文件** |
| 周报 / 月报 | `references/03-weekly.md` | `reports/weekly/<期间>-周报.md` |
| 看板 / 整体情况 / pipeline 情况 | `references/04-dashboard.md` | `reports/dashboard/<日期>-看板.html` |
| FA / 中介 / 渠道贡献 | `references/05-fa.md` | `reports/fa/<期间>-FA贡献.md` |

定时化配置见 `references/06-automation.md`。

---

## 3. 数据来源（只读这些，不另建数据）

| 来源 | 用途 |
|---|---|
| `deals/*/deal.yaml` | 全部场景的底账 |
| `config/watchlist.yaml` | 早报的关注赛道与对标机构 |
| `config/contacts.yaml` | FA / 中介联系人 |
| `config/funds.yaml` | 看板按基金分组（可选）|
| `news-radar` | 早报的外部信号抓取 |

**底档字段约定**（来自 VC-Desk L0 契约，不可自行扩展）：

- `stage`：sourcing 挖掘中 / pipeline 在跟 / dd 尽调中 / ic 投委会 / invested 已投 / passed 已放弃 / exited 已退出
- 金额统一存**元** + 科学计数法（`6.0e7` = 6000 万），展示时转万/亿
- `currency`：CNY / HKD / USD 严格区分
- `next_actions[].status`：open / done / dropped
- `next_actions[].priority`：critical / high / mid / low
- `risk_flags[].level`：high / mid / low
- `updated_at`：末次变更日，看板据此算停滞天数
- **未披露一律 `~`，绝不填 0**

---

## 4. 通用工作流（4 步）

### Step 1 · 定位底档根目录
找到含 `deals/` 与 `config/` 的 VC-Desk 根目录。找不到就问用户，不要猜。

### Step 2 · 读取并校验
用 `scripts/desk.py` 或等效 yaml 读取。
**解析失败的底档必须报错点名，不许静默跳过**——跳过会让统计少算项目。

### Step 3 · 按场景组织视图
加载对应 reference，严格按其中的排序规则与上限执行。

### Step 4 · 输出
- 待办场景：对话直出，不建文件
- 其余场景：写入 `reports/` 对应子目录
- **无内容时不输出空文件**（automation 场景尤其重要）

---

## 5. 硬性规则（不可妥协）

1. **不做分析判断**。见第 1 节禁区。
2. **早报 ≤15 条**，"跟我们有关的"排最前。超 15 条宁可漏掉次要的。
3. **待办四档排序**：逾期 → 今天到期 → 三天内 → 其他。逾期 >7 天额外标出并询问是否改期或放弃。
4. **周报的判断位留空**为 `〔待补充你的判断〕`，不替用户写观点。
5. **看板停滞判定**：距 `updated_at` >14 天标黄，>30 天标红。
6. **FA 表只出转化事实**，不做评级。
7. **automation 无事可报不发空消息**，不许输出"今日无新增"这类噪音。
8. **不对外发送**。早报、周报都是草稿，发给谁由用户决定。
9. **中国金融惯例**：涨红跌绿；货币 ¥；港美股写 HKD / USD。
10. **金额口径**：底档数据多未经审计，展示时保留原始限定语。

---

## 6. 资产目录

```
desk-ops/
├── SKILL.md
├── README.md
├── CHANGELOG.md
├── GLOSSARY.md
├── LICENSE
├── assets/
│   ├── design-tokens.css           ← 看板视觉令牌
│   ├── page-shells/
│   │   └── dashboard-shell.md      ← 看板三视角骨架
│   └── templates/
│       ├── daily-digest.md         ← 早报模板
│       ├── weekly-report.md        ← 周报模板
│       └── fa-contribution.md      ← FA 贡献表模板
├── scripts/
│   └── desk.py                     ← 底档读取与视图生成
└── references/
    ├── 01-daily-digest.md
    ├── 02-todo.md
    ├── 03-weekly.md
    ├── 04-dashboard.md
    ├── 05-fa.md
    ├── 06-automation.md
    └── case-studies/
        └── case-template.md
```

---

## 7. 在 VC-Desk 矩阵中的位置

```
L3 编排层    vc-desk
L2 业务层    deal-sourcing · deal-execution · portfolio-watch · desk-ops ←── 我
L1 工具层    news-radar · fin-forensics
L0 契约层    vc-deal-schema（deal.yaml）
```

| 组件 | 关系 |
|---|---|
| `vc-deal-schema` | 我的全部数据来源。我读，也写 `next_actions[].status` |
| `news-radar` | 我调它做早报抓取 |
| `deal-sourcing` | 它建档，我呈现。我不建档 |
| `portfolio-watch` | 它判风险，我只显示已有 `risk_flags` 数量 |
| `deal-execution` | 无直接依赖 |

---

## 8. 触发示例

- "今天有什么值得看的" → 场景 A 早报
- "我今天该干什么" → 场景 B 待办
- "把 XX 那个财务模型的事标完成" → 场景 B 勾销
- "这周周报帮我起个草" → 场景 C
- "现在整体什么情况" / "谁手上项目最多" → 场景 D 看板
- "这季度哪些 FA 推得多" → 场景 E

---

*OPC-Studio · VC-Desk 业务层 · v1.0.0*
