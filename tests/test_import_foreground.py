"""Contract tests with independent synthetic inputs. No capture runtime required."""
from hashlib import sha256
import json
import os

from review_support import LocalReview
from import_foreground import import_run


class ForegroundTests(LocalReview):
    def setUp(self):
        super().setUp()
        self.root = (self.base / 'fg-run').resolve()
        self.root.mkdir()
        self.header = dict(runId='fg-run', project='Notes', build='v1')
        self.start = dict(run='fg-run', registered=1, synthetic=False)
        self.end = dict(state=dict(self.start, state='stopped'), camera_closed=True)
        self.frame = dict(id='saved', version='v1', state='saved')
        self.binding = dict(caseId='SAVE', frameId='saved', state='saved')
        self.item = dict(id='SAVE', expect='stable text', actual='read back', status='pass',
                         source='ai', evidence='readback.txt')
        self.data = dict(self.header, checks=[self.item])
        self.raw = b'local only'
        (self.root / 'readback.txt').write_bytes(self.raw)
        self.entry = dict(id='SAVE', sha256=sha256(self.raw).hexdigest())
        self.index = dict(self.header, source='foreground-qa/review-v1', entries=[self.entry])
        self.request = dict(source=self.index['source'], runId='fg-run', bindings=[self.binding])

    def put(self, name, value):
        data = json.dumps(value).encode()
        (self.root / name).write_bytes(data)
        return sha256(data).hexdigest()

    def seal(self):
        self.index['files'] = {name: self.put(name, data) for name, data in (
            ('session.json', self.start), ('end.json', self.end), ('checks.json', self.data))}
        self.request['sha256'] = self.put('review-index.json', self.index)

    def read(self, **kw):
        return import_run(self.root, 'Notes', 'v1', self.request, [self.frame], **kw)

    def reject(self):
        result = self.read()
        self.assertEqual(result['checks'], [])
        self.assertTrue(result['gaps'])

    def test_identity_and_exact_bytes(self):
        self.seal()
        self.assertFalse(self.read()['gaps'])
        for name in ['review-index.json', 'session.json', 'checks.json', 'end.json']:
            with self.subTest(name=name):
                path = self.root / name
                contents = path.read_bytes()
                path.write_bytes(contents + b'\n')
                self.reject()
                path.write_bytes(contents)
        for field in ['project', 'build', 'runId']:
            for obj in (self.index, self.data):
                obj[field] = 'other'
                self.seal()
                self.reject()
                obj[field] = self.header[field]
        self.seal()
        for field in ['source', 'runId', 'sha256']:
            original = self.request.pop(field)
            self.reject()
            self.request[field] = original

    def test_incomplete_synthetic_or_ambiguous_package(self):
        for obj, key, value in [
            (self.start, 'synthetic', True), (self.start, 'synthetic', 0), (self.start, 'run', 'other'),
            (self.start, 'registered', True), (self.end, 'camera_closed', False),
            (self.end['state'], 'run', 'other'), (self.end['state'], 'state', 'paused'),
            (self.end['state'], 'synthetic', True), (self.end['state'], 'registered', 2),
            (self.index, 'entries', []), (self.index, 'entries', [self.entry, self.entry]),
            (self.data, 'checks', [self.item, self.item])]:
            with self.subTest(field=key, value=value):
                prior, obj[key] = obj[key], value
                self.seal()
                self.reject()
                obj[key] = prior

    def test_missing_or_changed_evidence_does_not_erase_other_results(self):
        self.data['checks'].append(dict(self.item, id='OPEN', evidence='second.txt'))
        self.index['entries'].append(dict(self.entry, id='OPEN'))
        (self.root / 'second.txt').write_bytes(self.raw)
        (self.root / 'readback.txt').write_bytes(b'different')
        for status in ('pass', 'fail', 'flaky', 'blocked', 'untested'):
            self.item['status'] = status
            self.seal()
            first, second = self.read()['checks']
            self.assertEqual(first['reportedStatus'], status)
            self.assertEqual(first['status'], 'pending' if status == 'pass' else status)
            self.assertIn('proofGap', first)
            self.assertNotIn('sha256', first)
            self.assertEqual(second['status'], 'pass')

    def test_invalid_attachments_do_not_support_pass(self):
        outside = self.base / 'outside.txt'
        outside.write_bytes(self.raw)
        os.link(outside, self.root / 'hard.txt')
        if os.name != 'nt':
            (self.root / 'redirect.txt').symlink_to(outside)
        for name in ('../outside.txt', '..\\outside.txt', 'hard.txt', 'redirect.txt', str(outside),
                     'missing.txt', 'readback.txt:stream', 'bad.png', 'fake.json', 'note.html', 'events.jsonl'):
            with self.subTest(name=name):
                if name in ('bad.png', 'fake.json', 'note.html', 'events.jsonl'):
                    (self.root / name).write_bytes(self.raw)
                self.item['evidence'] = name
                self.seal()
                self.assertEqual(self.read()['checks'][0]['status'], 'pending')
        self.item['evidence'] = 'readback.txt'
        self.entry['sha256'] = None
        self.seal()
        self.assertEqual(self.read()['checks'][0]['status'], 'pending')

    def test_explicit_text_only_and_no_promotion_from_notes(self):
        self.seal()
        row, = self.read()['checks']
        self.assertNotIn('expected', row)
        self.assertNotIn('actual', row)
        self.assertNotIn('local only', json.dumps(row))
        self.assertEqual(self.read(include_text=True)['checks'][0]['actual'], 'read back')
        self.item['actual'] = '/private/path'
        self.seal()
        self.assertNotIn('/private', json.dumps(self.read(include_text=True)))
        for source in ('user', 'confirmed', 'other'):
            self.item['source'] = source
            self.seal()
            self.assertEqual(self.read()['checks'][0]['status'], 'pending')
        self.item.pop('actual')
        self.item['source'] = 'retest'
        self.seal()
        self.assertEqual(self.read()['checks'][0]['status'], 'pending')

    def test_sensitive_ids_are_not_echoed_even_in_gap_messages(self):
        for bad in ['../sensitive', 'person@example.org', 'token=private', r'..\Users\name', 'A'*129]:
            self.item['id'] = self.entry['id'] = bad
            self.seal()
            self.reject()
            self.assertNotIn(bad, json.dumps(self.read(), ensure_ascii=False))
        self.item['id'] = self.entry['id'] = '保存-01'
        self.item['actual'] = 'invalid\ud800'
        self.request.pop('bindings')
        self.seal()
        self.assertNotIn('actual', self.read(include_text=True)['checks'][0])

    def test_invalid_binding_does_not_discard_observation(self):
        self.seal()
        for bindings in ([self.binding, self.binding], [dict(self.binding, state='other')],
                         [dict(self.binding, frameId='missing')], [dict(self.binding, caseId='not-registered')]):
            self.request['bindings'] = bindings
            result = self.read()
            self.assertTrue(result['gaps'])
            self.assertNotIn('frameId', result['checks'][0])
            self.assertEqual(result['checks'][0]['status'], 'pass')

    def test_note_tampering_isolated_from_direct_evidence(self):
        self.seal()
        self.index['files']['events.jsonl'] = self.put('events.jsonl', dict(type='note', detail=dict(
            source='retest', text='private content')))
        self.request['sha256'] = self.put('review-index.json', self.index)
        self.assertEqual(self.read()['notes']['retest'], 1)
        self.put('events.jsonl', dict(type='note', detail=dict(source='confirmed', text='private content')))
        result = self.read()
        self.assertNotIn('notes', result)
        self.assertTrue(result['gaps'])
        self.assertEqual(result['checks'][0]['status'], 'pass')
        self.assertNotIn('private content', json.dumps(result))
