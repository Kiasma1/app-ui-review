"""Local-only fixtures shared by the report CLI tests."""
import json
import os
from pathlib import Path
import re
import subprocess
import sys
import tempfile
import unittest

from PIL import Image

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / 'scripts'))


class LocalReview(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.addCleanup(self.tmp.cleanup)
        self.base = Path(self.tmp.name)
        self.run_dir = self.base / 'run'
        self.review_file = self.base / 'review.json'

    def write(self, name, payload):
        path = self.base / name
        path.write_text(json.dumps(payload, ensure_ascii=False), encoding='utf-8')
        return path


@unittest.skipUnless(os.environ.get('FRAMETACK_CLI'), 'Set FRAMETACK_CLI to a trusted FrameTack checkout')
class ReportCLI(LocalReview):
    def setUp(self):
        super().setUp()
        self.cli = Path(os.environ['FRAMETACK_CLI'])
        self.assertTrue(self.cli.is_absolute() and self.cli.is_file())

    def command(self, *args, error=None):
        result = subprocess.run([sys.executable, '-I', '-B', '-X', 'utf8', ROOT / 'scripts/review.py', *args],
                                cwd=self.base, capture_output=True, encoding='utf-8', timeout=60)
        if error:
            self.assertNotEqual(result.returncode, 0)
            self.assertIn(error, result.stderr)
            return
        self.assertEqual(result.returncode, 0, result.stderr)
        return json.loads(result.stdout)

    def frame(self, *args):
        result = subprocess.run(['node', self.cli, *args], cwd=self.base, capture_output=True,
                                encoding='utf-8', timeout=60)
        self.assertEqual(result.returncode, 0, result.stderr)
        return result.stdout

    def collect(self, count=1, blank=False, platform='Web', mode='screenshot', project=None):
        im = Image.new('RGB', (100, 60), 'white')
        if not blank:
            im.paste('navy', (0, 0, 50, 30))
        im.save(self.base / 'shot.png')
        cases = [dict(id=f's{i}', group='demo', title='Search', state=f'page{i}',
                      source='shot.png', target='web') for i in range(count)]
        plan = dict(title='Test', cases=cases,
                    targets=dict(web=dict(platform=platform, mode=mode, device='Test', version='v1', scale=1)))
        if project is not None:
            plan['project'] = project
        self.command('collect', self.write('plan.json', plan), self.run_dir)
        return json.loads((self.run_dir / 'evidence.json').read_text(encoding='utf-8'))

    def publish(self, error=None, **opts):
        data = dict(summary='Synthetic', reviewed=['s0'], issues=[])
        data.update(opts)
        result = self.command('publish', self.run_dir, self.write('review.json', data), error=error)
        if error:
            return
        html = Path(result['report']).read_text(encoding='utf-8')
        model = re.search('<script type="application/json" id="data">(.*?)</script>', html, flags=re.S)
        return json.loads(model[1])
