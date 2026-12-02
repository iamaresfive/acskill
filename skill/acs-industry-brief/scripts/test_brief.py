"""离线合成用例（v1.5）；example.invalid不是新闻来源，不计真实采编验证。"""
import importlib.util
import json
from pathlib import Path
import subprocess
import shutil
import sys
import tempfile
import unittest

SCRIPT = Path(__file__).with_name('brief.py')
spec = importlib.util.spec_from_file_location('brief', SCRIPT)
m = importlib.util.module_from_spec(spec); spec.loader.exec_module(m)


def full_search_log():
    items = []
    for bid in m.REQUIRED_BASELINES:
        items.append({
            'baseline_id': bid,
            'direction': f'合成基线{bid}',
            'queries': [f'模拟检索词-{bid}'],
            'outcome': '采用',
        })
    return items


def fixture(n=6):
    cards = []
    for i in range(n):
        sec = ['policy', 'market', 'sentiment'][i % 3]
        cards.append({
            'section': sec,
            'kind': {'policy': '合规提示', 'market': '机构经营', 'sentiment': '司法风险'}[sec],
            'title': f'合成测试事项{i}，仅用于排版验收',
            'fact': '以下均为虚构测试材料，不是实际新闻。',
            'scope': '虚构测试对象',
            'event_date': '2000-01-01',
            'data_period': '合成测试期间，不是真实报表',
            'verdict': '该用例只检验字段及版式处理，不形成行业判断。',
            'reasoning_boundary': '合成输入，不可作为业务证据。',
            'document_no': '测试字〔2000〕1号',
            'note': '',
            'sources': [{
                'publisher': '虚构测试发布者',
                'title': '合成原文',
                'published': '2000-01-01',
                'url': f'https://example.invalid/testing/{i}',
                'access': 'full_original',
                'quote': '仅供离线测试',
            }],
        })
    sec_counts = {'policy': 0, 'market': 0, 'sentiment': 0}
    for c in cards:
        sec_counts[c['section']] += 1
    empty_audit = {}
    for sec, cnt in sec_counts.items():
        if cnt == 0:
            empty_audit[sec] = {
                'queries': [f'合成空节检索-{sec}'],
                'hits': '仅命中历史旧闻',
                'why_unused': '超出本期时间窗且无新增事实',
            }
    return {
        'brief_date': '2000-01-02',
        'editor_reviewed': True,
        'focus': '合成测试，不是正式简报。',
        'keywords': ['合成', '离线', '测试'],
        'search_log': full_search_log(),
        'empty_section_audit': empty_audit,
        'previous_review': '没有真实历史材料，未核真实重复。',
        'coverage_note': '合成测试，不计真实使用。',
        'corrections': [],
        'cards': cards,
    }


