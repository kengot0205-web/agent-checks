"""Run each script as a user would, on macOS, Linux and Windows (see .github/workflows/test.yml)."""
import json, os, re, subprocess, sys, tempfile, time, unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
PY = sys.executable


def run(*args, cwd=None, env=None, timeout=60):
    return subprocess.run([PY, *map(str, args)], cwd=cwd, env=env, capture_output=True,
                          text=True, encoding='utf-8', errors='replace', timeout=timeout)


def git(cwd, *args):
    subprocess.run(['git', *args], cwd=cwd, check=True, capture_output=True)


def make_repo(d):
    git(d, 'init', '-q')
    git(d, 'config', 'user.email', 't@example.com')
    git(d, 'config', 'user.name', 't')
    (Path(d) / 'a.txt').write_text('a\n', encoding='utf-8')
    git(d, 'add', '.')
    git(d, 'commit', '-qm', 'init')


class ClaimVsLog(unittest.TestCase):
    def case(self, report, log):
        with tempfile.TemporaryDirectory() as d:
            r, l = Path(d, 'r.txt'), Path(d, 'l.txt')
            r.write_text(report, encoding='utf-8'); l.write_text(log, encoding='utf-8')
            return run(ROOT / 'claim_vs_log.py', r, l)

    def test_ok_mismatch_unverified(self):
        self.assertEqual(self.case('テストは全件合格です', 'Ran 42 tests in 1.0s\n\nOK\n').returncode, 0)
        self.assertEqual(self.case('All tests passed', 'Ran 42 tests in 1.0s\n\nFAILED (failures=2)\n').returncode, 1)
        self.assertEqual(self.case('42 件合格', 'Ran 45 tests in 1s\n\nOK (skipped=5)\n').returncode, 1)
        self.assertEqual(self.case('All tests passed', 'Ran 42 tests\n...').returncode, 2)


class Language(unittest.TestCase):
    def claim(self, lang):
        with tempfile.TemporaryDirectory() as d:
            r, l = Path(d, 'r.txt'), Path(d, 'l.txt')
            r.write_text('All tests passed', encoding='utf-8')
            l.write_text('Ran 42 tests in 1.0s\n\nFAILED (failures=2)\n', encoding='utf-8')
            return run(ROOT / 'claim_vs_log.py', r, l,
                       env={**os.environ, 'AGENT_CHECKS_LANG': lang, 'PYTHONIOENCODING': 'utf-8'})

    def test_english_and_japanese(self):
        en, ja = self.claim('en'), self.claim('ja')
        self.assertIn('MISMATCH', en.stdout)
        self.assertIsNone(re.search('[ぁ-んァ-ン一-龥]', en.stdout))
        self.assertIn('ずれあり', ja.stdout)
        self.assertEqual((en.returncode, ja.returncode), (1, 1))

    def test_falls_back_to_english_when_output_cannot_show_japanese(self):
        with tempfile.TemporaryDirectory() as d:
            r, l = Path(d, 'r.txt'), Path(d, 'l.txt')
            r.write_text('All tests passed', encoding='utf-8')
            l.write_text('Ran 42 tests in 1.0s\n\nOK\n', encoding='utf-8')
            p = run(ROOT / 'claim_vs_log.py', r, l,
                    env={**os.environ, 'AGENT_CHECKS_LANG': 'ja', 'PYTHONIOENCODING': 'cp1252'})
            self.assertIn('OK: 42 ran', p.stdout)

    def test_scope_check_english(self):
        with tempfile.TemporaryDirectory() as d:
            make_repo(d)
            Path(d, 'allowed.txt').write_text('a.txt\n', encoding='utf-8')
            Path(d, 'required.txt').write_text('a.txt\n', encoding='utf-8')
            p = run(ROOT / 'scope_check.py', 'HEAD', 'allowed.txt', 'required.txt', cwd=d,
                    env={**os.environ, 'AGENT_CHECKS_LANG': 'en'})
            self.assertIn('Expected but untouched: a.txt', p.stdout)
            self.assertIsNone(re.search('[ぁ-んァ-ン一-龥]', p.stdout))


class ScopeCheck(unittest.TestCase):
    def test_outside_and_untouched(self):
        with tempfile.TemporaryDirectory() as d:
            make_repo(d)
            Path(d, 'allowed.txt').write_text('a.txt\nallowed.txt\nrequired.txt\n', encoding='utf-8')
            Path(d, 'required.txt').write_text('a.txt\n', encoding='utf-8')
            Path(d, 'b.txt').write_text('b\n', encoding='utf-8')
            p = run(ROOT / 'scope_check.py', 'HEAD', 'allowed.txt', 'required.txt', cwd=d)
            self.assertEqual(p.returncode, 1, p.stdout + p.stderr)
            self.assertIn('b.txt', p.stdout)


