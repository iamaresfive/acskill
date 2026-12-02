#!/usr/bin/env python3
"""离线预检、排版与结构检查（v1.5）；不联网，不证明输入的事实或审阅声明真实。"""
import argparse
from datetime import date
from html import escape
from html.parser import HTMLParser
import json
from pathlib import Path
import re
import sys
from urllib.parse import urlsplit

ASSETS = Path(__file__).resolve().parents[1] / 'assets'
BRIEF_TITLE = '公考培训行业动态简报'
SECTIONS = [
    ('policy', 'c-blue', '一、监管与政策', '监管'),
    ('market', 'c-amber', '二、市场与同业', '市场'),
    ('sentiment', 'c-red', '三、网络舆情', '舆情'),
]
SECTION_SHORT = {sec: short for sec, _, _, short in SECTIONS}
KINDS = {
    'policy': {'处罚', '行政强制措施', '执法检查限期整改', '行政约谈', '提醒告诫', '合规提示', '行政公示', '征求意见稿', '拟处罚', '专项整治'},
    'market': {'机构经营', '资本动作', '产品师资', '行业数据', 'AI落地'},
    'sentiment': {'司法风险', '投诉维权', '媒体调查', '平台治理'},
}
BASELINE_POLICY = ('P1', 'P2', 'P3', 'P4', 'P5', 'P6')
BASELINE_MARKET = ('M1', 'M2', 'M3', 'M4', 'M5')
BASELINE_SENTIMENT = ('S1', 'S2', 'S3')
REQUIRED_BASELINES = BASELINE_POLICY + BASELINE_MARKET + BASELINE_SENTIMENT
EXTRA_BASELINE_RE = re.compile(r'^(?:EXTRA|EXT-[A-Za-z0-9_-]+)$')
SEARCH_OUTCOMES = {'采用', '命中未用', '无命中'}
LEAD_STATUSES = {'tracking', 'used', 'dropped'}
FORBIDDEN = ('你', '您', '咱们', '贵司', '建议立即', '建议动作', '建议把', '应尽快', '务必')
INTRADAY_RE = re.compile(r'盘中|开盘|早盘|午盘|实时|集合竞价')
TRADE_DATE_RE = re.compile(r'\d{4}-\d{2}-\d{2}|\d{1,2}月\d{1,2}日')
INDUSTRY_STAGES = ('报名期', '缴费确认', '最终')
RISK = re.compile(r'首次|第一次|前所未有|最严|首例|首个|首份|空前|说明.{0,12}(被动|必然)|几乎没有协商空间|意味着.{0,12}(已经|必然)')
TOC_ANCHOR = re.compile(r'^#card-[1-9]\d*$')
MD_RESIDUE_RE = re.compile(r'\*\*|^\s*#{1,6}\s|^\s*-\s|\]\(https?://', re.M)


def require(test, message):
    if not test:
        raise ValueError(message)


def parse_day(value):
    if not (isinstance(value, str) and re.fullmatch(r'\d{4}-\d{2}-\d{2}', value)):
        return None
    try:
        return date.fromisoformat(value)
    except ValueError:
        return None


def day(value):
    d = parse_day(value)
    require(d is not None, '日期须为YYYY-MM-DD')
    return d


def is_valid_url(value):
    if not isinstance(value, str) or re.search(r'\s', value):
        return False
    p = urlsplit(value)
    return bool(p.scheme in ('http', 'https') and p.hostname and not p.username and not p.password)


def url(value):
    require(is_valid_url(value), '来源URL须为无空白http(s)直达页，不含凭据')
    return value


def _check_nonempty_str(errors, obj, key, label):
    v = obj.get(key)
    if not (isinstance(v, str) and v.strip()):
        errors.append(f'{label}须为非空文本')
        return ''
    return v


def _check_forbidden_in_text(errors, value, label):
    if not isinstance(value, str):
        return
    for word in FORBIDDEN:
        if word in value:
            errors.append(f'{label}含禁用表达：{word}')