class Tests(unittest.TestCase):
    def test_full_round_trip_and_v15_layout(self):
        d = fixture(6); h = m.render(d); errors, _ = m.check(h, d)
        self.assertEqual(errors, [])
        self.assertIn('<title>公考培训行业动态简报 2000-01-02</title>', h)
        self.assertIn('2000-01-02（周日）', h)
        self.assertEqual(h.count('<div class="card" id="card-'), 6)
        self.assertEqual(h.count('<details class="evidence">'), 6)
        self.assertEqual(h.count('<div class="quote">'), 6)
        self.assertEqual(h.count('<div class="scope">'), 6)
        self.assertIn('<div class="toc">', h)
        self.assertEqual(h.count('href="#card-'), 6)
        self.assertEqual(h.count('href="https://example.invalid/'), 6)

    def test_shortage_threshold_and_zero_sections(self):
        # v1.5: 6-8条目标，>=6条无需强制填coverage_note
        d6 = fixture(6); d6['coverage_note'] = ''
        self.assertEqual(m.check(m.render(d6), d6)[0], [])
        # 少于6条必须填coverage_note
        for n in (0, 1, 3, 5):
            d = fixture(n); self.assertEqual(m.check(m.render(d), d)[0], [])
            d['coverage_note'] = ''
            with self.assertRaises(ValueError):
                m.render(d)

    def test_empty_section_without_audit_fails(self):
        d = fixture(2)  # sentiment 为空
        self.assertEqual(m.check(m.render(d), d)[0], [])
        d['empty_section_audit'] = {}
        with self.assertRaises(ValueError):
            m.render(d)
        d['empty_section_audit'] = {'sentiment': {'queries': [], 'hits': '无', 'why_unused': ''}}
        with self.assertRaises(ValueError):
            m.render(d)

    def test_search_log_over_6_groups_and_baseline_gate(self):
        # 14项基线 + 2项补充 = 16组，必须通过
        d = fixture(6)
        d['search_log'].append({
            'baseline_id': 'EXTRA',
            'direction': '月末补充',
            'queries': ['模拟补充词'],
            'outcome': '命中未用',
            'reason': '与上期重复',
        })
        d['search_log'].append({
            'baseline_id': 'EXT-01',
            'direction': '大促补充',
            'queries': ['双十二招生'],
            'outcome': '无命中',
        })
        self.assertEqual(m.check(m.render(d), d)[0], [])
        # 命中未用缺 reason 须失败
        d_bad_reason = fixture(6)
        d_bad_reason['search_log'][0]['outcome'] = '命中未用'
        with self.assertRaises(ValueError):
            m.render(d_bad_reason)
        # 缺任一必跑基线项须失败
        d_missing = fixture(6)
        d_missing['search_log'].pop()
        with self.assertRaises(ValueError):
            m.render(d_missing)

    def test_capital_closing_only_and_industry_stage_gate(self):
        # 资本动作：盘中／开盘／缺收盘／缺交易日均须 FAIL
        for bad_dp in ('2000-01-01 盘中数据', '2000-01-01 开盘九分钟', '2000-01-01 走势', '当日收盘'):
            d = fixture(6)
            d['cards'][1]['kind'] = '资本动作'
            d['cards'][1]['data_period'] = bad_dp
            with self.assertRaises(ValueError):
                m.render(d)
        d_ok = fixture(6)
        d_ok['cards'][1]['kind'] = '资本动作'
        d_ok['cards'][1]['data_period'] = '2000-01-01收盘'
        self.assertEqual(m.check(m.render(d_ok), d_ok)[0], [])

        # 行业数据：须含报名期／缴费确认／最终之一
        d_ind = fixture(6)
        d_ind['cards'][1]['kind'] = '行业数据'
        d_ind['cards'][1]['data_period'] = '2000-01-01 统计口径'
        with self.assertRaises(ValueError):
            m.render(d_ind)
        for stage in ('报名期（截至2000-01-01）', '缴费确认口径（2000-01-01）', '最终录用统计（2000-01-01）'):
            d_ind['cards'][1]['data_period'] = stage
            self.assertEqual(m.check(m.render(d_ind), d_ind)[0], [])

    def test_quote_allows_second_person_while_body_forbids(self):
        d = fixture(6)
        d['cards'][0]['sources'][0]['quote'] = '经查，你单位发布虚假宣传广告，现责令你单位限期整改。'
        h = m.render(d)
        self.assertEqual(m.check(h, d)[0], [])
        self.assertIn('你单位发布虚假宣传广告', h)
        # 正文仍禁用第二人称
        d_bad = fixture(6)
        d_bad['cards'][0]['verdict'] = '你单位应当注意合规。'
        with self.assertRaises(ValueError):
            m.render(d_bad)

    def test_briefs_section_and_9_card_cap(self):
        d = fixture(9)
        d['briefs'] = [
            {
                'section': 'policy',
                'title': '某地市局发布合规提示',
                'summary': '要求考录类培训机构明码标价并公示退费规则。',
                'published': '2000-01-01',
                'publisher': '虚构市监局',
                'url': 'https://example.invalid/brief/1',
                'access': 'full_original',
            },
            {
                'section': 'market',
                'title': '某机构新增线下自习点',
                'summary': '公告披露新增2处教学点。',
                'published': '2000-01-01',
                'publisher': '虚构财经媒体',
                'url': 'https://example.invalid/brief/2',
                'access': 'full_media',
            },
        ]
        h = m.render(d)
        self.assertEqual(m.check(h, d)[0], [])
        self.assertIn('<div class="briefs">', h)
        self.assertIn('9 条 ＋ 2 条简讯', h)
        # 超过9张主卡仍报错
        d10 = fixture(10)
        with self.assertRaises(ValueError):
            m.render(d10)

    def test_boundary_exception_cap_two(self):
        d = fixture(6)
        d['cards'][0]['boundary_exception'] = '主体为复读机构，但违法广告1000元裁量口径可直接迁移至考录培训。'
        d['cards'][1]['boundary_exception'] = '主体为技工学校，但明码标价违法认定可直接迁移。'
        h = m.render(d)
        self.assertEqual(m.check(h, d)[0], [])
        self.assertEqual(h.count('规则迁移破例说明'), 2)
        # 第3条破例须 FAIL
        d['cards'][2]['boundary_exception'] = '第3条破例应被拦截。'
        with self.assertRaises(ValueError):
            m.render(d)

    def test_leads_pool_and_5_day_expiry(self):
        d = fixture(6)
        d['leads'] = [{
            'lead': '某地预付式条例二审稿',
            'first_seen': '1999-12-29',  # 4天，允许继续跟踪
            'next_step': '核查人大网正式通过稿',
            'due_date': '2000-01-04',
            'status': 'tracking',
        }]
        self.assertEqual(m.check(m.render(d), d)[0], [])
        # 超过5天仍 tracking 须 FAIL
        d['leads'][0]['first_seen'] = '1999-12-27'  # 6天
        with self.assertRaises(ValueError):
            m.render(d)
        # 标为 dropped 且写明理由则通过
        d['leads'][0]['status'] = 'dropped'
        d['leads'][0]['drop_reason'] = '连续跟踪6天未公布正式条款，暂退出线索池'
        self.assertEqual(m.check(m.render(d), d)[0], [])

    def test_source_gate_and_policy_primary(self):
        for access in ('search_snippet', 'unread', 'full_media'):
            d = fixture(); d['cards'][0]['sources'][0]['access'] = access
            with self.assertRaises(ValueError):
                m.render(d)
        d = fixture(); d['cards'][1]['sources'][0]['access'] = 'full_media'
        self.assertIn('仅核媒体全文，未核原披露', m.render(d))

    def test_no_fake_review_or_future_source(self):
        d = fixture(); d['editor_reviewed'] = False
        with self.assertRaises(ValueError):
            m.render(d)
        d = fixture(); d['cards'][0]['sources'][0]['published'] = '2000-01-03'
        with self.assertRaises(ValueError):
            m.render(d)

    def test_new_kinds_and_ai_topic_unlocked(self):
        d = fixture(); d['cards'][1]['kind'] = '报名日程'
        with self.assertRaises(ValueError):
            m.render(d)
        d = fixture(6)
        d['cards'][1]['kind'] = 'AI落地'; d['cards'][1]['ai_topic'] = True
        d['cards'][2]['kind'] = '平台治理'; d['cards'][2]['ai_topic'] = True
        h = m.render(d)
        self.assertEqual(m.check(h, d)[0], [])
        self.assertEqual(h.count(' ｜ AI相关'), 2)
        self.assertIn(' · AI]', h)

    def test_event_date_vs_published_date_display(self):
        d = fixture(6)
        d['cards'][1]['event_date'] = '2000-01-01'
        d['cards'][1]['sources'][0]['published'] = '2000-01-02'
        d['cards'][2]['event_date'] = '未披露'
        d['cards'][2]['sources'][0]['published'] = '2000-01-02'
        h = m.render(d)
        self.assertEqual(m.check(h, d)[0], [])
        self.assertIn('<span class="date">2000-01-01</span>（披露：2000-01-02）', h)
        self.assertIn('<span class="date">2000-01-02</span>（事件日未披露）', h)

    def test_history_gate(self):
        d = fixture(); d['cards'][0]['historical_comparison'] = True
        with self.assertRaises(ValueError):
            m.render(d)
        d['cards'][0]['comparison_evidence'] = [
            {'cycle': str(i), 'published': f'199{i}-01-01', 'url': f'https://example.invalid/{i}', 'quote': '合成对照', 'access': 'full_original'}
            for i in range(3)
        ]
        self.assertEqual(m.check(m.render(d), d)[0], [])

    def test_injection_escape_and_unsafe_url(self):
        d = fixture(); d['cards'][0]['fact'] = '<script>alert(1)</script> & "测试"'
        h = m.render(d); self.assertNotIn('<script>', h); self.assertIn('&lt;script&gt;', h)
        d['cards'][0]['sources'][0]['url'] = 'javascript:alert(1)'
        with self.assertRaises(ValueError):
            m.render(d)

    def test_tamper_link_anchor_and_css(self):
        d = fixture(); h = m.render(d)
        self.assertTrue(m.check(h.replace('虚构测试对象', '擅改适用对象', 1), d)[0])
        self.assertTrue(m.check(h.replace('href="https://example.invalid/testing/0"', 'href="javascript:alert(1)"'), d)[0])
        self.assertTrue(m.check(h.replace('href="#card-1"', 'href="#card-99"', 1))[0])
        self.assertTrue(m.check(h.replace('max-width: 880px', 'max-width: 900px'), d)[0])

    def test_forbidden_language_and_extra_tags(self):
        d = fixture(); h = m.render(d)
        self.assertTrue(m.check(h.replace('该用例', '建议立即', 1))[0])
        self.assertTrue(m.check(h.replace('虚构测试对象', '<span>新增正文标签</span>', 1))[0])
        self.assertTrue(m.check(h.replace('虚构测试对象', '<img src="x">', 1))[0])

    def test_cli_lint_reports_all_errors(self):
        with tempfile.TemporaryDirectory() as tmp:
            td = Path(tmp); ip = td / 'bad.json'
            d = fixture(2)
            d['keywords'] = ['只有两词', '差一个']
            d['search_log'].pop()
            d['empty_section_audit'] = {}
            ip.write_text(json.dumps(d, ensure_ascii=False), encoding='utf-8')
            p = subprocess.run([sys.executable, '-B', str(SCRIPT), 'lint', str(ip)], capture_output=True, text=True)
            self.assertNotEqual(p.returncode, 0)
            self.assertIn('FAIL[1]', p.stderr)
            self.assertIn('FAIL[2]', p.stderr)
            self.assertIn('FAIL[3]', p.stderr)

    def test_cli_no_overwrite_and_auto_version_and_leads(self):
        with tempfile.TemporaryDirectory() as tmp:
            td = Path(tmp); ip = td / 'input.json'
            d = fixture(6)
            payload = json.dumps(d, ensure_ascii=False).encode('utf-8')
            ip.write_bytes(payload)
            cmd = [sys.executable, '-B', str(SCRIPT), 'render', str(ip), '--output-dir', str(td / 'out')]
            p = subprocess.run(cmd, capture_output=True); self.assertEqual(p.returncode, 0, p.stderr)
            out_names = sorted(x.name for x in (td / 'out').iterdir())
            self.assertEqual(out_names, ['2000-01-02-公考培训行业动态简报-证据.json', '2000-01-02-公考培训行业动态简报.html'])
            v1_html_bytes = (td / 'out/2000-01-02-公考培训行业动态简报.html').read_bytes()
            # 默认拒绝覆盖
            p = subprocess.run(cmd, capture_output=True); self.assertNotEqual(p.returncode, 0)
            # --auto-version 自动写入 v2/ 和 v3/，同时输出线索池，且 v1 字节不变
            d['leads'] = [{
                'lead': '测试跨天线索',
                'first_seen': '2000-01-01',
                'next_step': '次日查原文',
                'due_date': '2000-01-03',
                'status': 'tracking',
            }]
            ip.write_text(json.dumps(d, ensure_ascii=False), encoding='utf-8')
            p2 = subprocess.run(cmd + ['--auto-version', '--leads-dir', str(td / 'pool')], capture_output=True, text=True)
            self.assertEqual(p2.returncode, 0, p2.stderr)
            self.assertTrue((td / 'out/v2/2000-01-02-公考培训行业动态简报.html').is_file())
            self.assertTrue((td / 'out/v2/2000-01-02-线索池.json').is_file())
            self.assertTrue((td / 'pool/2000-01-02-线索池.json').is_file())
            self.assertEqual((td / 'out/2000-01-02-公考培训行业动态简报.html').read_bytes(), v1_html_bytes)
            p3 = subprocess.run(cmd + ['--auto-version'], capture_output=True, text=True)
            self.assertEqual(p3.returncode, 0, p3.stderr)
            self.assertTrue((td / 'out/v3/2000-01-02-公考培训行业动态简报.html').is_file())
            # 无效输入不建目录
            d['cards'][0]['sources'][0]['access'] = 'snippet'
            ip.write_text(json.dumps(d, ensure_ascii=False), encoding='utf-8')
            bad = td / 'invalid'
            p_bad = subprocess.run([sys.executable, '-B', str(SCRIPT), 'render', str(ip), '--output-dir', str(bad)], capture_output=True)
            self.assertNotEqual(p_bad.returncode, 0); self.assertFalse(bad.exists())

    def test_cli_check_mismatch_fails(self):
        with tempfile.TemporaryDirectory() as tmp:
            td = Path(tmp); d = fixture(); ip = td / 'i.json'; ip.write_text(json.dumps(d))
            hp = td / '2000-01-02-公考培训行业动态简报.html'
            hp.write_text(m.render(d), encoding='utf-8')
            args = [sys.executable, '-B', str(SCRIPT), 'check', str(hp), '--input', str(ip)]
            self.assertEqual(subprocess.run(args, capture_output=True).returncode, 0)
            hp.write_text(hp.read_text(encoding='utf-8').replace('虚构测试对象', '被改动', 1), encoding='utf-8')
            self.assertNotEqual(subprocess.run(args, capture_output=True).returncode, 0)

    def test_portable_install_can_render_outside_package(self):
        with tempfile.TemporaryDirectory() as tmp:
            td = Path(tmp); package = td / 'acs-industry-brief'
            shutil.copytree(SCRIPT.parent.parent, package, ignore=shutil.ignore_patterns('__pycache__'))
            ip = td / 'input.json'; ip.write_text(json.dumps(fixture()))
            cmd = [sys.executable, '-B', str(package / 'scripts/brief.py'), 'render', str(ip), '--output-dir']
            p = subprocess.run(cmd + [str(td / 'output')], capture_output=True)
            self.assertEqual(p.returncode, 0, p.stderr)
            self.assertTrue((td / 'output/2000-01-02-公考培训行业动态简报.html').is_file())
            p = subprocess.run(cmd + [str(package / 'output')], capture_output=True)
            self.assertNotEqual(p.returncode, 0)
            self.assertFalse((package / 'output').exists())

    def test_identified_knowledge_vault_remains_protected(self):
        with tempfile.TemporaryDirectory() as tmp:
            td = Path(tmp); kb = td / '示例知识库'
            (kb / '原始材料').mkdir(parents=True); (kb / 'AGENTS.md').write_text('测试入口')
            package = kb / '规范与工具/工具/Skill/acs-industry-brief'
            shutil.copytree(SCRIPT.parent.parent, package, ignore=shutil.ignore_patterns('__pycache__'))
            ip = td / 'input.json'; ip.write_text(json.dumps(fixture()))
            cmd = [sys.executable, '-B', str(package / 'scripts/brief.py'), 'render', str(ip), '--output-dir']
            p = subprocess.run(cmd + [str(kb / '成品')], capture_output=True)
            self.assertNotEqual(p.returncode, 0)
            self.assertFalse((kb / '成品').exists())
            p = subprocess.run(cmd + [str(td / 'output')], capture_output=True)
            self.assertEqual(p.returncode, 0, p.stderr)


if __name__ == '__main__':
    unittest.main()
