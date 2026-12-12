"""重いコマンド（全件テストなど）を、ほかの AI やセッションと重ならないように 1 本ずつ流す。"""
import os, subprocess, sys, time
from pathlib import Path

def alive(pid):
    if os.name == 'nt':  # Windows：tasklist で「あるか」だけを見る
        out = subprocess.run(['tasklist', '/FI', f'PID eq {pid}', '/NH', '/FO', 'CSV'],
                             capture_output=True, text=True, errors='replace').stdout
        return f'"{pid}"' in out
    try:
        os.kill(pid, 0)
    except ProcessLookupError:
        return False
    except PermissionError:
        return True  # 権限のちがう相手でも「いる」
    return True

def take(lock, wait_note_sec=1800):
    started = time.monotonic(); noted = started
    while True:
        try:
            lock.mkdir()                       # あれば失敗する＝先に作れた 1 本だけが進む
            (lock / 'pid').write_text(str(os.getpid()))
            return
        except FileExistsError:
            pid = (lock / 'pid').read_text().strip() if (lock / 'pid').exists() else ''
            if pid.isdigit() and not alive(int(pid)):
                (lock / 'pid').unlink(missing_ok=True); lock.rmdir(); continue   # 持ち主がいない鍵だけ外す
        if time.monotonic() - noted > wait_note_sec:   # 鍵なしでは流さない。待っていることだけ知らせる
            print(f'まだ順番を待っています（{(time.monotonic() - started) / 60:.0f} 分）', file=sys.stderr); noted = time.monotonic()
        time.sleep(5)

def main():
    sys.stderr.reconfigure(errors='replace')
    lock = Path(sys.argv[1]); cmd = sys.argv[sys.argv.index('--') + 1:]
    take(lock)
    try:
        return subprocess.run(cmd).returncode
    finally:
        if (lock / 'pid').exists() and (lock / 'pid').read_text().strip() == str(os.getpid()):
            (lock / 'pid').unlink(); lock.rmdir()   # 外すのは持ち主だけ

if __name__ == '__main__':
    sys.exit(main())
