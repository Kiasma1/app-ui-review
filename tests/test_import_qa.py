import hashlib
import json
from pathlib import Path
import shutil

from review_support import LocalReview, ReportCLI
from import_qa import import_run

EXAMPLE = Path(__file__).parent / 'fixtures' / 'regression-v1'


def read(path):
    return json.loads(path.read_text(encoding='utf-8'))


def replace(path, obj):
    data = json.dumps(obj, ensure_ascii=False, separators=(',', ':')).encode()
    path.write_bytes(data)
    return hashlib.sha256(data).hexdigest()


def inputs(root):
    qa = read(root / 'review.fragment.json')['qa']
    frames = read(root / 'frames.stub.json')['frames']
    return (root, 'DemoNotes', frames[0]['version'], qa, frames)


class ImportTests(LocalReview):
    def setUp(self):
        super().setUp()
        self.root = self.base / 'qa'
        shutil.copytree(EXAMPLE / 'v2', self.root)
        self.args = list(inputs(self.root))
        self.run_data = read(self.root / 'run.json')
        self.row = self.run_data['rows'][0]
        self.index = read(self.root / 'proof-index.json')
        self.entry = self.index['entries'][0]
        self.proof = read(self.root / self.entry['path'])

    def export(self):
        self.index['runFileSha256'] = replace(self.root / 'run.json', self.run_data)
        replace(self.root / 'proof-index.json', self.index)
        return import_run(*self.args)

    def save_proof(self):
        self.entry['sha256'] = replace(self.root / self.entry['path'], self.proof)

    def test_shared_node_samples(self):
        expected = read(EXAMPLE / 'expected.json')
        for version in ['v1', 'v2']:
            result = import_run(*inputs(EXAMPLE / version))
            self.assertEqual(result['gaps'], [])
            check, = result['checks']
            self.assertEqual((check['status'], check['frameId']), (expected[version], 'save-after'))
            self.assertEqual(check['caseId'], 'SAVE-001')
            self.assertEqual(len(check['attempts']), 1)

    def test_reject_mismatched_packages(self):
        for key, bad in [('id','other'), ('project','other'), ('build','other'), ('scope','exploration'),
                         ('drift',['change']), ('artifacts', {'ok':True, 'after':['changed']}),
                         ('audit', {'ok':False}), ('schema', True)]:
            with self.subTest(field=key):
                original = self.run_data.copy()
                self.run_data[key] = bad
                result = self.export()
                self.assertEqual(result['checks'], [])
                self.assertTrue(result['gaps'])
                self.run_data = original
        self.args[3]['source'] = 'other'
        self.assertFalse(self.export()['checks'])

    def test_raw_byte_checks(self):
        for name in ['run.json', 'suite.snapshot.json']:
            p = self.root / name
            data = p.read_bytes()
            p.write_bytes(data + b'\n')
            self.assertFalse(import_run(*self.args)['checks'])
            p.write_bytes(data)

    def test_recompute_all_attempts_and_preserve_flaky_without_proof(self):
        self.row['attempts'].insert(0, dict(status='fail', reason='bad', evidence='gone.json'))
        self.row['status'] = 'flaky'
        self.proof['attemptIndex'] = self.entry['attemptIndex'] = 1
        self.save_proof()
        for self.row['status'] in ['flaky','pass']:
            check, = self.export()['checks']
            self.assertEqual(check['status'], 'flaky')
            self.assertEqual([a['status'] for a in check['attempts']], ['fail','pass'])
            self.assertTrue(check['proofGap'])

    def test_missing_or_modified_proof(self):
        for version, wanted in [('v1','fail'),('v2','pending')]:
            root = self.base / version
            shutil.copytree(EXAMPLE / version, root)
            (root / 'proof/reopen.json').write_bytes(b' ')
            check, = import_run(*inputs(root))['checks']
            self.assertEqual(check['status'], wanted)
            self.assertTrue(check['proofGap'])

    def test_automatic_proof_checks_contract_and_status_not_literal_outcome(self):
        self.entry['actual'] = self.proof['actual'] = '重开后，标题和正文均与保存前一致。'
        self.save_proof()
        self.assertEqual(self.export()['checks'][0]['status'], 'pass')
        for key, value in [('expected', 'different'), ('oracle', 'old'), ('status', 'fail'),
                           ('actual', 'other'), ('attemptIndex', False)]:
            original = self.proof.copy()
            self.proof[key] = value
            self.save_proof()
            self.assertEqual(self.export()['checks'][0]['status'], 'pending', key)
            self.proof = original

    def test_sealed_index_overrides_rewritten_index(self):
        self.run_data['proofs'] = dict(entries=[self.entry.copy()], gaps=[])
        self.assertEqual(self.export()['checks'][0]['status'], 'pass')
        self.entry['actual'] = self.proof['actual'] = 'changed'
        self.save_proof()
        self.assertEqual(self.export()['checks'][0]['status'], 'pending')

    def test_manual_proof(self):
        suite = read(self.root / 'suite.snapshot.json')
        suite['cases'][0]['driver'] = 'manual'
        sha = replace(self.root / 'suite.snapshot.json', suite)
        self.run_data['suiteHash'] = self.index['suiteHash'] = sha
        self.proof = {k:self.proof[k] for k in ('project','build','runId','caseId','oracle','actual')}
        self.proof.update(device='simulator', tester='reviewer', status='pass', time='2026-09-01T08:00:00.000Z')
        self.save_proof()
        ref = dict(type='json', path=self.entry['path'], sha256=self.entry['sha256'])
        self.row['manual'] = [dict(self.proof, evidence=ref)]
        self.row['attempts'][0]['reason'] = self.proof['actual']
        self.assertEqual(self.export()['checks'][0]['status'], 'pass')
        self.row['manual'][0]['device'] = 'other'
        self.assertEqual(self.export()['checks'][0]['status'], 'pending')

    def test_unselected_and_not_attempted_are_untested(self):
        self.row.update(status='untested', attempts=[])
        self.index['entries'] = []
        for selected in (True, False):
            self.row['selected'] = selected
            self.run_data['plan']['ids'] = [self.row['id']] if selected else []
            check, = self.export()['checks']
            self.assertEqual(check['status'], 'untested')

    def test_frame_mismatch_removes_link_only(self):
        for binding in [{'frameId':'no'}, {'frameId':'save-after','state':'wrong'}]:
            self.args[3]['bindings'] = [dict(binding, caseId='SAVE-001')]
            result = self.export()
            self.assertTrue(result['gaps'])
            self.assertNotIn('frameId', result['checks'][0])
            self.assertEqual(result['checks'][0]['status'], 'pass')

    def test_missing_one_observation_leaves_other_rows_usable(self):
        suite = read(self.root / 'suite.snapshot.json')
        suite['cases'].append(dict(suite['cases'][0], id='OTHER'))
        self.run_data['suiteHash'] = self.index['suiteHash'] = self.proof['suiteHash'] = replace(
            self.root / 'suite.snapshot.json', suite)
        self.save_proof()
        self.run_data['audit']['cases'] = 2
        self.run_data['plan']['ids'].append('OTHER')
        self.run_data['rows'].append(dict(self.row, id='OTHER'))
        result = self.export()
        self.assertEqual([c['status'] for c in result['checks']], ['pass','pending'])
        self.assertTrue(result['gaps'])


