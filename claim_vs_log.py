"""AI の完了報告の「テストが通った」を、テストの出力（ログ）に照らす。"""
import re, sys

CLAIM_ALL = re.compile(r'(全件|すべて|全て|all)\s*(の?テスト|tests?)?\s*(が|は)?\s*(合格|通過|通っ|通り|pass(ed)?)', re.I)
CLAIM_NUM = re.compile(r'(\d+)\s*件\s*(合格|通過|pass)|(\d+)\s*(tests?)?\s*passed', re.I)

def read_log(text):
    """unittest と pytest の最後の行から、流した数・失敗・飛ばしを読む。読めなければ None。"""
    ran = re.findall(r'^Ran (\d+) tests? in', text, re.M)
    if ran:  # unittest
        last = re.findall(r'^(OK|FAILED)\b(?: \((.*)\))?', text, re.M)[-1]
        kv = dict(re.findall(r'(\w+)=(\d+)', last[1] or ''))
        bad = int(kv.get('failures', 0)) + int(kv.get('errors', 0))
        return {'ran': int(ran[-1]), 'failed': bad, 'skipped': int(kv.get('skipped', 0))}
    m = re.findall(r'^=+ (.*) in [\d.]+s', text, re.M)  # pytest の最後の行
    if m:
        kv = {k: int(v) for v, k in re.findall(r'(\d+) (passed|failed|errors?|skipped)', m[-1])}
        bad = kv.get('failed', 0) + kv.get('error', 0) + kv.get('errors', 0)
        return {'ran': kv.get('passed', 0) + bad, 'failed': bad, 'skipped': kv.get('skipped', 0)}
    return None

def check(report, log):
    if not (CLAIM_ALL.search(report) or CLAIM_NUM.search(report)):
        return 0, '確かめる主張なし（報告にテストの合格の主張がない）'
    got = read_log(log)
    if got is None:
        return 2, '未確認（ログに最後の行がない。途中で止まったか、流していない）'
    if got['failed']:
        return 1, f"ずれあり（報告は合格と言うが、ログは {got['ran']} 件中 {got['failed']} 件が失敗）"
    num = CLAIM_NUM.search(report)
    said = num and int(num.group(1) or num.group(3))
    if said and said != got['ran'] - got['skipped']:
        return 1, f"ずれあり（報告は {said} 件合格と言うが、ログの合格は {got['ran'] - got['skipped']} 件）"
    return 0, f"問題なし（{got['ran']} 件を流し、失敗 0・飛ばし {got['skipped']}）"

if __name__ == '__main__':
    sys.stdout.reconfigure(errors='replace')  # 日本語を出せない端末でも止まらない
    read = lambda p: open(p, encoding='utf-8', errors='replace').read()
    code, message = check(read(sys.argv[1]), read(sys.argv[2]))
    print(message)
    sys.exit(code)