def lint_data(data):
    """一次性收集全部字段、口径、基线、空节、禁用词与线索池问题。"""
    errors = []
    warnings = set()
    if not isinstance(data, dict):
        return ['输入须为JSON对象'], []

    brief_date = parse_day(data.get('brief_date'))
    if brief_date is None:
        errors.append('brief_date须为YYYY-MM-DD')

    if data.get('editor_reviewed') is not True:
        errors.append('尚未记录人工审定（editor_reviewed须为true）；脚本不能代替审阅')

    focus = _check_nonempty_str(errors, data, 'focus', 'focus')
    previous_review = _check_nonempty_str(errors, data, 'previous_review', 'previous_review')
    _check_forbidden_in_text(errors, focus, 'focus')
    _check_forbidden_in_text(errors, previous_review, 'previous_review')

    keys = data.get('keywords')
    if not (isinstance(keys, list) and len(keys) == 3 and all(isinstance(k, str) and k.strip() for k in keys)):
        errors.append('keywords须恰好有三个非空词')

    # search_log: 无6组上限；按 baseline_id + outcome 留痕，强制覆盖全部14项必跑基线
    groups = data.get('search_log')
    seen_baselines = set()
    if not isinstance(groups, list) or not groups:
        errors.append('search_log须为非空数组，覆盖全部14项每日基线（P1–P6、M1–M5、S1–S3）')
    else:
        for gi, g in enumerate(groups, 1):
            if not isinstance(g, dict):
                errors.append(f'search_log[{gi}]须为对象')
                continue
            bid = g.get('baseline_id')
            if not isinstance(bid, str) or (bid not in REQUIRED_BASELINES and not EXTRA_BASELINE_RE.fullmatch(bid)):
                errors.append(f'search_log[{gi}].baseline_id无效（须为P1–P6、M1–M5、S1–S3或EXTRA/EXT-*）')
            else:
                if bid in REQUIRED_BASELINES:
                    seen_baselines.add(bid)
            _check_nonempty_str(errors, g, 'direction', f'search_log[{gi}].direction')
            qs = g.get('queries')
            if not (isinstance(qs, list) and qs and all(isinstance(q, str) and q.strip() for q in qs)):
                errors.append(f'search_log[{gi}].queries须为非空检索词数组')
            outcome = g.get('outcome')
            if outcome not in SEARCH_OUTCOMES:
                errors.append(f'search_log[{gi}].outcome须为采用／命中未用／无命中之一')
            elif outcome == '命中未用':
                _check_nonempty_str(errors, g, 'reason', f'search_log[{gi}].reason（命中未用须说明原因）')
        missing_baselines = [b for b in REQUIRED_BASELINES if b not in seen_baselines]
        if missing_baselines:
            errors.append('search_log缺少必跑基线项：' + '、'.join(missing_baselines))

    corrections = data.get('corrections')
    if not (isinstance(corrections, list) and all(isinstance(x, str) and x.strip() for x in corrections)):
        errors.append('corrections须为非空文本数组，无则空数组')
    else:
        for ci, item in enumerate(corrections, 1):
            _check_forbidden_in_text(errors, item, f'corrections[{ci}]')

    coverage_note = data.get('coverage_note')
    if not isinstance(coverage_note, str):
        errors.append('coverage_note须为文本')
        coverage_note = ''
    else:
        _check_forbidden_in_text(errors, coverage_note, 'coverage_note')

    # cards
    cards = data.get('cards')
    sec_counts = {sec: 0 for sec, _, _, _ in SECTIONS}
    boundary_exception_count = 0
    if not isinstance(cards, list):
        errors.append('cards须为数组')
        cards = []
    else:
        if len(cards) > 9:
            errors.append('主卡超过9条上限：请精选保留最多9条主卡，其余合规事项放入briefs简讯区')
        if len(cards) < 6 and not coverage_note.strip():
            errors.append('主卡少于6条（常规目标6—8条），coverage_note须说明检索范围与缺口')

        for idx, c in enumerate(cards, 1):
            prefix = f'cards[{idx}]'
            if not isinstance(c, dict):
                errors.append(f'{prefix}须为对象')
                continue
            sec = c.get('section')
            kind = c.get('kind')
            if sec not in KINDS or kind not in KINDS[sec]:
                errors.append(f'{prefix}的section/kind不匹配；纯考务日程不进简报')
            else:
                sec_counts[sec] += 1

            for k in ('title', 'fact', 'scope', 'verdict', 'reasoning_boundary', 'event_date'):
                v = _check_nonempty_str(errors, c, k, f'{prefix}.{k}')
                if k != 'event_date':
                    _check_forbidden_in_text(errors, v, f'{prefix}.{k}')
                    for m in RISK.finditer(v):
                        warnings.add(m.group())

            for k in ('note', 'data_period', 'boundary_exception'):
                val = c.get(k, '')
                if not isinstance(val, str):
                    errors.append(f'{prefix}.{k}须为文本')
                elif val.strip():
                    _check_forbidden_in_text(errors, val, f'{prefix}.{k}')
                    if k == 'note':
                        for m in RISK.finditer(val):
                            warnings.add(m.group())

            if not (isinstance(c.get('ai_topic', False), bool) and isinstance(c.get('historical_comparison', False), bool)):
                errors.append(f'{prefix}的ai_topic与historical_comparison须为布尔值')

            dp = c.get('data_period', '')
            if kind == '机构经营':
                if not (isinstance(dp, str) and dp.strip()):
                    errors.append(f'{prefix}（机构经营）须填写data_period')
            elif kind == '资本动作':
                if not (isinstance(dp, str) and dp.strip()):
                    errors.append(f'{prefix}（资本动作）须填写data_period，写明收盘与交易日')
                else:
                    if INTRADAY_RE.search(dp):
                        errors.append(f'{prefix}（资本动作）禁止使用盘中／开盘／实时行情口径：{dp}')
                    if '收盘' not in dp or not TRADE_DATE_RE.search(dp):
                        errors.append(f'{prefix}（资本动作）data_period须写明「收盘」与具体交易日')
            elif kind == '行业数据':
                if not (isinstance(dp, str) and dp.strip()):
                    errors.append(f'{prefix}（行业数据）须填写data_period')
                elif not any(st in dp for st in INDUSTRY_STAGES):
                    errors.append(f'{prefix}（行业数据）data_period须标明「报名期」「缴费确认」「最终」之一')

            if isinstance(c.get('boundary_exception', ''), str) and c.get('boundary_exception', '').strip():
                boundary_exception_count += 1

            sources = c.get('sources')
            if not (isinstance(sources, list) and sources):
                errors.append(f'{prefix}.sources须至少包含一条已读全文来源')
            else:
                for si, src in enumerate(sources, 1):
                    sp = f'{prefix}.sources[{si}]'
                    if not isinstance(src, dict):
                        errors.append(f'{sp}须为对象')
                        continue
                    for k in ('publisher', 'title', 'quote'):
                        _check_nonempty_str(errors, src, k, f'{sp}.{k}')
                    pub = parse_day(src.get('published'))
                    if pub is None:
                        errors.append(f'{sp}.published须为YYYY-MM-DD')
                    elif brief_date is not None and pub > brief_date:
                        errors.append(f'{sp}.published晚于本期日期')
                    if not is_valid_url(src.get('url')):
                        errors.append(f'{sp}.url须为无空白http(s)直达页，不含凭据')
                    if src.get('access') not in ('full_original', 'full_media'):
                        errors.append(f'{sp}.access仅允许full_original或full_media，未读全文不能入卡')
                if sec == 'policy':
                    _check_nonempty_str(errors, c, 'document_no', f'{prefix}.document_no')
                    if isinstance(sources[0], dict) and sources[0].get('access') != 'full_original':
                        errors.append(f'{prefix}政策卡首源须为已读官方原文（full_original）')

            if c.get('historical_comparison') is True:
                ev = c.get('comparison_evidence')
                if not (isinstance(ev, list) and len(ev) >= 3):
                    errors.append(f'{prefix}启用historical_comparison须提供至少3个同类周期原文')
                else:
                    cycles = set()
                    for ei, eobj in enumerate(ev, 1):
                        ep = f'{prefix}.comparison_evidence[{ei}]'
                        if not isinstance(eobj, dict):
                            errors.append(f'{ep}须为对象')
                            continue
                        cyc = _check_nonempty_str(errors, eobj, 'cycle', f'{ep}.cycle')
                        if cyc:
                            cycles.add(cyc)
                        _check_nonempty_str(errors, eobj, 'quote', f'{ep}.quote')
                        if not is_valid_url(eobj.get('url')):
                            errors.append(f'{ep}.url须为无空白http(s)直达页，不含凭据')
                        ed = parse_day(eobj.get('published'))
                        if ed is None:
                            errors.append(f'{ep}.published须为YYYY-MM-DD')
                        elif brief_date is not None and ed > brief_date:
                            errors.append(f'{ep}.published晚于本期日期')
                        if eobj.get('access') != 'full_original':
                            errors.append(f'{ep}.access须为full_original，历史比较不能靠转载')
                    if len(cycles) < 3:
                        errors.append(f'{prefix}.comparison_evidence比较周期不可重复，须至少3个不同周期')

        if boundary_exception_count > 2:
            errors.append(f'规则迁移破例（boundary_exception）每期最多2条，当前{boundary_exception_count}条')

    # empty_section_audit: 任一节为0卡时必须提供结构化三问理由
    esa = data.get('empty_section_audit', {})
    if not isinstance(esa, dict):
        errors.append('empty_section_audit须为对象')
        esa = {}
    for sec, _, heading, _ in SECTIONS:
        if sec_counts[sec] == 0:
            item = esa.get(sec)
            if not isinstance(item, dict):
                errors.append(f'{heading}为空节，必须在empty_section_audit.{sec}填写queries、hits与why_unused')
                continue
            qs = item.get('queries')
            if not (isinstance(qs, list) and qs and all(isinstance(q, str) and q.strip() for q in qs)):
                errors.append(f'empty_section_audit.{sec}.queries须为非空检索词数组')
            hits = _check_nonempty_str(errors, item, 'hits', f'empty_section_audit.{sec}.hits')
            why = _check_nonempty_str(errors, item, 'why_unused', f'empty_section_audit.{sec}.why_unused')
            _check_forbidden_in_text(errors, hits, f'empty_section_audit.{sec}.hits')
            _check_forbidden_in_text(errors, why, f'empty_section_audit.{sec}.why_unused')

    # briefs: 超出9张主卡上限或轻量化单行简讯区
    briefs = data.get('briefs', [])
    if not isinstance(briefs, list):
        errors.append('briefs须为数组')
    else:
        for bi, b in enumerate(briefs, 1):
            bp = f'briefs[{bi}]'
            if not isinstance(b, dict):
                errors.append(f'{bp}须为对象')
                continue
            bsec = b.get('section')
            if bsec not in KINDS:
                errors.append(f'{bp}.section须为policy／market／sentiment')
            bt = _check_nonempty_str(errors, b, 'title', f'{bp}.title')
            bs = _check_nonempty_str(errors, b, 'summary', f'{bp}.summary')
            _check_forbidden_in_text(errors, bt, f'{bp}.title')
            _check_forbidden_in_text(errors, bs, f'{bp}.summary')
            _check_nonempty_str(errors, b, 'publisher', f'{bp}.publisher')
            bpub = parse_day(b.get('published'))
            if bpub is None:
                errors.append(f'{bp}.published须为YYYY-MM-DD')
            elif brief_date is not None and bpub > brief_date:
                errors.append(f'{bp}.published晚于本期日期')
            if not is_valid_url(b.get('url')):
                errors.append(f'{bp}.url须为无空白http(s)直达页，不含凭据')
            acc = b.get('access')
            if acc not in ('full_original', 'full_media'):
                errors.append(f'{bp}.access须为full_original或full_media')
            elif bsec == 'policy' and acc != 'full_original':
                errors.append(f'{bp}政策简讯须为已读官方原文（full_original）')

    # leads: 跨天跟踪线索池（超过5天须采用或废弃）
    leads = data.get('leads', [])
    if not isinstance(leads, list):
        errors.append('leads须为数组')
    else:
        for li, ld in enumerate(leads, 1):
            lp = f'leads[{li}]'
            if not isinstance(ld, dict):
                errors.append(f'{lp}须为对象')
                continue
            _check_nonempty_str(errors, ld, 'lead', f'{lp}.lead')
            _check_nonempty_str(errors, ld, 'next_step', f'{lp}.next_step')
            fs = parse_day(ld.get('first_seen'))
            dd = parse_day(ld.get('due_date'))
            if fs is None:
                errors.append(f'{lp}.first_seen须为YYYY-MM-DD')
            elif brief_date is not None and fs > brief_date:
                errors.append(f'{lp}.first_seen晚于本期日期')
            if dd is None:
                errors.append(f'{lp}.due_date须为YYYY-MM-DD')
            elif fs is not None and dd < fs:
                errors.append(f'{lp}.due_date早于first_seen')
            status = ld.get('status', 'tracking')
            if status not in LEAD_STATUSES:
                errors.append(f'{lp}.status须为tracking／used／dropped之一')
            elif status == 'dropped':
                _check_nonempty_str(errors, ld, 'drop_reason', f'{lp}.drop_reason（废弃线索须注明理由）')
            elif status == 'tracking' and fs is not None and brief_date is not None and (brief_date - fs).days > 5:
                errors.append(f'{lp}线索已跟踪超过5天（首见{fs.isoformat()}），须采用入卡或标为dropped并写明drop_reason')

    return errors, sorted(warnings)


