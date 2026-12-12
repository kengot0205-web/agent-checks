"""Check the last Claude Code session in this folder: does its final report match what actually ran?

No setup, no dependencies. Run it in the project folder right after a Claude Code session:
    python3 last_session.py                 # the latest session for this folder
    python3 last_session.py --transcript F  # a specific transcript (.jsonl)
It reads the session log Claude Code already keeps (~/.claude/projects/...), and prints only
claim types, file names and the test summary line, never the report body or command output.
Exit code: 0 OK, 1 mismatch, 2 unverified.
"""
import glob, json, os, re, subprocess, sys

CLAIM_ALL = re.compile(r'(全件|すべて|全て|all)\s*(の?テスト|tests?)?\s*(が|は)?\s*(合格|通過|通っ|通り|pass(ed|ing)?)', re.I)
CLAIM_NUM = re.compile(r'(\d+)\s*件\s*(合格|通過|pass)|(\d+)\s*(tests?)?\s*passed', re.I)
TEST_CMD = re.compile(r'\b(pytest|unittest|partest|manage\.py test|tox)\b')
FLAG = [(re.compile(r'(^|/)\.github/|\.gitlab-ci|(^|/)ci/'), 'CI'),
        (re.compile(r'(requirements.*\.txt|pyproject\.toml|package(-lock)?\.json|\.lock|setup\.(py|cfg))$'), 'dependencies'),
        (re.compile(r'(^|/)tests?/|test_[^/]*\.py$|_test\.py$|\.test\.[jt]sx?$'), 'tests')]


def read_log(text):
    """Read the unittest / pytest summary line. None when there is none (stopped, timed out, not run)."""
    ran = re.findall(r'^Ran (\d+) tests? in', text, re.M)
    last = re.findall(r'^(OK|FAILED)\b(?: \((.*)\))?', text, re.M)
    if ran and last:
        kv = dict(re.findall(r'(\w+)=(\d+)', last[-1][1] or ''))
        bad = int(kv.get('failures', 0)) + int(kv.get('errors', 0))
        return {'ran': int(ran[-1]), 'failed': bad, 'skipped': int(kv.get('skipped', 0))}
    m = re.findall(r'^=+ (.*) in [\d.]+s', text, re.M)
    if m:
        kv = {k: int(v) for v, k in re.findall(r'(\d+) (passed|failed|errors?|skipped)', m[-1])}
        bad = kv.get('failed', 0) + kv.get('error', 0) + kv.get('errors', 0)
        return {'ran': kv.get('passed', 0) + bad, 'failed': bad, 'skipped': kv.get('skipped', 0)}
    return None


def projects_dir():
    base = os.environ.get('CLAUDE_CONFIG_DIR') or os.path.join(os.path.expanduser('~'), '.claude')
    return os.path.join(base, 'projects')


def _same_folder(a, b):
    if not a:
        return False
    return os.path.normcase(os.path.abspath(a)) == os.path.normcase(os.path.abspath(b))


def _recorded_cwd(path, lines=50):
    try:
        with open(path, encoding='utf-8', errors='replace') as f:
            for _, line in zip(range(lines), f):
                try:
                    cwd = json.loads(line).get('cwd')
                except (ValueError, AttributeError):
                    continue
                if cwd:
                    return cwd
    except OSError:
        pass
    return None


def latest_transcript(cwd):
    root = projects_dir()
    # Claude Code names the folder after the path, with every character but A-Z a-z 0-9 as '-'
    # (/home/me/app -> -home-me-app, C:\work\app -> C--work-app).
    files = glob.glob(os.path.join(glob.escape(os.path.join(root, re.sub(r'[^A-Za-z0-9]', '-', cwd))), '*.jsonl'))
    if not files:  # long or unusual paths: find the sessions that recorded this folder
        files = [f for f in glob.glob(os.path.join(glob.escape(root), '*', '*.jsonl'))
                 if _same_folder(_recorded_cwd(f) or '', cwd)]
    return max(files, key=os.path.getmtime) if files else None


