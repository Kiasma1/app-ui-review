"""Exercise the publish CLI with synthetic local receipts only."""
import hashlib
import json
from pathlib import Path

from review_support import ReportCLI

SOURCE = 'foreground-qa/review-v1'
REGRESSION = Path(__file__).resolve().parent / 'fixtures' / 'regression-v1' / 'v2'


class ForegroundPublishTests(ReportCLI):
    def setUp(self):
        super().setUp()
        self.collect()
        self.folder = self.base / 'FG-01'
        self.folder.mkdir()

    def seal(self, build='v1', status='pass'):
        def write(name, data):
            raw = data if isinstance(data, bytes) else json.dumps(data).encode()
            (self.folder / name).write_bytes(raw)
            return hashlib.sha256(raw).hexdigest()

        header = dict(project='DemoNotes', build=build, runId=self.folder.name)
        session = dict(run=self.folder.name, registered=1, synthetic=False)
        check = dict(id='SAVE-001', source='retest', status=status, evidence='local-note.txt',
                     expect='hidden-expected', actual='hidden-observation')
        files = {
            'session.json': write('session.json', session),
            'end.json': write('end.json', dict(state=dict(session, state='stopped'), camera_closed=True)),
            'checks.json': write('checks.json', dict(header, checks=[check])),
            'events.jsonl': write('events.jsonl', dict(type='note', detail=dict(source='user', text='hidden-note'))),
        }
        entry = dict(id=check['id'], sha256=write(check['evidence'], b'hidden-readback'))
        index = dict(header, source=SOURCE, files=files, entries=[entry])
        return dict(source=SOURCE, runId=self.folder.name, sha256=write('review-index.json', index))

    def publish_sources(self, foreground, build='v1', extra=(), **review):
        content = dict(summary='Synthetic', reviewed=['s0'], issues=[], foreground=foreground, **review)
        self.command('publish', self.run_dir, self.write('review.json', content),
                     '--foreground-dir', self.folder, '--project', 'DemoNotes', '--build', build, *extra)
        html = (self.run_dir / 'report.html').read_text(encoding='utf-8')
        for private in ['hidden-expected', 'hidden-observation', 'hidden-note', 'hidden-readback', 'local-note.txt']:
            self.assertNotIn(private, html)
        return json.loads(html.split('id="data">')[1].split('</script>')[0])

    def test_foreground_only_binds_frame_without_requiring_background_or_exposing_notes(self):
        foreground = self.seal()
        foreground['bindings'] = [dict(caseId='SAVE-001', frameId='s0', state='page0')]
        model = self.publish_sources(foreground)
        self.assertEqual(model['gaps'], [])
        row, = model['checks']
        self.assertEqual((row['source'], row['caseId'], row['status'], row['frameId']),
                         (SOURCE, 'SAVE-001', 'pass', 's0'))
        self.assertEqual(model['foregroundNotes'], dict(user=1, ai=0, retest=0, confirmed=0))

    def test_three_sources_keep_opposing_results_pending_context_without_bindings(self):
        build = json.loads((REGRESSION / 'run.json').read_text(encoding='utf-8'))['build']
        qa = json.loads((REGRESSION / 'review.fragment.json').read_text(encoding='utf-8'))['qa']
        qa['bindings'] = []
        (self.base / 'manual.txt').write_text('saved', encoding='utf-8')
        manual = dict(caseId='SAVE-001', title='Save', status='pass', detail='Manual',
                      expected='saved', actual='saved', evidence='manual.txt')
        model = self.publish_sources(self.seal(build, 'fail'), build, ('--qa-dir', REGRESSION),
                                     qa=qa, checks=[manual])
        self.assertCountEqual([(c['source'], c['status']) for c in model['checks']],
                              [('manual', 'pass'), ('background-qa/regression-v1', 'pass'), (SOURCE, 'fail')])
        self.assertEqual([(g['id'], g['title']) for g in model['gaps']], [('SAVE-001', '行为条件待核')])
        self.assertTrue(model['frames'][0]['reviewed'])

    def test_mixed_sources_compare_valid_pairs_even_with_an_untested_row(self):
        foreground = self.seal(status='fail')
        foreground['bindings'] = [dict(caseId='SAVE-001', frameId='s0', state='page0')]
        (self.base / 'manual.txt').write_text('saved', encoding='utf-8')
        manual = dict(caseId='SAVE-001', title='Save', status='pass', detail='Manual',
                      expected='saved', actual='saved', evidence='manual.txt',
                      project='DemoNotes', build='v1', frameId='s0')
        model = self.publish_sources(foreground, checks=[manual, dict(manual, status='untested')])
        self.assertCountEqual([g['title'] for g in model['gaps']], ['行为证据不足', '行为结果不一致'])
        self.assertEqual([c['status'] for c in model['checks']], ['pass', 'untested', 'fail'])

    def test_missing_foreground_directory_keeps_visual_review(self):
        model = self.publish(foreground=self.seal())
        self.assertTrue(model['frames'][0]['reviewed'])
        self.assertTrue(model['gaps'])
        self.assertEqual(model['checks'], [])
