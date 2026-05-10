# VolleyOps

バレーボールのローカル大会運営を補助するWebアプリケーションです。

## 最初の狙い

- 得点板担当者がスマホから試合結果を送信できる
- 本部側は送信された結果をDBに保存し、順位と対戦表へ自動反映する
- 参加チームはチーム固有URLから自分たちの試合と審判担当を確認できる
- 結果入力URLは試合ごとの固有トークンにし、入力開始時刻前は送信画面を出さない

## 起動

```bash
python3 -m venv .venv
.venv/bin/pip install -r requirements.txt
.venv/bin/python manage.py migrate
.venv/bin/python manage.py createsuperuser
.venv/bin/python manage.py runserver
```

デモデータを作る場合:

```bash
.venv/bin/python manage.py seed_demo
```

## 初期運用フロー

1. 管理画面で大会、チーム、コートを登録する
2. 管理画面で試合順と結果入力開始時刻を登録する
3. 得点板担当者には各試合の `score/<token>/` URLを共有する
4. 参加者には大会URL、チームにはチーム固有URLを共有する

## 今後の拡張候補

- CSVからの試合順一括登録
- 予選リーグ、決勝トーナメント、順位決定戦の自動生成
- 休憩時間、進行遅延、試合順変更の管理
- LINEやメールによる次試合準備通知
- 参加申込、参加費決済、キャンセル待ち管理