def validate(data):
    errors, _ = lint_data(data)
    require(not errors, '；'.join(errors))
    return data


def _format_tag_date(event_date, published):
    ev = event_date.strip()
    pub = published.strip()
    if ev == pub:
        return f'<span class="date">{escape(ev, quote=True)}</span>'
    if ev == '未披露':
        return f'<span class="date">{escape(pub, quote=True)}</span>（事件日未披露）'
    return f'<span class="date">{escape(ev, quote=True)}</span>（披露：{escape(pub, quote=True)}）'


def build_leads_payload(data):
    leads = data.get('leads') or []
    normalized = []
    for ld in leads:
        item = {
            'lead': ld['lead'],
            'first_seen': ld['first_seen'],
            'next_step': ld['next_step'],
            'due_date': ld['due_date'],
            'status': ld.get('status', 'tracking'),
        }
        if ld.get('drop_reason', '').strip():
            item['drop_reason'] = ld['drop_reason']
        normalized.append(item)
    return {
        'schema_version': 1,
        'brief_date': data['brief_date'],
        'leads': normalized,
    }


def render(data):
    validate(data)
    e = lambda s: escape(str(s), quote=True)
    d = day(data['brief_date']); ds = d.isoformat(); weekday = '一二三四五六日'[d.weekday()]
    css = (ASSETS / 'style.css').read_text(encoding='utf-8')
    briefs = data.get('briefs') or []
    esa = data.get('empty_section_audit') or {}

    ordered = []
    idx = 0
    for sec, color, heading, short_sec in SECTIONS:
        sec_cards = []
        for c in data['cards']:
            if c['section'] == sec:
                idx += 1
                sec_cards.append((f'card-{idx}', c))
        ordered.append((sec, color, heading, short_sec, sec_cards))

    count_label = f'{len(data["cards"])} 条' + (f' ＋ {len(briefs)} 条简讯' if briefs else '')
    a = [
        '<!DOCTYPE html>\n<html lang="zh-CN">\n<head>\n<meta charset="UTF-8">',
        '<meta name="viewport" content="width=device-width, initial-scale=1.0">',
        f'<title>{BRIEF_TITLE} {ds}</title>',
        f'<style>\n{css}</style>\n</head>\n<body>\n<div class="wrap">',
        f'<div class="header"><h1>{BRIEF_TITLE}</h1><div class="meta">',
        f'<span>日期：<b>{ds}（周{weekday}）</b></span>',
        '<span>覆盖：<b>监管政策 / 市场与同业 / 网络舆情</b></span>',
        f'<span>条数：<b>{count_label}</b></span></div><div class="chips">',
    ]
    a += [f'<span class="chip">{e(k)}</span>' for k in data['keywords']]
    a += ['</div>', f'<div class="focus"><b>今日焦点：</b>{e(data["focus"])}</div></div>']

    if idx > 0:
        a += ['<div class="toc"><div class="toc-title">本期速览</div><ul>']
        for _, _, _, short_sec, sec_cards in ordered:
            for cid, c in sec_cards:
                ai_mark = ' · AI' if c.get('ai_topic') else ''
                ex_mark = ' · 规则迁移' if c.get('boundary_exception', '').strip() else ''
                a += [f'<li>[{short_sec}·{e(c["kind"])}{ai_mark}{ex_mark}] <a href="#{cid}">{e(c["title"])}</a></li>']
        a += ['</ul></div>']

    for sec, color, heading, _, sec_cards in ordered:
        a += [f'<div class="section {color}"><div class="sec-head"><div class="sec-bar"></div><h2>{heading}</h2><span class="pill">{len(sec_cards)} 条</span></div>']
        if not sec_cards:
            audit = esa.get(sec) or {}
            qs = '、'.join(audit.get('queries', []))
            a += [
                f'<div class="note">本期未取得符合范围及证据要求的新事项。已核查检索词：{e(qs)}；命中情况：{e(audit.get("hits", ""))}；未采用原因：{e(audit.get("why_unused", ""))}</div>'
            ]
        for cid, c in sec_cards:
            src = c['sources'][0]
            refs = '；'.join(
                f'<a href="{e(s["url"])}">{e(s["publisher"])}：{e(s["title"])}</a>（{e(s["published"])}，{"已读原始披露" if s["access"] == "full_original" else "仅核媒体全文，未核原披露"}）'
                for s in c['sources']
            )
            date_html = _format_tag_date(c['event_date'], src['published'])
            ai_suffix = ' ｜ AI相关' if c.get('ai_topic') else ''
            ex_suffix = ' ｜ 规则迁移参考' if c.get('boundary_exception', '').strip() else ''
            meta_parts = [f'事件日期：{c["event_date"]}', f'来源发布日：{src["published"]}', f'性质：{c["kind"]}']
            if c['section'] == 'policy':
                meta_parts.append('文号：' + c['document_no'])
            if c.get('data_period'):
                meta_parts.append('数据期间／口径：' + c['data_period'])
            ev_lines = [f'<div class="ev-line">{e("；".join(meta_parts))}。</div>']
            if c.get('boundary_exception', '').strip():
                ev_lines.append(f'<div class="ev-line"><b>规则迁移破例说明：</b>{e(c["boundary_exception"])}</div>')
            if c.get('note', '').strip():
                ev_lines.append(f'<div class="ev-line"><b>补充口径：</b>{e(c["note"])}</div>')
            ev_lines.append(f'<div class="ev-line"><b>研判边界：</b>{e(c["reasoning_boundary"])}</div>')
            ev_lines.append(f'<div class="ev-line"><b>原文来源：</b>{refs}</div>')
            if c.get('historical_comparison'):
                compare = '；'.join(f'<a href="{e(x["url"])}">{e(x["cycle"])}（{e(x["published"])}）</a>' for x in c['comparison_evidence'])
                ev_lines.append(f'<div class="ev-line"><b>历史比较依据：</b>{compare}</div>')

            a += [
                f'<div class="card" id="{cid}">',
                f'<h3>{e(c["title"])}</h3>',
                f'<div class="tags">{date_html} ｜ {e(c["kind"])} ｜ 来源：{e(src["publisher"])}{ai_suffix}{ex_suffix}</div>',
                f'<div class="fact">{e(c["fact"])}</div>',
                f'<div class="quote"><b>原文关键句：</b>“{e(src["quote"])}”</div>',
                f'<div class="scope"><b>适用对象：</b>{e(c["scope"])}</div>',
                f'<div class="verdict"><b>研判：</b>{e(c["verdict"])}</div>',
                f'<details class="evidence"><summary>口径、研判边界与原文来源（{len(c["sources"])} 条来源，点击展开）</summary><div class="ev-body">{"".join(ev_lines)}</div></details>',
                '</div>',
            ]
        a += ['</div>']

    if briefs:
        a += ['<div class="briefs"><div class="briefs-title">本期简讯（超出主卡上限或单行补充）</div><ul>']
        for b in briefs:
            short = SECTION_SHORT[b['section']]
            acc_label = '原始披露' if b['access'] == 'full_original' else '媒体全文'
            a += [
                f'<li>[{short}] <b>{e(b["title"])}</b>：{e(b["summary"])} '
                f'<a href="{e(b["url"])}">{e(b["publisher"])}（{e(b["published"])}，{acc_label}）</a></li>'
            ]
        a += ['</ul></div>']

    corrections = '；'.join(data['corrections']) or '本期无修正'
    footer_lines = [f'<div class="ev-line"><b>前期衔接：</b>{e(data["previous_review"])}</div>']
    if data['coverage_note'].strip():
        footer_lines.append(f'<div class="ev-line"><b>覆盖与缺口：</b>{e(data["coverage_note"])}</div>')
    a += [
        '<div class="footer">',
        f'<div class="footer-main">口径提醒／修正说明：{e(corrections)}</div>',
        f'<details class="footer-details"><summary>前期衔接与本期覆盖说明（点击展开）</summary><div class="ev-body">{"".join(footer_lines)}</div></details>',
        f'<div class="footer-main">本简报基于公开信息整理，不构成投资或经营建议。 · {ds}</div>',
        '</div></div></body></html>\n',
    ]
    return '\n'.join(a)


