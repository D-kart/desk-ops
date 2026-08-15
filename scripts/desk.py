"""desk-ops · 投研台底档视图工具

只做取、拼、排、呈现。不做任何分析判断。

用法：
  python desk.py list                    项目清单
  python desk.py todo                    待办（四档排序）
  python desk.py todo --overdue          只看逾期
  python desk.py done <slug> <关键词>     勾销待办
  python desk.py risk                    风险清单
  python desk.py board                   生成 HTML 看板（三视角）
  python desk.py weekly [--days 7]       周报草稿
  python desk.py fa                      FA 贡献表

环境变量 VCDESK_ROOT 可指定底档根目录，默认为脚本所在目录的父级中
含 deals/ 的目录，或当前工作目录。
"""
import sys
import os
import glob
import datetime
import argparse

try:
    import yaml
except ImportError:
    sys.exit('需要 pyyaml。VC-Desk 推荐用：\n'
             '  /Users/zhangrenzheng/.workbuddy/binaries/python/envs/default/bin/python')

STAGE_ORDER = ['sourcing', 'pipeline', 'dd', 'ic', 'invested', 'passed', 'exited']
STAGE_CN = {'sourcing': '挖掘中', 'pipeline': '在跟', 'dd': '尽调中', 'ic': '投委会',
            'invested': '已投', 'passed': '已放弃', 'exited': '已退出'}
PRIO_ORDER = {'critical': 0, 'high': 1, 'mid': 2, 'low': 3, None: 4}
PRIO_CN = {'critical': '最高', 'high': '高', 'mid': '中', 'low': '低'}
LEVEL_ORDER = {'high': 0, 'mid': 1, 'low': 2, None: 3}
STALE_WARN, STALE_ALERT = 14, 30


def find_root():
    if os.environ.get('VCDESK_ROOT'):
        return os.environ['VCDESK_ROOT']
    for cand in [os.getcwd(),
                 os.path.dirname(os.path.abspath(__file__)),
                 os.path.dirname(os.path.dirname(os.path.abspath(__file__)))]:
        if os.path.isdir(os.path.join(cand, 'deals')):
            return cand
    sys.exit('找不到 VC-Desk 底档根目录（需含 deals/）。请设置 VCDESK_ROOT 或在根目录下运行。')


ROOT = find_root()


def load_all(strict=True):
    """读取全部底档。解析失败必须报错点名，不许静默跳过。"""
    out, bad = [], []
    for f in sorted(glob.glob(os.path.join(ROOT, 'deals', '*', 'deal.yaml'))):
        try:
            d = yaml.safe_load(open(f, encoding='utf-8'))
            d['_path'] = f
            out.append(d)
        except Exception as e:
            bad.append((f, type(e).__name__, str(e)[:100]))
    if bad:
        print('!! 以下底档解析失败，统计已排除，请修复：', file=sys.stderr)
        for f, t, m in bad:
            print(f'   {f}\n     {t}: {m}', file=sys.stderr)
        if strict:
            print(file=sys.stderr)
    return out


def load_cfg(name):
    p = os.path.join(ROOT, 'config', name)
    if not os.path.exists(p):
        return {}
    try:
        return yaml.safe_load(open(p, encoding='utf-8')) or {}
    except Exception:
        return {}


def fmt_money(v, cur='CNY'):
    if v is None:
        return '未披露'
    sym = {'CNY': '¥', 'HKD': 'HKD ', 'USD': 'USD '}.get(cur, '')
    try:
        v = float(v)
    except (TypeError, ValueError):
        return str(v)
    if v >= 1e8:
        return f'{sym}{v/1e8:.2f} 亿'
    if v >= 1e4:
        return f'{sym}{v/1e4:.0f} 万'
    return f'{sym}{v:.0f}'


def pdate(s):
    try:
        return datetime.date.fromisoformat(str(s))
    except Exception:
        return None


def days_since(s):
    d = pdate(s)
    return (datetime.date.today() - d).days if d else None


