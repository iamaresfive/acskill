import importlib.util
import json
from pathlib import Path
import shutil
import subprocess
import sys
import tempfile
import unittest

BASE=Path(__file__).resolve().parents[1]
spec=importlib.util.spec_from_file_location('bootstrap',BASE/'scripts/bootstrap.py')
b=importlib.util.module_from_spec(spec); spec.loader.exec_module(b)

class BootstrapTests(unittest.TestCase):
    def setUp(self):
        self.temp=tempfile.TemporaryDirectory(); self.addCleanup(self.temp.cleanup)
        self.home=Path(self.temp.name); self.v=self.home/'vault'; self.v.mkdir()
    def plan(self, mode='new', config=None, name='plan'):
        b.plan(self.v,mode,config or {},self.home/name)
        return self.home/name/'plan.json'
    def run_tool(self,name,*args):
        return subprocess.run([sys.executable,str(self.v/'规范与工具/工具'/name),*map(str,args)],capture_output=True,text=True)
    def test_practice_modules(self):
        for i,mods in enumerate([[],['projects'],['judgment'],['projects','judgment']]):
            plan=self.plan(config={'modules':mods}, name='review-'+str(i))
            paths={a['path'] for a in json.loads(plan.read_text())['actions']}
            self.assertEqual('规范与工具/规范/复盘与复查.md' in paths,bool(mods))
            self.assertEqual('规范与工具/模板/项目复盘.md' in paths,'projects' in mods)
        b.apply(plan,True)
        self.assertIn('支持和反例',(self.v/'规范与工具/模板/判断卡.md').read_text())
        self.assertIn('复盘与复查',(self.v/'AGENTS.md').read_text())
        self.assertEqual(self.run_tool('治理检查.py').returncode,0)

    def test_judgment_module_plan(self):
        for enabled in (False, True):
            with self.subTest(enabled=enabled):
                plan=self.plan(config={'modules':['judgment'] if enabled else [], 'governance_dir':'管理/治理'}, name='judgment-'+str(enabled))
                data=json.loads(plan.read_text())
                paths={action['path'] for action in data['actions']}
                rule='管理/治理/规范/认知层规范.md'
                template='管理/治理/模板/判断卡.md'
                self.assertEqual(rule in paths, enabled)
                self.assertEqual(template in paths, enabled)
                if enabled:
                    b.apply(plan,True)
                    self.assertIn('../模板/判断卡.md',(self.v/rule).read_text())
                    self.assertIn('认知层规范',(self.v/'AGENTS.md').read_text())
    def test_new_chinese_and_portable(self):
        p=self.plan(config={'modules':['web','files','projects','collaboration','source-hashes']})
        self.assertEqual(list(self.v.iterdir()),[])
        with self.assertRaises(ValueError): b.apply(p,False)
        b.apply(p,True)
        self.assertFalse((self.v/'.second-brain').exists())
        for d in ['知识','原始材料','索引','规范与工具']: self.assertTrue((self.v/d).is_dir())
        result=self.run_tool('治理检查.py'); self.assertEqual(result.returncode,0,result.stdout+result.stderr)
        (self.v/'知识/a.md').write_text('# A\n')
        self.assertEqual(self.run_tool('治理检查.py').returncode,2)
        (self.v/'索引/知识全量索引.md').write_text('# Index\n[[知识/a]]\n')
        self.assertEqual(self.run_tool('治理检查.py').returncode,0)
        (self.v/'索引/知识全量索引.md').write_text('[[知识/a]]\n[[知识/a]]')
        self.assertEqual(self.run_tool('治理检查.py').returncode,2)
    def test_existing_preserved_and_repeat(self):
        for d in ['Notes','Attachments']: (self.v/d).mkdir()
        (self.v/'Notes/n.md').write_text('# N\n')
        (self.v/'Attachments/raw.bin').write_bytes(b'original')
        (self.v/'Index.md').write_text('[[Notes/n]]\n')
        (self.v/'AGENTS.md').write_text('# User rules\nDo not move notes.\n')
        originals={str(p.relative_to(self.v)):p.read_bytes() for p in self.v.rglob('*') if p.is_file()}
        c={'knowledge_roots':['Notes'],'source_roots':['Attachments'],'full_index':'Index.md','existing_rules':['AGENTS.md']}
        p=self.plan('existing',c); b.apply(p,True)
        for rel,content in originals.items():
            if rel=='AGENTS.md': self.assertTrue((self.v/rel).read_bytes().startswith(content))
            else: self.assertEqual((self.v/rel).read_bytes(),content)
        self.assertFalse((self.v/'知识').exists())
        self.assertEqual(b.apply(p,True)['installed'],0)
        p2=self.plan('existing',c,'again'); self.assertEqual(b.apply(p2,True)['installed'],0)
    def test_copied_vault_runs_without_original_vault_or_initializer(self):
        from unittest.mock import patch
        package=self.home/'initializer'; shutil.copytree(BASE,package)
        with patch.object(b,'PACKAGE',package):
            b.apply(self.plan(),True)
        index=self.v/'规范与工具/工具/工具索引.md'
        # Two ordinary packages share conventional filenames and use relative
        # resources; these are not ambiguous knowledge pages.
        for name in ['alpha','beta']:
            skill=self.v/'规范与工具/工具/Skill'/name
            (skill/'scripts').mkdir(parents=True); (skill/'references').mkdir()
            (skill/'SKILL.md').write_text('# Local tool\n[Usage](references/usage.md)\n')
            (skill/'references/usage.md').write_text('# Usage\nRun scripts/read.py\n')
            (skill/'scripts/read.py').write_text(
                'from pathlib import Path\n'
                'print((Path(__file__).resolve().parents[1]/"references/usage.md").read_text())\n')
            with index.open('a') as f: f.write(f'\n- [{name}](Skill/{name}/SKILL.md)\n')
        before={p.relative_to(self.v):p.read_bytes() for p in self.v.rglob('*') if p.is_file()}
        moved=self.home/'relocated'; shutil.copytree(self.v,moved)
        shutil.rmtree(self.v); shutil.rmtree(package)
        self.assertEqual({p.relative_to(moved):p.read_bytes() for p in moved.rglob('*') if p.is_file()},before)
        tool=moved/'规范与工具/工具/治理检查.py'
        result=subprocess.run([sys.executable,str(tool)],cwd=self.home,capture_output=True,text=True)
        self.assertEqual(result.returncode,0,result.stdout+result.stderr)
        report=json.loads(result.stdout)
        self.assertTrue(any(x['from']=='AGENTS.md' and x['target']=='规范与工具/工具/工具索引.md'
                            for x in report['resolved_links']))
        for name in ['alpha','beta']:
            result=subprocess.run([sys.executable,str(moved/f'规范与工具/工具/Skill/{name}/scripts/read.py')],
                                  cwd=self.home,capture_output=True,text=True)
            self.assertEqual(result.returncode,0,result.stderr)
            self.assertIn('# Usage',result.stdout)
        (moved/'规范与工具/工具/Skill/alpha/SKILL.md').unlink()
        result=subprocess.run([sys.executable,str(tool)],capture_output=True,text=True)
        self.assertEqual(result.returncode,2,result.stdout+result.stderr)
        self.assertIn('Skill/alpha/SKILL.md',result.stdout)
    def test_upgrade_preserves_user_tool_index_and_skill_packages(self):
        b.apply(self.plan(),True)
        index=self.v/'规范与工具/工具/工具索引.md'
        skill=self.v/'规范与工具/工具/Skill/user-tool'; skill.mkdir(parents=True)
        (skill/'SKILL.md').write_text('# User-maintained skill\n')
        (skill/'data.bin').write_bytes(b'user-owned resource')
        index.write_text('# User tools\n[User tool](Skill/user-tool/SKILL.md)\n')
        before={p:p.read_bytes() for p in [index,*skill.iterdir()]}
        # A later initializer revision must not reset the user-maintained list.
        from unittest.mock import patch
        with patch.object(b,'VERSION','1.2.1-test'):
            p=self.plan(name='upgrade'); b.apply(p,True)
        for path,data in before.items(): self.assertEqual(path.read_bytes(),data)
        self.assertEqual(self.run_tool('治理检查.py').returncode,0)
    def test_existing_tool_index_collision_is_not_overwritten(self):
        (self.v/'Notes').mkdir()
        index=self.v/'规范与工具/工具/工具索引.md'; index.parent.mkdir(parents=True)
        index.write_text('# Existing tools\n')
        p=self.plan('existing',{'knowledge_roots':['Notes']})
        self.assertIn('规范与工具/工具/工具索引.md',json.loads(p.read_text())['conflicts'])
        with self.assertRaises(ValueError): b.apply(p,True)
        self.assertEqual(index.read_text(),'# Existing tools\n')
        self.assertFalse((self.v/'AGENTS.md').exists())
    def test_new_repeat_preserves_index(self):
        b.apply(self.plan(),True)
        (self.v/'索引/知识全量索引.md').write_text('# user index\n')
        p=self.plan(name='again'); self.assertEqual(b.apply(p,True)['installed'],0)
        self.assertEqual((self.v/'索引/知识全量索引.md').read_text(),'# user index\n')
    def test_stale_plan_writes_nothing(self):
        p=self.plan(); (self.v/'unrelated.md').write_text('new work')
        with self.assertRaises(ValueError): b.apply(p,True)
        self.assertEqual(len(list(self.v.iterdir())),1)
    def test_existing_stale_authority(self):
        (self.v/'Notes').mkdir(); (self.v/'Rules.md').write_text('old')
        p=self.plan('existing',{'knowledge_roots':['Notes'],'existing_rules':['Rules.md']})
        (self.v/'Rules.md').write_text('changed')
        with self.assertRaises(ValueError): b.apply(p,True)
        self.assertFalse((self.v/'AGENTS.md').exists())
    def test_modified_owned_file_conflict(self):
        b.apply(self.plan(),True)
        rules=self.v/'规范与工具/规范/知识维护规范.md'; rules.write_text('user edit')
        p=self.plan(name='again')
        self.assertIn('规范与工具/规范/知识维护规范.md',json.loads(p.read_text())['conflicts'])
        with self.assertRaises(ValueError): b.apply(p,True)
        self.assertEqual(rules.read_text(),'user edit')
    def test_same_named_user_rule_reused(self):
        (self.v/'Notes').mkdir(); rules=self.v/'规范与工具/规范/结构约定.md'; rules.parent.mkdir(parents=True); rules.write_text('# User rules')
        p=self.plan('existing',{'knowledge_roots':['Notes'],'existing_rules':['规范与工具/规范/结构约定.md']})
        b.apply(p,True); self.assertEqual(rules.read_text(),'# User rules')
    def test_paths_overlap_and_symlink(self):
        for c in [{'governance_dir':'../outside'},{'governance_dir':'Tools'}, {'source_roots':['知识/raw']},{'full_index':'AGENTS.md'}]:
            with self.subTest(c=c), self.assertRaises(ValueError): self.plan(config=c)
        (self.v/'Notes').symlink_to(self.home)
        with self.assertRaises(ValueError): self.plan('existing',{'knowledge_roots':['Notes']})
    def test_index_cannot_replace_a_directory(self):
        for index in ['知识', '原始材料', '规范与工具', '规范与工具/']:
            with self.subTest(index=index), self.assertRaises(ValueError):
                self.plan(config={'full_index':index},name='directory-index')
            self.assertEqual(list(self.v.iterdir()),[])
            self.assertFalse((self.home/'directory-index').exists())
        # A file target cannot also be an ancestor of a configured directory.
        with self.assertRaises(ValueError):
            self.plan(config={'knowledge_roots':['资料/知识'],'full_index':'资料'},name='ancestor-index')
        self.assertEqual(list(self.v.iterdir()),[])
        (self.v/'Notes/Topic').mkdir(parents=True)
        with self.assertRaises(ValueError):
            self.plan('existing',{'knowledge_roots':['Notes'],'full_index':'Notes/Topic'},'existing-directory-index')
        self.assertFalse((self.home/'existing-directory-index').exists())
    def test_index_cannot_be_inside_sources(self):
        for index in ['原始材料/索引.md', '原始材料//索引.md', '原始材料/专题/索引.md']:
            with self.subTest(index=index), self.assertRaises(ValueError):
                self.plan(config={'full_index':index,'modules':['source-hashes']},name='source-index')
            self.assertEqual(list(self.v.iterdir()),[])
            self.assertFalse((self.home/'source-index').exists())
        (self.v/'Notes').mkdir(); (self.v/'Attachments').mkdir()
        source=self.v/'Attachments/Index.md'; source.write_text('# Original index\n')
        with self.assertRaises(ValueError):
            self.plan('existing',{'knowledge_roots':['Notes'],'source_roots':['Attachments'],
                                 'full_index':'Attachments/Index.md'},'existing-source-index')
        self.assertEqual(source.read_text(),'# Original index\n')
        self.assertFalse((self.v/'AGENTS.md').exists())
        self.assertFalse((self.home/'existing-source-index').exists())
    def test_knowledge_index_can_change_without_changing_sources(self):
        b.apply(self.plan(config={'full_index':'知识/总索引.md','modules':['source-hashes']}),True)
        candidate=self.home/'hash.json'
        self.assertEqual(self.run_tool('原件校验.py','prepare',candidate).returncode,0)
        self.assertEqual(self.run_tool('原件校验.py','commit',candidate).returncode,0)
        (self.v/'知识/笔记.md').write_text('# Note\n')
        (self.v/'知识/总索引.md').write_text('# Index\n[[知识/笔记]]\n')
        result=self.run_tool('治理检查.py'); self.assertEqual(result.returncode,0,result.stdout+result.stderr)
        self.assertEqual(self.run_tool('原件校验.py','check').returncode,0)
    def test_candidate_tampering(self):
        p=self.plan(); data=json.loads(p.read_text()); payload=p.parent/data['actions'][0]['payload']; payload.write_text('changed')
        with self.assertRaises(ValueError): b.apply(p,True)
        self.assertEqual(list(self.v.iterdir()),[])
    def test_source_baseline_stale_and_immutable(self):
        b.apply(self.plan(config={'modules':['source-hashes']}),True)
        source=self.v/'原始材料/a.txt'; source.write_text('one')
        candidate=self.home/'hash.json'
        self.assertEqual(self.run_tool('原件校验.py','prepare',candidate).returncode,0)
        source.write_text('two')
        self.assertNotEqual(self.run_tool('原件校验.py','commit',candidate).returncode,0)
        source.write_text('one')
        self.assertEqual(self.run_tool('原件校验.py','commit',candidate).returncode,0)
        self.assertEqual(self.run_tool('原件校验.py','check').returncode,0)
        source.unlink()
        self.assertNotEqual(self.run_tool('原件校验.py','prepare',self.home/'next.json').returncode,0)
    def test_raw_markdown_not_treated_as_knowledge(self):
        b.apply(self.plan(),True)
        (self.v/'原始材料/raw.md').write_text('[[missing in original]]')
        self.assertEqual(self.run_tool('治理检查.py').returncode,0)
    def test_cli_and_nested_existing_governance(self):
        (self.v/'Notes').mkdir()
        c={'knowledge_roots':['Notes'],'governance_dir':'Admin/Governance'}
        config=self.home/'config.json'; config.write_text(json.dumps(c))
        script=BASE/'scripts/bootstrap.py'
        p=subprocess.run([sys.executable,str(script),'plan',str(self.v),'--mode','existing','--config',str(config),'--output',str(self.home/'cli')],capture_output=True,text=True)
        self.assertEqual(p.returncode,0,p.stderr)
        p=subprocess.run([sys.executable,str(script),'apply',str(self.home/'cli/plan.json'),'--approved'],capture_output=True,text=True)
        self.assertEqual(p.returncode,0,p.stderr)
        p=subprocess.run([sys.executable,str(self.v/'Admin/Governance/工具/治理检查.py')],capture_output=True,text=True)
        self.assertEqual(p.returncode,0,p.stdout+p.stderr)
        self.assertFalse((self.v/'Admin/Governance/规范/写库规矩.md').exists())
    def test_agents_changed_during_render_rejected_and_retry_preserves_edit(self):
        from unittest.mock import patch
        (self.v/'Notes').mkdir(); agents=self.v/'AGENTS.md'; agents.write_text('# Original\n')
        render=b.render
        def race(root,mode,config):
            result=render(root,mode,config)
            agents.write_text('# Original\nNEW USER RULE\n')
            return result
        with patch.object(b,'render',race), self.assertRaisesRegex(ValueError,'input changed during planning'):
            self.plan('existing',{'knowledge_roots':['Notes']})
        self.assertIn('NEW USER RULE',agents.read_text())
        self.assertFalse((self.v/'规范与工具').exists())
        p=self.plan('existing',{'knowledge_roots':['Notes']},'retry')
        b.apply(p,True); self.assertIn('NEW USER RULE',agents.read_text())
    def test_encoded_index_uses_same_resolver_as_links(self):
        from urllib.parse import quote
        b.apply(self.plan(),True)
        (self.v/'知识/中文笔记.md').write_text('# 中文笔记\n')
        index=self.v/'索引/知识全量索引.md'
        for link in [quote('中文笔记'), '中文笔记', '中文笔记.md']:
            index.write_text('[['+link+']]\n')
            p=self.run_tool('治理检查.py');self.assertEqual(p.returncode,0,p.stdout+p.stderr)
        index.write_text('[['+quote('中文笔记')+']]\n[[中文笔记]]\n')
        p=self.run_tool('治理检查.py');self.assertEqual(p.returncode,2);self.assertIn('index_duplicate',p.stdout)
    def test_apply_failure_restores_written_files(self):
        from unittest.mock import patch
        p=self.plan(); real=b.atomic; count=[0]
        def fail(path,data):
            count[0]+=1
            if count[0]==2: raise OSError('simulated disk failure')
            return real(path,data)
        with patch.object(b,'atomic',fail), self.assertRaises(OSError): b.apply(p,True)
        self.assertFalse(any(x.is_file() for x in self.v.rglob('*')))

if __name__=='__main__': unittest.main()
