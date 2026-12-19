# RADIAL 静的サイト

Notionのチームスペース「RADIAL」親ページと子ページ全部を、GitHub Pagesへ移した静的サイトです。
公開URL: https://nuage21.github.io/radial/

## 構成

- `index.html` … RADIAL親ページ
- `*.html` … 子ページ（Portal使い方ガイド、MTGスケジュール、Muse活用ガイド等、全13ページ）
- 画像30点は縮小・圧縮してHTMLへ埋め込み済み（`build.py` がローカルの `assets/` から生成。`assets/` 自体はリポジトリに入れていない）
- `data/pages.json` … 各ページ本文の原文データ（Notion取得時点）
- `data/mtg_schedule.json` … MTGスケジュールの構造化データ（毎日更新用）
- `data/image_map.json` … Notion画像参照と `assets/` ファイル名の対応表
- `build.py` … 上記データから全HTMLを再生成するスクリプト

## MTGスケジュールの毎日更新手順

1. `data/mtg_schedule.json` を書き換える
   - `months[].events[]` に予定を1件ずつ持つ。各予定は
     `date`（YYYY-MM-DD）／`weekday`／`start`／`end`／`title`／`venue`（会場）／
     `speaker`（登壇者）／`fee`（参加費）／`notes`（補足行）／
     `date_label`（画面に出る日付行）／`detail_lines`（画面に出る詳細行）を持つ
   - 月が増えたら `months` に `{label, year, month, events}` を追加する
   - ページ一番下のLINE用コピペテキストは `copy.text` に全文を持つ。
     予定を変えたら、こちらも合わせて書き換える（改行はそのまま保持される）
   - ページ冒頭（MASMEDIA ROOM案内）は `intro_body`
2. `python3 build.py` を実行する（このフォルダで）
3. `mtg-schedule.html` が再生成される。ブラウザで開いて確認する

今のNotion側の更新（スケジュール管理の総点検でNotion「MTGスケジュール」を書き換える形）から移す場合は、
総点検の出力先をこの `data/mtg_schedule.json` へ差し替え、`build.py` 実行後に
GitHubへpushする形にすれば、毎日更新がそのまま回ります（push手順は公開決定後に整備）。

## コピーボタン

MTGスケジュールページ一番下に「📋 コピーする」ボタンがあります。
押すと `copy.text` 全文（改行保持）をクリップボードへコピーし、「コピーしました」と表示します。
クリップボードAPIが使えない環境では、旧方式（textarea＋execCommand）へ自動で切り替えます。

## その他ページの更新

`data/pages.json` の該当ページ `body` を書き換えて `python3 build.py` を実行します。
内部リンクはNotion URLではなく相対リンク（例：`mtg-schedule.html`）へ変換済みです。
外部リンク（Portal、MASMEDIA、Google Drive、LINE等）は元のまま残しています。

## 公開前に本人が判断すべき点

- GitHub Pagesは基本公開ページで、URLを知っている人は誰でも見られます。
  PortalやGoogle Driveフォルダ、LINEアカウントへのリンクも外から見える形になります
- Muse活用ガイドには紹介コードがそのまま入っています（Notion原文どおり）
- ブックマークカードのタイトルは、Notion側の自動取得タイトルではなく
  こちらで付けた表示名です（リンク先自体は原文どおり）
- Notion側の削除は、移行内容を本人が確認してから