def amount_of(d):
    v = d.get('valuation') or {}
    return v.get('amount') or v.get('amount_low'), v.get('currency', 'CNY')


def valuation_of(d):
    v = d.get('valuation') or {}
    return v.get('pre_money') or v.get('post_money'), v.get('currency', 'CNY')


# ---------------- list ----------------
def cmd_list(args):
    ds = load_all()
    ds.sort(key=lambda d: (STAGE_ORDER.index(d['stage']) if d.get('stage') in STAGE_ORDER else 99,
                           d.get('slug', '')))
    print(f'\n共 {len(ds)} 个项目\n')
    print(f"{'项目':<26}{'阶段':<10}{'本轮':<13}{'负责人':<9}{'待办':<6}{'高风险':<8}{'停滞'}")
    print('-' * 88)
    for d in ds:
        amt = fmt_money(*amount_of(d))
        nopen = len([a for a in (d.get('next_actions') or []) if a.get('status') == 'open'])
        nhigh = len([f for f in (d.get('risk_flags') or []) if f.get('level') == 'high'])
        st = days_since(d.get('updated_at'))
        mark = '!' if st is not None and st > STALE_ALERT else ('?' if st is not None and st > STALE_WARN else ' ')
        print(f"{str(d.get('name'))[:24]:<26}{STAGE_CN.get(d['stage'], d['stage']):<10}"
              f"{amt:<13}{str(d.get('owner') or '-'):<9}{nopen:<6}{nhigh:<8}"
              f"{(str(st)+' 天') if st is not None else '-'}{mark}")
    print('\n? 停滞超 14 天   ! 停滞超 30 天\n')


# ---------------- todo ----------------
def collect_todos(ds):
    today = datetime.date.today()
    rows = []
    for d in ds:
        for i, a in enumerate(d.get('next_actions') or []):
            if a.get('status') != 'open':
                continue
            due = pdate(a.get('due'))
            rows.append({
                'slug': d.get('slug'), 'deal': d.get('name'), 'idx': i,
                'what': a.get('what', ''), 'who': a.get('who', '-'),
                'due_raw': a.get('due'), 'dd': (due - today).days if due else None,
                'prio': a.get('priority'), 'note': a.get('note'),
            })
    return rows


def bucket(r):
    if r['dd'] is None:
        return 3
    if r['dd'] < 0:
        return 0
    if r['dd'] == 0:
        return 1
    return 2 if r['dd'] <= 3 else 3


BUCKET_CN = {0: '已逾期', 1: '今天到期', 2: '三天内', 3: '其他'}


def cmd_todo(args):
    rows = collect_todos(load_all())
    if args.overdue:
        rows = [r for r in rows if bucket(r) == 0]
    rows.sort(key=lambda r: (bucket(r), PRIO_ORDER.get(r['prio'], 4),
                             r['dd'] if r['dd'] is not None else 9999))
    if not rows:
        print('\n无未完成待办。\n')
        return
    print(f'\n待办 {len(rows)} 条\n')
    cur, longover = None, []
    for r in rows:
        b = bucket(r)
        if b != cur:
            cur = b
            print(f'\n=== {BUCKET_CN[b]} ===')
        tag = f"[{PRIO_CN.get(r['prio'], r['prio'] or '-')}]"
        over = f"（逾期 {-r['dd']} 天）" if r['dd'] is not None and r['dd'] < 0 else ''
        print(f"  {str(r['deal'])[:15]:<17}{tag:<7}{r['what'][:56]}")
        print(f"  {'':<17}{'':<7}找 {r['who']} · 到期 {r['due_raw']}{over}")
        if r['note']:
            print(f"  {'':<17}{'':<7}注：{str(r['note'])[:56]}")
        if r['dd'] is not None and r['dd'] < -7:
            longover.append(r)
    if longover:
        print(f'\n--- 逾期超 7 天共 {len(longover)} 条，建议逐条决定改期或放弃 ---')
        for r in longover:
            print(f"  {str(r['deal'])[:15]:<17}逾期 {-r['dd']:>3} 天  {r['what'][:44]}")
    print()


