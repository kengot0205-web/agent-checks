"""AI に頼んだ作業の差分を「触ってよい範囲」「変わるはずの範囲」に照らす。"""
import fnmatch, os, subprocess, sys

def japanese():
    """Japanese when AGENT_CHECKS_LANG=ja or the system language is Japanese, and the output can show it."""
    try:
        'ずれ'.encode(sys.stdout.encoding or 'ascii')
    except (LookupError, UnicodeEncodeError):
        return False  # a console that cannot show Japanese would print '????'
    forced = os.environ.get('AGENT_CHECKS_LANG', '').lower()
    if forced in ('ja', 'en'):
        return forced == 'ja'
    names = [os.environ.get(k, '') for k in ('LC_ALL', 'LC_MESSAGES', 'LANG')]
    try:
        import locale
        names.append(locale.getlocale()[0] or '')
    except ValueError:
        pass
    return any(n.lower().startswith(('ja', 'japanese')) for n in names if n)

def read_patterns(path):
    with open(path, encoding='utf-8') as f:
        return [line.strip() for line in f if line.strip() and not line.startswith('#')]

def git_lines(*args):
    return subprocess.run(['git', *args], capture_output=True, text=True, encoding='utf-8', errors='replace', check=True).stdout.splitlines()

def hits(pattern, files):
    if pattern.endswith('/'):  # フォルダはその下すべて
        return [f for f in files if f.startswith(pattern)]
    return [f for f in files if fnmatch.fnmatchcase(f, pattern)]

def main():
    sys.stdout.reconfigure(errors='replace')
    base, allowed_file, required_file = sys.argv[1:4]
    allowed, required = read_patterns(allowed_file), read_patterns(required_file)
    tracked = git_lines('ls-files')
    typos = [p for p in allowed + required if not hits(p, tracked)]
    changed = git_lines('diff', '--name-only', base) + git_lines('ls-files', '--others', '--exclude-standard')
    outside = [f for f in changed if not any(hits(p, [f]) for p in allowed)]
    untouched = [p for p in required if not hits(p, changed)]
    ja = japanese()
    labels = (('何にも当たらない行（書き損じ？）', '範囲外の変更', '手つかず') if ja
              else ('Patterns that match nothing (typo?)', 'Changed outside the allowed paths', 'Expected but untouched'))
    for label, items in zip(labels, (typos, outside, untouched)):
        if ja:
            print(f'{label}：' + ('なし' if not items else '、'.join(items)))
        else:
            print(f'{label}: ' + ('none' if not items else ', '.join(items)))
    return 1 if outside or untouched else 0

if __name__ == '__main__':
    sys.exit(main())