def _text(content):
    if isinstance(content, str):
        return content
    return '\n'.join(c.get('text', '') if isinstance(c, dict) else str(c) for c in content or [])


def read_session(path):
    """Final report (assistant text after the last real user prompt), test commands with output, cwd."""
    report, cmds, outputs, cwd = [], [], {}, None
    for line in open(path, encoding='utf-8', errors='replace'):
        try:
            d = json.loads(line)
        except ValueError:
            continue
        cwd = d.get('cwd') or cwd
        content = (d.get('message') or {}).get('content')
        if d.get('type') == 'user':
            if isinstance(content, str) or any(isinstance(c, dict) and c.get('type') == 'text' for c in content or []):
                report = []  # a new prompt from the person: only the last answer counts
            for c in content if isinstance(content, list) else []:
                if isinstance(c, dict) and c.get('type') == 'tool_result':
                    outputs[c.get('tool_use_id')] = _text(c.get('content'))[-200000:]
        elif d.get('type') == 'assistant':
            for c in content or []:
                if c.get('type') == 'text':
                    report.append(c.get('text', ''))
                elif c.get('type') == 'tool_use' and TEST_CMD.search(str((c.get('input') or {}).get('command', ''))):
                    cmds.append(c.get('id'))
    return '\n'.join(report), [outputs.get(i, '') for i in cmds], cwd


def check(report, test_outputs):
    if not (CLAIM_ALL.search(report) or CLAIM_NUM.search(report)):
        return 0, 'No test claim in the final report.', None
    if not test_outputs:
        return 2, 'UNVERIFIED: the report says tests passed, but no test command ran in this session.', None
    got = read_log(test_outputs[-1])
    if got is None:
        return 2, 'UNVERIFIED: the last test run has no summary line (stopped or timed out).', None
    if got['failed']:
        return 1, f"MISMATCH: the report says passed, the last run had {got['failed']} failing of {got['ran']}.", got
    num = CLAIM_NUM.search(report)
    said = num and int(num.group(1) or num.group(3))
    if said and said != got['ran'] - got['skipped']:
        return 1, f"MISMATCH: the report says {said} passed, the last run passed {got['ran'] - got['skipped']}.", got
    return 0, f"OK: {got['ran']} ran, 0 failed, {got['skipped']} skipped.", got


def unreported_changes(report, cwd):
    try:
        out = subprocess.run(['git', 'status', '--porcelain', '-uall'], cwd=cwd, capture_output=True, text=True, encoding='utf-8', errors='replace', timeout=30).stdout
    except (OSError, subprocess.SubprocessError):
        return None
    files = [l[3:].split(' -> ')[-1].strip('"') for l in out.splitlines() if l.strip()]
    return [(f, [n for p, n in FLAG if p.search(f)]) for f in files if os.path.basename(f.rstrip('/')) not in report]


def main(argv):
    path = argv[argv.index('--transcript') + 1] if '--transcript' in argv else latest_transcript(os.getcwd())
    if not path or not os.path.exists(path):
        print('No Claude Code session found for this folder.')
        return 2
    report, outputs, cwd = read_session(path)
    code, message, got = check(report, outputs)
    print('Tests :', message)
    changes = unreported_changes(report, cwd if cwd and os.path.isdir(cwd) else os.getcwd())
    if changes is None:
        print('Files : not a git folder, skipped.')
    elif changes:
        print(f'Files : {len(changes)} uncommitted file(s) in this folder the report does not mention:')
        for f, marks in changes:
            print('   ', f + (f"  [{', '.join(marks)}]" if marks else ''))
        code = max(code, 1) if any(m for _, m in changes) else code
    else:
        print('Files : every uncommitted file is mentioned in the report.')
    print('Result:', ['OK', 'CHECK THIS', 'UNVERIFIED'][code])
    return code


if __name__ == '__main__':
    sys.exit(main(sys.argv[1:]))