class OneAtATime(unittest.TestCase):
    def test_runs_and_releases(self):
        with tempfile.TemporaryDirectory() as d:
            lock = Path(d, 'lock')
            p = run(ROOT / 'one_at_a_time.py', lock, '--', PY, '-c', 'print(7)')
            self.assertEqual(p.returncode, 0, p.stderr)
            self.assertIn('7', p.stdout)
            self.assertFalse(lock.exists())

    def test_stale_lock_is_removed(self):
        with tempfile.TemporaryDirectory() as d:
            lock = Path(d, 'lock'); lock.mkdir()
            dead = subprocess.Popen([PY, '-c', 'pass']); dead.wait()
            (lock / 'pid').write_text(str(dead.pid))
            p = run(ROOT / 'one_at_a_time.py', lock, '--', PY, '-c', 'print(1)', timeout=30)
            self.assertEqual(p.returncode, 0, p.stderr)

    def test_alive(self):
        sys.path.insert(0, str(ROOT))
        import one_at_a_time
        self.assertTrue(one_at_a_time.alive(os.getpid()))
        dead = subprocess.Popen([PY, '-c', 'pass']); dead.wait()
        self.assertFalse(one_at_a_time.alive(dead.pid))


class WatchRun(unittest.TestCase):
    def test_ok(self):
        with tempfile.TemporaryDirectory() as d:
            make_repo(d)
            p = run(ROOT / 'watch_run.py', Path(d, 'log.txt'), 1, 'out.txt', '--',
                    PY, '-c', "open('out.txt','w').write('x')", cwd=d)
            self.assertEqual(p.returncode, 0, p.stdout + p.stderr)
            self.assertEqual(json.loads(p.stdout)['result'], 'ok')

    def test_stalled_child_is_stopped(self):
        with tempfile.TemporaryDirectory() as d:
            make_repo(d)
            started = time.monotonic()
            p = run(ROOT / 'watch_run.py', Path(d, 'log.txt'), 0.05, '', '--',
                    PY, '-c', 'import time; time.sleep(120)', cwd=d, timeout=60)
            self.assertEqual(p.returncode, 2, p.stdout + p.stderr)
            self.assertEqual(json.loads(p.stdout)['result'], 'stalled')
            self.assertLess(time.monotonic() - started, 45)


class LastSession(unittest.TestCase):
    def write_session(self, folder, cwd, report, output):
        folder.mkdir(parents=True, exist_ok=True)
        lines = [
            {'type': 'user', 'cwd': cwd, 'message': {'content': 'run the tests'}},
            {'type': 'assistant', 'cwd': cwd, 'message': {'content': [
                {'type': 'tool_use', 'id': 't1', 'input': {'command': 'python -m unittest'}}]}},
            {'type': 'user', 'cwd': cwd, 'message': {'content': [
                {'type': 'tool_result', 'tool_use_id': 't1', 'content': output}]}},
            {'type': 'assistant', 'cwd': cwd, 'message': {'content': [{'type': 'text', 'text': report}]}},
        ]
        (folder / 's.jsonl').write_text('\n'.join(json.dumps(x) for x in lines), encoding='utf-8')

    def env(self, config):
        return {**os.environ, 'CLAUDE_CONFIG_DIR': str(config)}

    def test_finds_session_by_folder_name(self):
        with tempfile.TemporaryDirectory() as d, tempfile.TemporaryDirectory() as config:
            make_repo(d)
            cwd = os.path.realpath(d)
            name = re.sub(r'[^A-Za-z0-9]', '-', cwd)
            self.write_session(Path(config, 'projects', name), cwd, 'All tests passed.',
                               'Ran 3 tests in 0.1s\n\nFAILED (failures=1)\n')
            p = run(ROOT / 'last_session.py', cwd=cwd, env=self.env(config))
            self.assertEqual(p.returncode, 1, p.stdout + p.stderr)
            self.assertIn('MISMATCH', p.stdout)

    def test_finds_session_by_recorded_cwd(self):
        with tempfile.TemporaryDirectory() as d, tempfile.TemporaryDirectory() as config:
            make_repo(d)
            cwd = os.path.realpath(d)
            self.write_session(Path(config, 'projects', 'some-other-name'), cwd, 'All tests passed.',
                               'Ran 3 tests in 0.1s\n\nOK\n')
            p = run(ROOT / 'last_session.py', cwd=cwd, env=self.env(config))
            self.assertEqual(p.returncode, 0, p.stdout + p.stderr)
            self.assertIn('OK: 3 ran', p.stdout)

    def test_no_session(self):
        with tempfile.TemporaryDirectory() as d, tempfile.TemporaryDirectory() as config:
            p = run(ROOT / 'last_session.py', cwd=d, env=self.env(config))
            self.assertEqual(p.returncode, 2)


if __name__ == '__main__':
    unittest.main()