def cmd_done(args):
    """勾销待办：desk.py done <slug> <关键词>"""
    path = os.path.join(ROOT, 'deals', args.slug, 'deal.yaml')
    if not os.path.exists(path):
        sys.exit(f'找不到项目：{args.slug}')
    d = yaml.safe_load(open(path, encoding='utf-8'))
    hits = [(i, a) for i, a in enumerate(d.get('next_actions') or [])
            if a.get('status') == 'open' and args.keyword in str(a.get('what', ''))]
    if not hits:
        sys.exit(f'未找到含「{args.keyword}」的未完成待办。')
    if len(hits) > 1:
        print(f'匹配到 {len(hits)} 条，请用更精确的关键词：')
        for i, a in hits:
            print(f'  [{i}] {a.get("what")[:70]}')
        sys.exit(1)
    i, a = hits[0]
    d['next_actions'][i]['status'] = 'done'
    d['next_actions'][i]['done_at'] = datetime.date.today().isoformat()
    d['updated_at'] = datetime.date.today().isoformat()
    with open(path, 'w', encoding='utf-8') as fh:
        yaml.safe_dump(d, fh, allow_unicode=True, sort_keys=False, width=100)
    print(f'已勾销：{a.get("what")[:60]}')
    print(f'项目 {d.get("name")} 的 updated_at 已更新为今天。')


# ---------------- risk ----------------
def cmd_risk(args):
    rows = []
    for d in load_all():
        for f in (d.get('risk_flags') or []):
            rows.append({'deal': d.get('name'), 'level': f.get('level'),
                         'topic': f.get('topic', ''), 'src': f.get('source')})
    rows.sort(key=lambda r: (LEVEL_ORDER.get(r['level'], 3), str(r['deal'])))
    print(f'\n风险 {len(rows)} 条\n')
    cur = None
    for r in rows:
        if r['level'] != cur:
            cur = r['level']
            print(f'\n=== {cur} ===')
        print(f"  {str(r['deal'])[:15]:<17}{r['topic'][:64]}")
        if not r['src']:
            print(f"  {'':<17}!! 缺 source 出处")
    print()


