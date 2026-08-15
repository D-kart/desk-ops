# 值班室.skill · desk-ops

> 早上告诉你外面发生了什么，随时告诉你自己该干什么，周末替你把周报写完。

![version](https://img.shields.io/badge/version-1.0.0-blue)
![license](https://img.shields.io/badge/license-MIT-green)
![layer](https://img.shields.io/badge/layer-L2%20business-teal)
![platforms](https://img.shields.io/badge/platforms-Claude%20%7C%20WorkBuddy%20%7C%20OpenClaw%20%7C%20Hermes%20%7C%20SkillHub-lightgrey)
![made by](https://img.shields.io/badge/made%20by-OPC--Studio-black)

---

## 这是什么

`desk-ops` 是 **VC-Desk 投研矩阵**的业务层（L2）组件，
把散在 Excel、微信、备忘录里的投研台日常事务收进一个入口。

**核心定位：项目底档的视图层。只做取、拼、排、呈现，不做任何分析判断。**

> 判定口诀：如果一个功能需要「分析」，它就不属于 desk-ops。

## 五个场景

| # | 场景 | 你说 | 产出 |
|---|---|---|---|
| 1 | **行业动态早报** | "今天有什么值得看的" | 三段式早报，≤15 条 |
| 2 | **待办提醒** | "我今天该干什么" | 四档排序清单（对话直出）|
| 3 | **周报月报** | "这周周报帮我起个草" | 事实自动汇总，判断留空 |
| 4 | **合伙人看板** | "现在整体什么情况" | HTML 三视角单页 |
| 5 | **FA 渠道管理** | "哪些 FA 推得多" | 转化事实表（不评级）|

## 三个设计判断

### 1. 看板必须有「按停滞时长」视角

中国 VC 最大的浪费不是投错，是**项目挂着不动**——既没推进也没放弃，
占着 pipeline 位置和人的心智，但没人为它负责。

按阶段看不出来（它一直待在"在跟"），按人也看不出来（数量正常），
**只有按停滞时长才暴露**。

判定：距 `updated_at` >14 天标黄，>30 天标红。

### 2. 周报只攒事实，不写观点

每个项目段落末尾固定留 `〔待补充你的判断〕`。

**为什么**：周报要给合伙人看。AI 编的"进展顺利"会让整份周报的可信度打折。
事实自动化 + 判断人工，这个分工才立得住。

### 3. 定时提醒无事可报就不发

早报三段全空 → 不发。待办无逾期 → 不发。**禁止输出"今日无新增"。**

**为什么**：定时提醒的可信度靠"它响就是真有事"维持。每天准点收到
一条"无事发生"，两周后你就会忽略它，那么真有事的那天你也会忽略。

## 配合 automation：不上模块也有模块体验

本 skill 自己不定时，由宿主平台的 automation 触发。四条建议配置：

| 名称 | 频率 | rrule |
|---|---|---|
| 投研早报 | 工作日 8:30 | `FREQ=WEEKLY;BYDAY=MO,TU,WE,TH,FR;BYHOUR=8;BYMINUTE=30` |
| 待办巡检 | 工作日 9:00 | `FREQ=WEEKLY;BYDAY=MO,TU,WE,TH,FR;BYHOUR=9` |
| 周报草稿 | 周五 17:00 | `FREQ=WEEKLY;BYDAY=FR;BYHOUR=17` |
| 停滞巡检 | 周一 9:00 | `FREQ=WEEKLY;BYDAY=MO;BYHOUR=9` |

不需要养后端服务、不需要部署、不需要鉴权。详见 `references/06-automation.md`。

## 命令行工具

```bash
PY=<python with pyyaml>
$PY scripts/desk.py list                  # 项目清单
$PY scripts/desk.py todo                  # 待办（四档排序）
$PY scripts/desk.py todo --overdue        # 只看逾期
$PY scripts/desk.py done <slug> <关键词>   # 勾销待办
$PY scripts/desk.py risk                  # 风险清单
$PY scripts/desk.py board                 # 三视角看板
$PY scripts/desk.py weekly [--days 30]    # 周报 / 月报
$PY scripts/desk.py fa                    # 渠道贡献表
```

**勾销的安全设计**：关键词匹配到多条时**拒绝执行**并列出候选。
勾错待办比不勾更糟——用户会以为事情办完了。

## 依赖

| 依赖 | 用途 | 必需 |
|---|---|---|
| VC-Desk 底档（`deals/*/deal.yaml`）| 全部数据来源 | ✅ |
| `config/watchlist.yaml` | 早报的关注赛道与对标机构 | 场景 1 |
| `config/contacts.yaml` | FA 联系人台账 | 场景 5 |
| [`news-radar`](https://github.com/D-kart/news-radar) | 早报的信号抓取 | 场景 1 |
| Python + pyyaml | 命令行工具 | 推荐 |

## 边界

- ❌ 不做任何分析判断（不评价项目、不给 FA 评级、不评价成员绩效）
- ❌ 不自己抓数据（走 `news-radar`）
- ❌ 不新建项目档案（那是 `deal-sourcing` 的职责）
- ❌ 不判定风险（那是 `portfolio-watch` 的职责，我只显示已有数量）
- ❌ 不对外发送（早报周报都是草稿）
- ❌ 不接日历与 IM（v1）

## 快速上手

### Claude / WorkBuddy
```bash
git clone https://github.com/D-kart/desk-ops.git ~/.workbuddy/skills/desk-ops
```

### OpenClaw / Hermes
```bash
git clone https://github.com/D-kart/desk-ops.git skills/desk-ops
```

### SkillHub
```bash
zip -r desk-ops.zip desk-ops/
```

## 触发词

> 早报、投研早报、今天有什么、待办、我今天该干什么、逾期、周报、月报、
> 看板、项目看板、合伙人看板、整体情况、pipeline 情况、谁手上项目多、
> 停滞项目、FA 管理、中介机构、渠道贡献、投研台、值班室

## 目录结构（20 件 · 三层架构）

```
desk-ops/
├── SKILL.md · README.md · CHANGELOG.md · GLOSSARY.md · LICENSE
├── assets/
│   ├── design-tokens.css
│   ├── page-shells/dashboard-shell.md
│   └── templates/{daily-digest,weekly-report,fa-contribution}.md
├── scripts/desk.py
└── references/
    ├── 01-daily-digest.md      早报
    ├── 02-todo.md              待办与勾销
    ├── 03-weekly.md            周报月报
    ├── 04-dashboard.md         三视角看板
    ├── 05-fa.md                渠道管理
    ├── 06-automation.md        定时配置
    └── case-studies/case-template.md
```

## 在 VC-Desk 矩阵中的位置

```
L3 编排层    vc-desk
L2 业务层    deal-sourcing · deal-execution · portfolio-watch · desk-ops ←── 你在这里
L1 工具层    news-radar · fin-forensics
L0 契约层    vc-deal-schema（deal.yaml 底档卡）
```

## 许可证

MIT License · © 2026 OPC-Studio

---

*OPC-Studio 出品 · VC-Desk 投研矩阵 · 业务层*