class Audit(HTMLParser):
    def __init__(self):
        super().__init__(convert_charrefs=True)
        self.stack = []
        self.errors = []
        self.sections = []
        self.cards = 0
        self.card_ids = []
        self.ext_links = []
        self.toc_anchors = []
        self.bodytext = []
        self.non_quote_text = []
        self.hidden = 0

    def _in_class(self, target_cls):
        return any(target_cls in cls.split() for _, cls in self.stack)

    def handle_starttag(self, tag, attrs):
        attrs = dict(attrs); cls = attrs.get('class', '')
        if tag in ('img', 'u', 'script', 'iframe', 'object', 'embed', 'link'):
            self.errors.append('禁用标签：' + tag)
        if any(k.startswith('on') or k == 'style' for k in attrs):
            self.errors.append('不接受内联样式或事件属性')
        if tag == 'span':
            parent = self.stack[-1] if self.stack else ('', '')
            allowed = (
                (cls == 'date' and parent == ('div', 'tags'))
                or (cls == 'chip' and parent == ('div', 'chips'))
                or (cls == 'pill' and parent == ('div', 'sec-head'))
                or (not cls and parent == ('div', 'meta'))
            )
            if not allowed:
                self.errors.append('span角色不符合模板')
        if tag == 'div' and 'section' in cls.split():
            self.sections.append(cls)
        if tag == 'div' and cls == 'card':
            self.cards += 1
            cid = attrs.get('id', '')
            if cid:
                self.card_ids.append(cid)
        if tag == 'a':
            href = attrs.get('href', '')
            if self._in_class('toc') and TOC_ANCHOR.fullmatch(href):
                self.toc_anchors.append(href[1:])
            else:
                try:
                    self.ext_links.append(url(href))
                except ValueError as ex:
                    self.errors.append(str(ex))
        if tag == 'style':
            self.hidden += 1
        if tag not in ('meta', 'br', 'hr', 'img', 'link', 'input'):
            self.stack.append((tag, cls))

    def handle_endtag(self, tag):
        if tag == 'style':
            self.hidden -= 1
        if not self.stack or self.stack[-1][0] != tag:
            self.errors.append('标签闭合不匹配：' + tag)
        else:
            self.stack.pop()

    def handle_data(self, value):
        if not self.hidden:
            self.bodytext.append(value)
            if not self._in_class('quote'):
                self.non_quote_text.append(value)