# ---------------- weekly ----------------
def cmd_weekly(args):
    ds = load_all()
    today = datetime.date.today()
    since = today - datetime.timedelta(days=args.days)
    by_stage = {}
    for d in ds:
        by_stage.setdefault(d.get('stage'), []).append(d)

    recent, done_recent, new_risk = [], [], []
    for d in ds:
        u = pdate(d.get('updated_at'))
        if u and u >= since:
            recent.append(d)
        for a in (d.get('next_actions') or []):
            da = pdate(a.get('done_at'))
            if a.get('status') == 'done' and da and da >= since:
                done_recent.append((d.get('name'), a.get('what')))
        for f in (d.get('risk_flags') or []):
            fa = pdate(f.get('found_at'))
            if fa and fa >= since:
                new_risk.append((d.get('name'), f.get('level'), f.get('topic')))

    overdue = [r for r in collect_todos(ds) if bucket(r) == 0]
    stale = [d for d in ds if (days_since(d.get('updated_at')) or 0) > STALE_WARN
             and d.get('stage') not in ('passed', 'exited')]

    L = []
    L.append(f'# 投研周报 · {since.isoformat()} 至 {today.isoformat()}\n')
    L.append('## 一、本期数字\n')
    L.append(f'- 在库项目 {len(ds)} 个')
    for st in STAGE_ORDER:
        if by_stage.get(st):
            L.append(f'  - {STAGE_CN[st]}：{len(by_stage[st])} 个')
    L.append(f'- 本期有更新的项目：{len(recent)} 个')
    L.append(f'- 本期完成待办：{len(done_recent)} 条')
    L.append(f'- 本期新增风险记录：{len(new_risk)} 条\n')

    L.append('## 二、重点推进\n')
    if recent:
        for d in recent:
            amt = fmt_money(*amount_of(d))
            L.append(f'### {d.get("name")}')
            L.append(f'- 阶段：{STAGE_CN.get(d.get("stage"), d.get("stage"))} · 本轮 {amt}')
            v = (d.get('verdict') or {}).get('conclusion')
            if v:
                L.append(f'- 当前结论：{v}')
            nopen = len([a for a in (d.get('next_actions') or []) if a.get('status') == 'open'])
            L.append(f'- 未完成待办 {nopen} 条')
            L.append('- 〔待补充你的判断〕\n')
    else:
        L.append('本期无项目更新。\n')

    L.append('## 三、本期完成的待办\n')
    if done_recent:
        for name, what in done_recent:
            L.append(f'- {name}：{what}')
    else:
        L.append('本期无完成记录。')
    L.append('')

    L.append('## 四、卡住的事\n')
    if overdue:
        L.append(f'**逾期待办 {len(overdue)} 条**\n')
        for r in sorted(overdue, key=lambda x: x['dd']):
            L.append(f'- {r["deal"]}：{r["what"][:56]}（逾期 {-r["dd"]} 天，找 {r["who"]}）')
        L.append('')
    if stale:
        L.append(f'**停滞项目 {len(stale)} 个**（距上次更新超 {STALE_WARN} 天）\n')
        for d in sorted(stale, key=lambda x: -(days_since(x.get('updated_at')) or 0)):
            L.append(f'- {d.get("name")}：{days_since(d.get("updated_at"))} 天未更新')
        L.append('')
    if not overdue and not stale:
        L.append('无逾期待办与停滞项目。\n')

    L.append('## 五、下期计划\n')
    up = [r for r in collect_todos(ds) if r['dd'] is not None and 0 <= r['dd'] <= 7]
    if up:
        for r in sorted(up, key=lambda x: x['dd']):
            L.append(f'- {r["deal"]}：{r["what"][:56]}（{r["due_raw"]} 到期）')
    else:
        L.append('未来 7 天无到期待办。')
    L.append('')
    L.append('---')
    L.append('本周报由底档数据自动汇总，事实部分未经审计；判断部分需本人补充。')

    out = os.path.join(ROOT, 'reports', 'weekly', f'{today.isoformat()}-周报.md')
    os.makedirs(os.path.dirname(out), exist_ok=True)
    open(out, 'w', encoding='utf-8').write('\n'.join(L))
    print(f'周报草稿已生成：{out}')
    print(f'注意：第二章每个项目的「〔待补充你的判断〕」需本人填写，本工具不代写观点。')


# ---------------- fa ----------------
def cmd_fa(args):
    ds = load_all()
    contacts = (load_cfg('contacts.yaml') or {}).get('contacts') or []
    agg = {}
    for d in ds:
        src = str(d.get('source') or '未标注')
        a = agg.setdefault(src, {'total': 0, 'dd': 0, 'invested': 0, 'passed': 0, 'names': []})
        a['total'] += 1
        a['names'].append(d.get('name'))
        st = d.get('stage')
        if st in ('dd', 'ic', 'invested', 'exited'):
            a['dd'] += 1
        if st in ('invested', 'exited'):
            a['invested'] += 1
        if st == 'passed':
            a['passed'] += 1

    today = datetime.date.today().isoformat()
    L = [f'# 渠道贡献表 · {today}\n',
         '按底档 `source` 字段聚合。**只呈现转化事实，不做渠道评级。**\n',
         '| 来源 | 推荐数 | 进入尽调及以后 | 已投 | 已放弃 | 项目 |',
         '|---|---|---|---|---|---|']
    for src, a in sorted(agg.items(), key=lambda kv: -kv[1]['total']):
        L.append(f'| {src} | {a["total"]} | {a["dd"]} | {a["invested"]} | {a["passed"]} | '
                 f'{"、".join(str(n) for n in a["names"][:3])}{"…" if len(a["names"])>3 else ""} |')
    L.append('')
    if contacts:
        L.append('## 联系人台账\n')
        L.append('| 机构 | 类型 | 联系人 | 起始 | 待跟进 |')
        L.append('|---|---|---|---|---|')
        for c in contacts:
            fu = [f for f in (c.get('followups') or []) if f.get('status') == 'open']
            L.append(f'| {c.get("name")} | {c.get("type") or "-"} | {c.get("person") or "-"} | '
                     f'{c.get("since") or "-"} | {len(fu)} 条 |')
        L.append('')
    L.append('---')
    L.append('样本量小时转化率不具统计意义，本表仅作事实记录。')

    out = os.path.join(ROOT, 'reports', 'fa', f'{today}-渠道贡献.md')
    os.makedirs(os.path.dirname(out), exist_ok=True)
    open(out, 'w', encoding='utf-8').write('\n'.join(L))
    print(f'渠道贡献表已生成：{out}')


