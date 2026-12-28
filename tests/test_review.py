from pathlib import Path
import hashlib
import json
import unittest
import subprocess
import sys

from review_support import LocalReview, ReportCLI
import review


def check(**opts):
    record = dict(caseId='SAVE', title='Reopen', status='pass', expected='saved',
                  actual='saved', detail='Reopened', evidenceId='LOG1', evidence='proof.log')
    record.update(opts)
    return record


def finding(**opts):
    row = dict(frame='s0', id='ISSUE1', severity='major', x=0.5, y=0.5, text='Empty')
    row.update(opts)
    return row


class CheckTests(LocalReview):
    def test_ui_qa_needs_evidence_and_a_reviewed_verdict(self):
        self.assertEqual(review.check_record(self.base, check(source='ui-qa'))['status'], 'pending')
        for status in ['observed', 'mismatch']:
            with self.assertRaises(ValueError):
                review.check_record(self.base, check(source='ui-qa', status=status))
        with self.assertRaises(ValueError):
            review.check_record(self.base, check(source='background-qa/regression-v1'))

    def test_guest_mode_accepts_web_images_but_never_midscene_html_or_mobile(self):
        from PIL import Image
        Image.new('RGB', (10, 10)).save(self.base / 'shot.png')
        (self.base / 'report.html').write_text('<html></html>', encoding='utf-8')
        target = dict(platform='Web', mode='guest', device='Test', version='v1')
        case = dict(id='s0', group='demo', title='Save', state='saved', source='shot.png', target='vm')
        plan = dict(title='Test', cases=[case], targets=dict(vm=target))
        frames = review.plan_inputs(self.write('plan.json', plan))[2]
        self.assertEqual(frames[0]['mode'], '专属来宾桌面')
        for platform, source in [('Android', 'shot.png'), ('Web', 'report.html')]:
            target['platform'], case['source'] = platform, source
            case['offline'] = True
            with self.assertRaises(ValueError):
                review.plan_inputs(self.write('plan.json', plan))

    def test_missing_unreadable_or_invalid_files_do_not_hide_failures(self):
        (self.base / 'proof.log').write_text(' \n\t', encoding='utf-8')
        (self.base / 'bad.png').write_bytes(b'bad')
        (self.base / 'bad.json').write_text('{', encoding='utf-8')
        for path in ['proof.log', 'bad.png', 'bad.json', 'absent.txt', None, '.']:
            with self.subTest(path=path):
                for reported, status in [('pass', 'pending'), ('fail', 'fail')]:
                    row = review.check_record(self.base, check(status=reported, evidence=path))
                    self.assertEqual((row['reportedStatus'], row['status']), (reported, status))
                    self.assertTrue(row['proofGap'])

    def test_reject_escaping_paths_and_links(self):
        target = self.base / 'proof.log'
        target.write_text('private', encoding='utf-8')
        sub = self.base / 'in'
        sub.mkdir()
        for name in ['../proof.log', str(target), r'..\proof.log', r'C:\outside\proof.log']:
            self.assertEqual(review.check_record(sub, check(evidence=name))['status'], 'pending')
        try:
            (sub / 'proof.log').symlink_to(target)
        except OSError:
            self.skipTest('Symlink creation not supported')
        self.assertEqual(review.check_record(sub, check())['status'], 'pending')

    def test_old_check_without_an_assertion_has_to_be_verified(self):
        (self.base / 'proof.log').write_text('Saved', encoding='utf-8')
        old = dict(title='Save', status='pass', detail='Saved', evidence='proof.log')
        self.assertEqual(review.check_record(self.base, old)['status'], 'pending')

    def test_changed_attachment(self):
        data = b'reopened=1'
        proof = self.base / 'proof.log'
        proof.write_bytes(data)
        expected = hashlib.sha256(data).hexdigest()
        row = review.check_record(self.base, check(sha256=expected))
        self.assertEqual((row['status'], row['sha256']), ('pass', expected))
        proof.write_bytes(b'reopened=0')
        self.assertEqual(review.check_record(self.base, check(sha256=expected))['status'], 'pending')