class PublishTests(ReportCLI):
    def test_publish_keeps_conflicting_manual_result_separate(self):
        self.collect()
        root, project, build, qa, _ = inputs(EXAMPLE / 'v1')
        qa['bindings'] = []
        (self.base / 'manual.txt').write_text('saved')
        check = dict(caseId='SAVE-001',title='Test',status='pass',detail='Manual',
                     expected='saved',actual='saved',evidence='manual.txt')
        self.write('review.json', dict(summary='Test',reviewed=[],issues=[],checks=[check],qa=qa))
        self.command('publish', self.run_dir,self.review_file,'--qa-dir',root,'--project',project,'--build',build)
        html = (self.run_dir/'report.html').read_text(encoding='utf-8')
        data = json.loads(html.split('id="data">')[1].split('</script>')[0])
        self.assertEqual({x['status'] for x in data['checks']}, {'pass','fail'})
        self.assertTrue(data['gaps'])
        self.assertFalse(data['frames'][0]['reviewed'])
        self.assertNotIn(str(root),html)
        self.assertNotIn('proof/reopen.json',html)

    def test_missing_qa_dir_keeps_visual_result(self):
        self.collect()
        model = self.publish(qa=inputs(EXAMPLE/'v2')[3])
        self.assertTrue(model['frames'][0]['reviewed'])
        self.assertTrue(model['gaps'])
        self.assertEqual(model['checks'], [])