def check(html, data=None):
    a = Audit(); a.feed(html); a.close()
    errors = list(a.errors)
    if a.stack:
        errors.append('存在未闭合标签')
    if a.sections != ['section ' + s[1] for s in SECTIONS]:
        errors.append('三节名称／顺序／class不符')
    if not (0 <= a.cards <= 9):
        errors.append('卡片数量越界')
    if html.count('font-size: 14px') != 1 or html.count('max-width: 880px') != 1:
        errors.append('14px／880px次数不符')
    styles = re.findall(r'<style>\s*([\s\S]*?)</style>', html)
    if len(styles) != 1 or styles[0].strip() != (ASSETS / 'style.css').read_text(encoding='utf-8').strip():
        errors.append('CSS与固定样式不同')
    if a.toc_anchors and set(a.toc_anchors) != set(a.card_ids):
        errors.append('速览目录锚点与卡片ID不一致')
    non_quote_content = '\n'.join(a.non_quote_text)
    for word in FORBIDDEN:
        if word in non_quote_content:
            errors.append('禁用表达：' + word)
    content = '\n'.join(a.bodytext)
    if MD_RESIDUE_RE.search(content):
        errors.append('残留Markdown')
    if len(a.ext_links) < a.cards:
        errors.append('来源链接不足，每卡至少一个')
    if data is not None:
        data_errors, _ = lint_data(data)
        if data_errors:
            errors.extend(data_errors)
        elif html != render(data):
            errors.append('成品与本期输入不一致')
    return errors, sorted(set(m.group() for m in RISK.finditer(non_quote_content)))