class ReviewTests(ReportCLI):
    def test_existing_feedback_stops_before_annotations_or_html(self):
        evidence = self.collect()
        target = self.run_dir / 'feedback.json'
        target.write_bytes(b'previous')
        self.publish(issues=[finding()], error='保留旧评审')
        self.assertEqual(target.read_bytes(), b'previous')
        self.assertFalse(list(self.run_dir.glob('*.html')))
        live = json.loads(self.frame('feedback', self.run_dir / 'board', '--json'))
        self.assertEqual(live['revision'], evidence['revision'])

    def interrupt_publish(self, issues, when='before'):
        self.collect()
        args = ['publish', self.run_dir, self.write('review.json', dict(
            summary='Synthetic', reviewed=['s0'], issues=issues))]
        # Kill a separate CLI process around the last publish. No finally block runs.
        script = """
import os, sys
from pathlib import Path
sys.path.insert(0, sys.argv.pop(1))
when = sys.argv.pop(1)
import review
move = review.move_exclusive
def interrupt(src, dst):
    last = Path(dst).name == 'feedback.json'
    if last and when == 'before':
        os._exit(71)
    move(src, dst)
    if last and when == 'after':
        os._exit(71)
review.move_exclusive = interrupt
review.main()
"""
        result = subprocess.run([sys.executable, '-I', '-B', '-c', script,
                                 Path(review.__file__).parent, when, *args], cwd=self.base, timeout=60)
        self.assertEqual(result.returncode, 71)
        return args

    def test_resume_only_an_identical_interrupted_export(self):
        args = self.interrupt_publish([finding()])
        page = self.run_dir / 'report.html'
        original = page.read_bytes()
        self.assertFalse((self.run_dir / 'feedback.json').exists())
        page.write_bytes(b'changed')
        self.command(*args, error='已变化')
        self.assertEqual(page.read_bytes(), b'changed')
        page.write_bytes(original)
        self.publish(summary='different', issues=[finding()], error='已变化')
        model = self.publish(issues=[finding()])
        self.assertEqual(page.read_bytes(), original)
        self.assertEqual(len(model['issues']), 1)
        self.assertEqual(json.loads((self.run_dir / 'feedback.json').read_text(encoding='utf-8'))['revision'],
                         model['revision'])
        self.publish(issues=[finding()], error='保留旧评审')

    def test_resume_after_last_write_only_clears_the_receipt(self):
        args = self.interrupt_publish([finding()], when='after')
        paths = [self.run_dir / name for name in ('canvas.html', 'report.html', 'feedback.json')]
        before = [(p.stat().st_mtime_ns, p.read_bytes()) for p in paths]
        self.command(*args)
        self.assertEqual(before, [(p.stat().st_mtime_ns, p.read_bytes()) for p in paths])
        self.assertFalse((self.run_dir / '.publish-pending.json').exists())
        self.command(*args, error='保留旧评审')

    def test_pending_export_without_annotations_rejects_new_pins_before_mutation(self):
        self.interrupt_publish([])
        self.publish(issues=[finding()], error='已变化')
        model = self.publish()
        self.assertEqual(model['issues'], [])

    def test_manual_conflicts_require_matching_conditions_and_valid_evidence(self):
        self.collect(count=2)
        (self.base / 'proof.log').write_text('saved', encoding='utf-8')
        (self.base / 'lost.log').write_text('lost', encoding='utf-8')
        passed = check(project='Notes', build='v1', frameId='s0')
        failed = dict(passed, status='fail', actual='lost', evidence='lost.log', evidenceId='LOG2')
        checks = []
        for cid, second in [
                ('conflict', failed), ('other-project', dict(failed, project='Other')),
                ('other-build', dict(failed, build='v2')), ('other-state', dict(failed, frameId='s1')),
                ('legacy', check(status='fail', actual='lost', evidence='lost.log')),
                ('missing', dict(failed, evidence='absent.txt')), ('pending', dict(failed, status='pending')),
                ('untested', dict(failed, status='untested')), ('blocked', dict(failed, status='blocked')),
                ('consistent', passed)]:
            checks.extend([dict(passed, caseId=cid), dict(second, caseId=cid)])
        model = self.publish(checks=checks)
        self.assertEqual(len(model['checks']), len(checks))
        self.assertCountEqual([(g['id'], g['title']) for g in model['gaps']], [
            ('conflict', '行为结果不一致'),
            *((cid, '行为条件待核') for cid in ['other-project', 'other-build', 'other-state', 'legacy']),
            *((cid, '行为证据不足') for cid in ['missing', 'pending', 'untested', 'blocked'])])

    def test_guest_ui_qa_and_manual_checks_keep_distinct_sources_and_flag_conflict(self):
        self.collect(platform='Windows', mode='guest', project='Notes')
        (self.base / 'proof.log').write_text('saved', encoding='utf-8')
        (self.base / 'manual.txt').write_text('lost', encoding='utf-8')
        context = dict(project='Notes', build='v1', frameId='s0')
        model = self.publish(checks=[
            check(**context, source='ui-qa', runId='r1', sha256=hashlib.sha256(b'saved').hexdigest()),
            check(**context, status='fail', actual='lost', evidence='manual.txt', evidenceId='LOG2')])
        self.assertEqual(model['frames'][0]['mode'], '专属来宾桌面')
        self.assertEqual([(c['source'], c['status']) for c in model['checks']],
                         [('ui-qa', 'pass'), ('manual', 'fail')])
        self.assertEqual([g['id'] for g in model['gaps']], ['SAVE'])

    def test_handoff_rejects_untagged_manual_records(self):
        self.collect()
        self.command('publish', self.run_dir, self.write('review.json', dict(summary='demo',
                     reviewed=['s0'], issues=[])), '--ui-qa', self.write('qa.json', dict(checks=[check()])),
                     error='UI QA')
        self.assertFalse((self.run_dir / 'report.html').exists())

    def test_guest_proof_is_bound_before_comparing_runs(self):
        self.collect(platform='Web', mode='guest', project='Notes')
        (self.base / 'proof.log').write_bytes(b'saved')
        good = check(source='ui-qa', project='Notes', build='v1', runId='first', frameId='s0',
                     sha256=hashlib.sha256(b'saved').hexdigest())
        rows = [dict(good, caseId=cid, **change) for cid, change in [
            ('ok', {}), ('stale', dict(build='v0')), ('other', dict(project='other')),
            ('changed', dict(sha256='f' * 64)), ('frame', dict(frameId='unknown')),
            ('old-failure', dict(build='v0', status='fail'))]]
        for key in ('sha256', 'project', 'build', 'runId', 'frameId'):
            item = dict(good, caseId='without-' + key)
            del item[key]
            rows.append(item)
        rows.extend([good, dict(good, status='pending', runId='next')])
        model = self.publish(checks=rows)
        actual = model['checks']
        self.assertEqual([r['status'] for r in actual], ['pass'] + ['pending'] * 4 + ['fail'] +
                         ['pending'] * 4 + ['pass', 'pass', 'pending'])
        self.assertEqual(actual[0]['runId'], 'first')
        self.assertEqual(actual[1]['reportedStatus'], 'pass')
        self.assertTrue(actual[5]['proofGap'])
        self.assertNotIn('行为结果不一致', [g['title'] for g in model['gaps']])

    def test_empty_log_and_valid_failure_are_both_visible(self):
        self.collect()
        (self.base / 'proof.log').write_bytes(b' ')
        data = b'private full log'
        (self.base / 'failure.txt').write_bytes(data)
        fail = check(status='fail', actual='lost', evidence='failure.txt', evidenceId='LOG2')
        model = self.publish(checks=[check(), fail])
        a, b = model['checks']
        self.assertEqual((a['status'], a['reportedStatus']), ('pending', 'pass'))
        self.assertTrue(a['proofGap'])
        self.assertEqual((b['status'], b['expected'], b['actual']), ('fail', 'saved', 'lost'))
        self.assertEqual((b['evidenceId'], b['sha256']), ('LOG2', hashlib.sha256(data).hexdigest()))
        for value in [str(self.base), 'failure.txt', 'private full log']:
            self.assertNotIn(value, json.dumps(model))

    def test_blank_duplicate_scans_are_not_product_findings(self):
        self.collect(count=2, blank=True)
        model = self.publish(reviewed=['s0', 's1'])
        self.assertEqual(model['issues'], [])
        self.assertEqual([(n['frame'], n['id'], n['source']) for n in model['alerts']],
                         [('s0', 'auto-blank', 'scan'), ('s1', 'auto-blank', 'scan')])
        self.assertEqual(model['duplicates'], [dict(pair=['s0', 's1'], status='pending')])

    def test_confirmed_problem_links_to_its_scan(self):
        self.collect(blank=True)
        model = self.publish(issues=[finding(alertId='auto-blank')])
        self.assertEqual(len(model['alerts']), 1)
        self.assertEqual(len(model['issues']), 1)
        self.assertEqual(model['issues'][0]['source'], 'ai')
        self.assertEqual(model['issues'][0]['alertId'], 'auto-blank')

    def test_valid_return_state_and_empty_review(self):
        evidence = self.collect(count=2)
        self.assertEqual(review.check_record(self.base, check(evidence='shot.png'))['status'], 'pass')
        self.assertEqual([row['caseId'] for row in evidence['frames']], ['s0', 's1'])
        duplicate = dict(pair=['s0', 's1'], status='expected', reason='Returned to list')
        model = self.publish(duplicates=[duplicate])
        self.assertEqual((model['duplicates'], model['issues'], model['alerts']), ([duplicate], [], []))
        self.assertFalse(model['frames'][1]['reviewed'])

    def test_wrong_target_is_reported_not_verified(self):
        self.collect(count=2)
        duplicate = dict(pair=['s0', 's1'], status='wrong', reason='Wrong window')
        self.publish(duplicates=[dict(duplicate, pair=['s0', 's2'])], error='重复对')
        self.publish(issues=[finding(frame='s1')], error='批注未审')
        model = self.publish(duplicates=[duplicate])
        self.assertEqual(model['duplicates'], [duplicate])
        self.assertTrue(any(g['id'] == 's1' for g in model['gaps']))

    def test_reject_frame_drift(self):
        evidence = self.collect()
        (self.run_dir / 'board' / evidence['frames'][0]['frame']).write_bytes(b'changed')
        self.publish(error='审图后画面已改变')

    def test_preserve_concurrent_feedback(self):
        evidence = self.collect()
        board = self.run_dir / 'board'
        updates = self.write('updates.json', [finding(frame='demo/s0.html')])
        self.frame('audit', board, '--revision', evidence['revision'], '--findings', updates)
        self.publish(error='画布已有外部更改')
        self.assertFalse((self.run_dir / 'report.html').exists())


if __name__ == '__main__':
    unittest.main()
