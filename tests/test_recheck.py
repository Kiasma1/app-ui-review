"""Exercise the real FrameTack capture, feedback, track and offline export on disposable data."""
from hashlib import sha256
import json
import re
import shutil
import unittest
from PIL import Image

from review_support import ReportCLI
from recheck import comparison


def read(path):
    return json.loads(path.read_text(encoding='utf-8'))


def target(v):
    return dict(platform='Web', version=v, mode='screenshot', scale=1, device='test',
                build=sha256(v.encode()).hexdigest(), theme='light', font='default', input='query=demo')


class Conditions(unittest.TestCase):
    def test_missing_or_changed_conditions_never_compare(self):
        old = dict(target('v1'), width=100, height=60, state='results')
        new = dict(old, **target('v2'))
        self.assertFalse(comparison(old, new))
        for key in ['platform', 'device', 'theme', 'font', 'input', 'state', 'mode', 'width', 'height', 'scale']:
            self.assertTrue(comparison(old, dict(new, **{key: 'different'})))
            self.assertTrue(comparison(dict(old, **{key: None}), new))
        self.assertTrue(comparison(old, dict(new, build=old['build'])))
        self.assertTrue(comparison(old, dict(new, build='v2')))


class Recheck(ReportCLI):
    def prepare(self, stage='accepted', unknown=False, same=False):
        self.board = self.run_dir / 'board'
        self.out = self.base / 'next'
        for version, color in [('v1', 'navy'), ('v2', 'navy' if same else 'teal')]:
            image = Image.new('RGB', (100, 60), 'white')
            image.paste(color, (0, 0, 50, 30))
            image.save(self.base / (version + '.png'))
        first = target('v1')
        if unknown:
            del first['scale']
        initial = dict(title='Notes', targets={'demo': first}, cases=[
            dict(id=key, title='List', target='demo', state='list', group='old', source='v1.png')
            for key in ['list', 'second']])
        self.command('collect', self.write('original.json', initial), self.run_dir)
        pins = [dict(frame=f, id='SAME', x=.5, y=.5, severity='minor', text='contrast') for f in ['list','second']]
        self.publish(reviewed=['list', 'second'], issues=pins)
        if stage:
            self.decide(self.board, stage)
        self.plan = dict(title='Recheck', targets={'demo': target('v2')}, revision=self.live()['revision'],
                         cases=[dict(id='fixed', title='List', target='demo', state='list', group='new',
                                     source='v2.png', parent='list')],
                         reviewed=['fixed'], events=[dict(frame='list', id='SAME', after='fixed',
                                                        result='pass', comment='visible on light background')])

    def live(self):
        return json.loads(self.frame('feedback', self.board, '--json'))

    def decide(self, board, stage):
        events = self.write('changes.json', [dict(frame='old/list.html', id='SAME', stage=stage, comment='decision')])
        current = json.loads(self.frame('feedback', board, '--json'))
        self.frame('track', board, '--revision', current['revision'], '--changes', events)

    def submit(self, *opts, apply=True, error=None):
        info = self.command('recheck', self.run_dir, self.write('next.json', self.plan), self.out,
                            *opts, *(['--apply'] if apply else []), error=error)
        if error:
            return
        self.assertEqual(info['revision'], read(self.out / 'feedback.json')['revision'])
        report = (self.out / 'report.html').read_text(encoding='utf-8')
        return json.loads(re.search('<script type="application/json" id="data">(.*?)</script>',report,re.S)[1])

    def test_initial_pairs_distinguish_reference_from_recheck_conditions(self):
        Image.new('RGB', (100, 60), 'navy').save(self.base / 'old.png')
        Image.new('RGB', (100, 60), 'teal').save(self.base / 'new.png')
        old = dict(id='old', title='List', group='g', state='list', target='v1', source='old.png')
        after = dict(old, target='v2', source='new.png', parent='old')
        cases = [old, dict(after, id='same', target='v1'), dict(after, id='match'),
                 dict(after, id='changed', theme='dark', font='large', input='other')]
        plan = dict(title='Pairs', targets={'v1':target('v1'), 'v2':target('v2')}, cases=cases)
        self.command('collect', self.write('plan.json', plan), self.run_dir)
        before, same, match, changed = self.publish(reviewed=[])['frames']
        self.assertIn('构建未变化', same['comparisonGap'])
        self.assertEqual(match['comparisonGap'], '')
        self.assertEqual(changed['comparisonGap'], comparison(before, changed))
        for field in ('theme', 'font', 'input'):
            self.assertIn(field, changed['comparisonGap'])

    def test_same_issue_id_distinct_frames_and_immutable_rerun(self):
        self.prepare()
        before = {f:f.read_bytes() for f in self.run_dir.rglob('*') if f.is_file()}
        model = self.submit()
        self.assertEqual({n['frame']:n['stage'] for n in model['issues']}, {'list':'verified','second':'open'})
        self.assertEqual(model['checks'], [])
        self.assertEqual(model['recheck']['sourceRevision'], self.plan['revision'])
        self.assertEqual(model['frames'][-1]['parent'], 'list')
        result = read(self.out / 'feedback.json')
        history = next(x for x in result['issues'] if x['frame']=='old/list.html')['issue']['history']
        self.assertEqual([x['stage'] for x in history], ['open','accepted','ready','verified'])
        self.assertEqual(history[-1]['evidence'], 'new/fixed.html')
        self.assertNotIn(str(self.base), json.dumps(model))
        self.submit(error='全新目录')
        self.assertEqual(result, read(self.out / 'feedback.json'))
        self.assertEqual(before, {f:f.read_bytes() for f in self.run_dir.rglob('*') if f.is_file()})

    def test_no_scale_is_not_one(self):
        self.prepare(unknown=True)
        model = self.submit()
        row = model['recheck']['rows'][0]
        self.assertIn('scale', row['reason'])
        self.assertEqual(model['frames'][-1]['parent'], '')
        self.assertEqual(row['stage'], 'accepted')

    def test_stale_revision_stops_before_creating_new_report(self):
        self.prepare(stage=None)
        self.decide(self.board, 'deferred')
        self.submit(error='修订')
        self.assertFalse(self.out.exists())

    def test_conflict_preserves_both_decisions(self):
        self.prepare(stage=None)
        alternate = self.base / 'other' / 'board'
        shutil.copytree(self.board, alternate)
        self.decide(alternate, 'deferred')
        offline = self.base / 'returned.html'
        self.frame('export', alternate, '--out', offline)
        self.plan['offlineSha256'] = sha256(offline.read_bytes()).hexdigest()
        self.decide(self.board, 'accepted')
        self.plan['revision'] = self.live()['revision']
        model = self.submit('--offline', offline)
        row = model['recheck']['rows'][0]
        self.assertEqual((row['online'],row['offline'],row['stage']),('accepted','deferred','accepted'))
        self.assertIn('离线', row['reason'])
        self.assertNotEqual(read(self.out / 'online.json')['issues'],read(self.out / 'offline.json')['issues'])

    def test_explicitly_selected_offline_acceptance_on_unchanged_issue(self):
        self.prepare(stage=None)
        alternate = self.base / 'other' / 'board'
        shutil.copytree(self.board, alternate)
        self.decide(alternate, 'accepted')
        offline = self.base / 'return.html'
        self.frame('export', alternate, '--out', offline)
        self.plan['offlineSha256'] = sha256(offline.read_bytes()).hexdigest()
        self.plan['events'][0]['useOfflineDecision'] = True
        row = self.submit('--offline', offline)['recheck']['rows'][0]
        self.assertEqual((row['online'], row['offline'], row['stage']), ('open', 'accepted', 'verified'))

    def test_reused_image_does_not_close(self):
        self.prepare(same=True)
        model = self.submit()
        self.assertEqual(model['recheck']['rows'][0]['stage'], 'ready')
        self.assertIn('重复', model['recheck']['rows'][0]['reason'])

    def test_ready_failure_reopens_and_preview_leaves_decision_alone(self):
        self.prepare()
        self.decide(self.board, 'ready')
        self.plan['revision'] = self.live()['revision']
        self.plan['events'][0].update(result='fail', comment='text still disappears')
        self.assertEqual(self.submit(apply=False)['recheck']['rows'][0]['stage'], 'ready')
        self.out = self.base / 'failed'
        self.assertEqual(self.submit()['recheck']['rows'][0]['stage'], 'open')

    def test_missing_new_frame_does_not_close(self):
        self.prepare()
        self.plan.update(cases=[], reviewed=[])
        model = self.submit()
        self.assertEqual(model['recheck']['rows'][0]['stage'], 'accepted')
        self.assertIn('缺少', model['recheck']['rows'][0]['reason'])


if __name__ == '__main__':
    unittest.main()
