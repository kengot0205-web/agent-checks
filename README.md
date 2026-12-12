# agent-checks — Claude Code・Codex の作業を機械で確かめる小さなスクリプト 5 本

English: [README.en.md](README.en.md)

AI のコーディング エージェント（Claude Code・Codex など）に作業を任せたとき、報告を読む前に機械で確かめるための、依存なしの Python スクリプトです。どれも 40 行前後（`last_session.py` だけ 120 行ほど）で、読んでそのまま直せます。

| スクリプト | 確かめること | 解説 |
| --- | --- | --- |
| `last_session.py` | Claude Code の作業のすぐあとに、その作業フォルダで流す。Claude Code がもともと残している記録を読み、最後の報告の「テストが通った」を最後に流したテストの要約の行と照らし、報告に出てこない未コミットのファイルを並べる（CI・依存・テストのファイルには印）。準備・フックは要らない | — |
| `watch_run.py` | エージェントが止まっていないか（ログが伸びない・時間切れ）。止めるときはプロセスの群れごと止め、前後の git の状態を残す | https://zenn.dev/kuro_urakata/articles/4e45bbde96f50c |
| `scope_check.py` | 変えたファイルが「触ってよい範囲」に収まり、「変わるはずの範囲」が本当に変わったか | Zenn（2026-12-16 公開） |
| `claim_vs_log.py` | 報告の「テストは全件合格」が、テストのログの最後の行と合うか（途中で切れたログは「未確認」） | Zenn（公開予定） |
| `one_at_a_time.py` | 全件テストなどの重いコマンドを、ほかの AI・セッションと重ならないように 1 本ずつ流す（`mkdir` の鍵・持ち主のいない鍵だけ外す・鍵なしでは流さない） | Zenn（公開予定） |

## 使い方

インストールは要りません。Claude Code を使ったばかりの作業フォルダで、1 行で試せます（Python 3 だけ）：

```sh
curl -fsSL https://raw.githubusercontent.com/kengot0205-web/agent-checks/main/last_session.py | python3 -
curl -fsSL https://raw.githubusercontent.com/kengot0205-web/agent-checks/main/claim_vs_log.py | python3 - report.txt test.log
```

Windows（PowerShell）では：

```powershell
irm https://raw.githubusercontent.com/kengot0205-web/agent-checks/main/last_session.py | python -
```

表示は、日本語の環境では日本語、それ以外では英語です（`AGENT_CHECKS_LANG=ja` か `en` で決められます）。

macOS・Linux・Windows で、毎回同じテストを流しています（Python 3.10 と 3.13。`.github/workflows/test.yml`）。


```sh
# ログのファイル・止まりと見なす分・変わるはずのファイル（カンマ区切り）・-- のあとに動かすコマンド
python3 watch_run.py agent.log 5 src/app.py,tests/test_app.py -- codex exec "..."
# 比べる元のコミット・触ってよい範囲のファイル・変わるはずの範囲のファイル
python3 scope_check.py main allowed.txt required.txt
# 完了の報告のファイル・テストのログのファイル
python3 claim_vs_log.py report.txt test.log
# 鍵のフォルダ・-- のあとに 1 本ずつ流したいコマンド（終わりのコードはそのコマンドのもの）
python3 one_at_a_time.py /tmp/full-test.lock -- python3 -m pytest
```

`last_session.py` と `claim_vs_log.py` の終わりのコードは、0 が問題なし、1 がずれあり、2 が未確認です。ほかの 2 本の終わりのコードは各ファイルの頭を見てください。CI や自分の回し役から呼べます。

## もっと確かめたいとき

この 5 本は、Mac 用の道具「AI Agent Guard」の考え方を小さく切り出したものです。Guard は、テストの弱め・skip の増加・報告に書かれていない変更などを 1 枚の表にまとめ、発注者に渡す週次の 1 枚と証拠の ZIP も作ります。体験版（無料）：https://aiagentguard.pages.dev/

## ライセンス

MIT