# ---------------- board ----------------
def _stale_style(n):
    if n is None:
        return '', '-'
    if n > STALE_ALERT:
        return 'background:var(--c-alert-bg);color:var(--c-alert)', f'{n} 天'
    if n > STALE_WARN:
        return 'background:var(--c-warn-bg);color:var(--c-warn)', f'{n} 天'
    return 'color:var(--text-tertiary)', f'{n} 天'


def cmd_board(args):
    ds = load_all()
    today = datetime.date.today().isoformat()
    by_stage, by_owner = {}, {}
    for d in ds:
        by_stage.setdefault(d.get('stage'), []).append(d)
        by_owner.setdefault(str(d.get('owner') or '未分配'), []).append(d)

    todos = collect_todos(ds)
    overdue = [r for r in todos if bucket(r) == 0]
    high_risk = sum(len([f for f in (d.get('risk_flags') or []) if f.get('level') == 'high']) for d in ds)

    def rows_stage():
        h = ''
        for st in STAGE_ORDER:
            for d in by_stage.get(st, []):
                nopen = len([a for a in (d.get('next_actions') or []) if a.get('status') == 'open'])
                nover = len([r for r in overdue if r['slug'] == d.get('slug')])
                nhigh = len([f for f in (d.get('risk_flags') or []) if f.get('level') == 'high'])
                sc, stx = _stale_style(days_since(d.get('updated_at')))
                verdict = (d.get('verdict') or {}).get('conclusion', '-')
                h += (f'<tr><td><strong>{d.get("name")}</strong>'
                      f'<div class="sub">{str(d.get("one_liner") or "")[:46]}</div></td>'
                      f'<td><span class="pill">{STAGE_CN.get(st, st)}</span></td>'
                      f'<td>{fmt_money(*amount_of(d))}<div class="sub">估值 {fmt_money(*valuation_of(d))}</div></td>'
                      f'<td>{str(verdict)[:20]}</td><td class="num">{nopen}</td>'
                      f'<td class="num"{" style=color:var(--c-alert)" if nover else ""}>{nover or "-"}</td>'
                      f'<td class="num"{" style=color:var(--c-alert)" if nhigh else ""}>{nhigh or "-"}</td>'
                      f'<td style="{sc}">{stx}</td></tr>')
        return h

    def rows_owner():
        h = ''
        for ow, lst in sorted(by_owner.items(), key=lambda kv: -len(kv[1])):
            nopen = sum(len([a for a in (d.get('next_actions') or []) if a.get('status') == 'open']) for d in lst)
            nover = len([r for r in overdue if str(r['deal']) in [str(x.get('name')) for x in lst]])
            act = [d for d in lst if d.get('stage') not in ('passed', 'exited')]
            stl = [d for d in lst if (days_since(d.get('updated_at')) or 0) > STALE_WARN]
            h += (f'<tr><td><strong>{ow}</strong></td><td class="num">{len(lst)}</td>'
                  f'<td class="num">{len(act)}</td><td class="num">{nopen}</td>'
                  f'<td class="num"{" style=color:var(--c-alert)" if nover else ""}>{nover or "-"}</td>'
                  f'<td class="num"{" style=color:var(--c-warn)" if stl else ""}>{len(stl) or "-"}</td></tr>')
        return h

    def rows_stale():
        cand = [d for d in ds if d.get('stage') not in ('passed', 'exited')]
        cand.sort(key=lambda d: -(days_since(d.get('updated_at')) or 0))
        h = ''
        for d in cand:
            n = days_since(d.get('updated_at'))
            sc, stx = _stale_style(n)
            lvl = '需处理' if (n or 0) > STALE_ALERT else ('留意' if (n or 0) > STALE_WARN else '正常')
            h += (f'<tr><td><strong>{d.get("name")}</strong></td>'
                  f'<td><span class="pill">{STAGE_CN.get(d.get("stage"), d.get("stage"))}</span></td>'
                  f'<td style="{sc}">{stx}</td><td>{lvl}</td>'
                  f'<td>{str(d.get("owner") or "-")}</td></tr>')
        return h

    css = open(os.path.join(os.path.dirname(os.path.abspath(__file__)),
                            '..', 'assets', 'design-tokens.css'), encoding='utf-8').read() \
        if os.path.exists(os.path.join(os.path.dirname(os.path.abspath(__file__)),
                                       '..', 'assets', 'design-tokens.css')) else ''

    html = f"""<!DOCTYPE html><html lang="zh-CN"><head><meta charset="utf-8">
<meta name="viewport" content="width=device-width,initial-scale=1">
<title>投研台看板 · {today}</title>
<style>
{css}
*{{box-sizing:border-box}}
body{{font-family:var(--font-sans,-apple-system,"PingFang SC",sans-serif);background:var(--surface-page,#fafaf8);color:var(--text-primary,#2c2c2a);margin:0;padding:32px 24px}}
.wrap{{max-width:1200px;margin:0 auto}}
h1{{font-size:var(--fs-h1,20px);font-weight:500;margin:0 0 4px}}
.meta{{font-size:var(--fs-meta,12px);color:var(--text-tertiary,#888780);margin-bottom:24px}}
.kpis{{display:flex;gap:12px;margin-bottom:20px;flex-wrap:wrap}}
.kpi{{background:var(--surface-card,#fff);border:1px solid var(--border-base,rgba(0,0,0,.08));border-radius:var(--radius-lg,12px);padding:14px 18px;min-width:120px}}
.kpi .v{{font-size:23px;font-weight:500;font-variant-numeric:tabular-nums}}
.kpi .l{{font-size:var(--fs-meta,12px);color:var(--text-tertiary,#888780);margin-top:2px}}
.tabs{{display:flex;gap:6px;margin-bottom:14px;flex-wrap:wrap}}
.tab{{padding:7px 15px;border-radius:var(--radius-md,8px);border:1px solid var(--border-base,rgba(0,0,0,.08));background:var(--surface-card,#fff);font-size:var(--fs-body,13px);cursor:pointer}}
.tab.on{{background:var(--brand-primary,#1a1a4e);color:#fff;border-color:var(--brand-primary,#1a1a4e)}}
table{{width:100%;border-collapse:collapse;background:var(--surface-card,#fff);border:1px solid var(--border-base,rgba(0,0,0,.08));border-radius:var(--radius-lg,12px);overflow:hidden}}
th{{text-align:left;padding:11px 13px;font-size:var(--fs-meta,12px);font-weight:500;color:var(--text-secondary,#5f5e5a);background:var(--surface-muted,#f1efe8)}}
td{{padding:11px 13px;font-size:var(--fs-body,13px);border-top:1px solid var(--border-light,rgba(0,0,0,.06));vertical-align:top}}
.sub{{font-size:var(--fs-micro,11px);color:var(--text-tertiary,#888780);margin-top:3px;line-height:1.4}}
.pill{{display:inline-block;padding:2px 8px;border-radius:var(--radius-sm,6px);font-size:var(--fs-micro,11px);background:var(--cls-equity,#e6f1fb);color:var(--brand-primary,#042c53);white-space:nowrap}}
.num{{text-align:center;font-variant-numeric:tabular-nums}}
.view{{display:none}} .view.on{{display:block}}
.note{{margin-top:16px;font-size:var(--fs-meta,12px);color:var(--text-tertiary,#888780);line-height:1.75}}
</style></head><body><div class="wrap">
<h1>投研台看板</h1>
<div class="meta">生成于 {today} · 数据源 deals/*/deal.yaml · 共 {len(ds)} 个项目</div>

<div class="kpis">
<div class="kpi"><div class="v">{len(ds)}</div><div class="l">在库项目</div></div>
<div class="kpi"><div class="v">{len(by_stage.get('dd',[]))+len(by_stage.get('ic',[]))}</div><div class="l">尽调 / 投委会</div></div>
<div class="kpi"><div class="v">{len(todos)}</div><div class="l">未完成待办</div></div>
<div class="kpi"><div class="v" style="color:var(--c-alert,#a32d2d)">{len(overdue)}</div><div class="l">逾期待办</div></div>
<div class="kpi"><div class="v" style="color:var(--c-alert,#a32d2d)">{high_risk}</div><div class="l">高等级风险</div></div>
</div>

<div class="tabs">
<div class="tab on" data-v="stage">按阶段</div>
<div class="tab" data-v="owner">按人</div>
<div class="tab" data-v="stale">按停滞时长</div>
</div>

<div class="view on" id="v-stage"><table>
<thead><tr><th>项目</th><th>阶段</th><th>本轮 / 估值</th><th>当前结论</th><th>待办</th><th>逾期</th><th>高风险</th><th>停滞</th></tr></thead>
<tbody>{rows_stage()}</tbody></table></div>

<div class="view" id="v-owner"><table>
<thead><tr><th>负责人</th><th>项目总数</th><th>在推进</th><th>待办</th><th>逾期</th><th>停滞项目</th></tr></thead>
<tbody>{rows_owner()}</tbody></table>
<div class="note">「按人」视角只统计工作量分布，不评价成员绩效。</div></div>

<div class="view" id="v-stale"><table>
<thead><tr><th>项目</th><th>阶段</th><th>距上次更新</th><th>状态</th><th>负责人</th></tr></thead>
<tbody>{rows_stale()}</tbody></table>
<div class="note">停滞判定：超过 {STALE_WARN} 天标黄，超过 {STALE_ALERT} 天标红。已放弃与已退出项目不计入。</div></div>

<div class="note">
金额口径为底档披露值，未经审计；估值列取投前，无投前则取投后。<br>
本看板只呈现底档已有数据，不含分析判断。
</div>
</div>
<script>
document.querySelectorAll('.tab').forEach(function(t){{
  t.addEventListener('click', function(){{
    document.querySelectorAll('.tab').forEach(function(x){{x.classList.remove('on')}});
    document.querySelectorAll('.view').forEach(function(x){{x.classList.remove('on')}});
    t.classList.add('on');
    document.getElementById('v-' + t.dataset.v).classList.add('on');
  }});
}});
</script></body></html>"""

    out = os.path.join(ROOT, 'reports', 'dashboard', f'{today}-看板.html')
    os.makedirs(os.path.dirname(out), exist_ok=True)
    open(out, 'w', encoding='utf-8').write(html)
    print(f'看板已生成：{out}')
    print(f'三视角：按阶段 / 按人 / 按停滞时长')


def main():
    p = argparse.ArgumentParser(description='desk-ops 底档视图工具')
    sub = p.add_subparsers(dest='cmd')
    sub.add_parser('list')
    t = sub.add_parser('todo'); t.add_argument('--overdue', action='store_true')
    dn = sub.add_parser('done'); dn.add_argument('slug'); dn.add_argument('keyword')
    sub.add_parser('risk')
    sub.add_parser('board')
    w = sub.add_parser('weekly'); w.add_argument('--days', type=int, default=7)
    sub.add_parser('fa')
    args = p.parse_args()
    fn = {'list': cmd_list, 'todo': cmd_todo, 'done': cmd_done, 'risk': cmd_risk,
          'board': cmd_board, 'weekly': cmd_weekly, 'fa': cmd_fa}.get(args.cmd or 'list')
    fn(args)


if __name__ == '__main__':
    main()
