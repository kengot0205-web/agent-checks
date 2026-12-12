"""AI エージェントを 1 回動かし、終了・止まり・変わったファイルを記録する。"""
import json, os, signal, subprocess, sys, time
from pathlib import Path

# 子や孫もまとめて止められるように、新しいグループで起動する（OS で書き方が違う）
NEW_GROUP = ({'creationflags': subprocess.CREATE_NEW_PROCESS_GROUP} if os.name == 'nt'
             else {'start_new_session': True})

def kill_tree(proc):
    if os.name == 'nt':
        subprocess.run(['taskkill', '/T', '/F', '/PID', str(proc.pid)], capture_output=True)
    else:
        os.killpg(proc.pid, signal.SIGKILL)

def changed_files():
    out = subprocess.run(['git', 'status', '--porcelain'], capture_output=True, text=True, encoding='utf-8', errors='replace', check=True).stdout
    return {line[3:] for line in out.splitlines()}

def main():
    sys.stdout.reconfigure(errors='replace')
    log, stall_min, expect = Path(sys.argv[1]), float(sys.argv[2]), sys.argv[3].split(',')
    cmd = sys.argv[sys.argv.index('--') + 1:]
    before = changed_files()
    with open(log, 'w') as out:
        proc = subprocess.Popen(cmd, stdin=subprocess.DEVNULL, stdout=out, stderr=subprocess.STDOUT, **NEW_GROUP)
        last_size, last_change = 0, time.monotonic()
        while proc.poll() is None:
            time.sleep(1)
            size = log.stat().st_size
            if size != last_size:
                last_size, last_change = size, time.monotonic()
            elif time.monotonic() - last_change > stall_min * 60:
                kill_tree(proc)
                proc.wait()
                print(json.dumps({'result': 'stalled', 'minutes': stall_min}, ensure_ascii=False))
                return 2
    touched = changed_files() - before
    missing = [path for path in expect if path and path not in touched]
    result = {'result': 'ok' if proc.returncode == 0 and not missing else 'gap',
              'exit_code': proc.returncode, 'touched': sorted(touched), 'expected_but_untouched': missing}
    print(json.dumps(result, ensure_ascii=False))
    return 0 if result['result'] == 'ok' else 1

if __name__ == '__main__':
    sys.exit(main())