def check_output_dir(out, skill):
    """安装位置可迁移；只保护Skill本身及按结构识别出的知识库。"""
    out = out.expanduser().resolve()
    skill = skill.resolve()
    require(not out.is_relative_to(skill), '运行输出不能写入Skill包')
    for parent in skill.parents:
        if ((parent / '原始材料').is_dir() and
                (parent / '规范与工具').is_dir() and
                (parent / 'AGENTS.md').is_file()):
            require(not out.is_relative_to(parent), '运行输出须在库外；正式入库另按知识库规则')
            break
    return out


def resolve_version_dir(base_out, target_names, auto_version=False):
    conflicts = [n for n in target_names if (base_out / n).exists()]
    if not conflicts:
        return base_out, False
    if not auto_version:
        raise ValueError('同名成品或证据已存在，拒绝覆盖；如需另起版本请传 --auto-version 或先归档旧版')
    ver = 2
    while True:
        cand = base_out / f'v{ver}'
        if not cand.exists():
            return cand, True
        ver += 1


def main():
    p = argparse.ArgumentParser(description=__doc__)
    sub = p.add_subparsers(dest='mode', required=True)

    l_cmd = sub.add_parser('lint', help='批量校验输入JSON全部字段与口径规则')
    l_cmd.add_argument('input', type=Path)

    r_cmd = sub.add_parser('render', help='渲染单页HTML与证据JSON（含可选线索池）')
    r_cmd.add_argument('input', type=Path)
    r_cmd.add_argument('--output-dir', type=Path, required=True)
    r_cmd.add_argument('--auto-version', action='store_true', help='遇到同名成品时自动写入v2/v3子目录，不覆盖或删除旧版')
    r_cmd.add_argument('--leads-dir', type=Path, help='可选：同步写入共享线索池目录')

    c_cmd = sub.add_parser('check', help='核对HTML成品结构与输入一致性')
    c_cmd.add_argument('html', type=Path)
    c_cmd.add_argument('--input', type=Path)

    args = p.parse_args()
    try:
        input_bytes = args.input.read_bytes() if getattr(args, 'input', None) else None
        data = json.loads(input_bytes) if input_bytes is not None else None

        if args.mode == 'lint':
            errors, warnings = lint_data(data)
            for w in warnings:
                print('人工复核提示｜' + w)
            if errors:
                for i, err in enumerate(errors, 1):
                    print(f'FAIL[{i}]｜{err}', file=sys.stderr)
                print(f'FAIL｜共发现 {len(errors)} 项问题，请全部修正后再渲染', file=sys.stderr)
                return 1
            briefs_n = len(data.get('briefs') or [])
            leads_n = len(data.get('leads') or [])
            print(f'PASS｜输入字段与口径检查通过｜主卡 {len(data["cards"])} 条，简讯 {briefs_n} 条，线索 {leads_n} 条')
            return 0

        if args.mode == 'render':
            html = render(data)
            errors, warnings = check(html, data)
            require(not errors, '；'.join(errors))
            skill = Path(__file__).resolve().parents[1]
            base_out = check_output_dir(args.output_dir, skill)
            name = data['brief_date'] + '-' + BRIEF_TITLE
            has_leads = bool(data.get('leads'))
            leads_name = data['brief_date'] + '-线索池.json'
            target_names = [name + '.html', name + '-证据.json'] + ([leads_name] if has_leads else [])
            out, versioned = resolve_version_dir(base_out, target_names, auto_version=args.auto_version)
            hp = out / (name + '.html')
            ep = out / (name + '-证据.json')
            lp = (out / leads_name) if has_leads else None

            shared_lp = None
            if has_leads and args.leads_dir:
                shared_base = check_output_dir(args.leads_dir, skill)
                shared_out, _ = resolve_version_dir(shared_base, [leads_name], auto_version=args.auto_version)
                shared_lp = shared_out / leads_name

            out.mkdir(parents=True, exist_ok=True)
            if shared_lp is not None:
                shared_lp.parent.mkdir(parents=True, exist_ok=True)
            made = []
            try:
                with ep.open('xb') as f:
                    made.append(ep); f.write(input_bytes)
                with hp.open('x', encoding='utf-8') as f:
                    made.append(hp); f.write(html)
                if lp is not None:
                    leads_bytes = (json.dumps(build_leads_payload(data), ensure_ascii=False, indent=2) + '\n').encode('utf-8')
                    with lp.open('xb') as f:
                        made.append(lp); f.write(leads_bytes)
                    if shared_lp is not None:
                        with shared_lp.open('xb') as f:
                            made.append(shared_lp); f.write(leads_bytes)
            except Exception:
                for fp in made:
                    if fp.exists():
                        fp.unlink()
                raise
            if versioned:
                print('版本目录：' + str(out))
            print('HTML：' + str(hp))
            print('证据：' + str(ep))
            if lp is not None:
                print('线索池：' + str(lp))
            if shared_lp is not None:
                print('共享线索池：' + str(shared_lp))
        else:
            html = args.html.read_text(encoding='utf-8')
            errors, warnings = check(html, data)
            if data is not None:
                require(args.html.name == data['brief_date'] + '-' + BRIEF_TITLE + '.html', '成品文件名与本期日期不一致')
            require(not errors, '；'.join(errors))

        for w in warnings:
            print('人工复核提示｜' + w)
        print('PASS｜字段与结构通过；不代表来源已联网核实或研判成立')
        return 0
    except (OSError, ValueError, TypeError, KeyError, AttributeError) as ex:
        print('FAIL｜' + str(ex), file=sys.stderr)
        return 1


if __name__ == '__main__':
    sys.exit(main())
