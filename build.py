#!/usr/bin/env python3
"""RADIAL静的サイト生成スクリプト。
data/pages.json（各ページ本文）と data/mtg_schedule.json（MTGスケジュール）を読み、
同じフォルダへHTMLを生成する。MTGスケジュールの毎日更新は
data/mtg_schedule.json を書き換えて `python3 build.py` を実行するだけでよい。
"""
import json, re, html, os, base64, io, mimetypes
from urllib.parse import urlparse

ROOT = os.path.dirname(os.path.abspath(__file__))
pages = json.load(open(os.path.join(ROOT, "data/pages.json"), encoding="utf-8"))["pages"]
mtg = json.load(open(os.path.join(ROOT, "data/mtg_schedule.json"), encoding="utf-8"))
image_map = json.load(open(os.path.join(ROOT, "data/image_map.json"), encoding="utf-8"))
slug_by_id = {p["id"]: p["slug"] for p in pages}
title_by_id = {p["id"]: p["title"] for p in pages}

_data_uri_cache = {}
def image_data_uri(fn):
    """画像を縮小・圧縮してdata URI化する（GitHubへテキストとしてpushできる形）。"""
    if fn in _data_uri_cache:
        return _data_uri_cache[fn]
    path = os.path.join(ROOT, "assets", fn)
    try:
        from PIL import Image
        im = Image.open(path)
        if im.width > 900:
            im = im.resize((900, round(im.height * 900 / im.width)), Image.LANCZOS)
        buf = io.BytesIO()
        if im.mode in ("RGBA", "LA") and im.getextrema()[-1][0] < 255:
            im.save(buf, "PNG", optimize=True)
            mime = "image/png"
        else:
            im.convert("RGB").save(buf, "JPEG", quality=82, optimize=True)
            mime = "image/jpeg"
        data = buf.getvalue()
    except Exception:
        data = open(path, "rb").read()
        mime = mimetypes.guess_type(path)[0] or "image/png"
    uri = f"data:{mime};base64," + base64.b64encode(data).decode()
    _data_uri_cache[fn] = uri
    return uri

def notion_id(url):
    m = re.search(r"/p/(?:[^/?#]*-)?([0-9a-f]{32})", url or "")
    return m.group(1) if m else None

def internal_href(url):
    pid = notion_id(url)
    if pid in slug_by_id:
        return slug_by_id[pid] + ".html"
    return None

BOOKMARK_LABELS = [
    ("AKfycbw0dvY1jVWtig9lgOXRfpVkN2ZKhIwgrAnsT_3ndRaLdo2t_VabIOJVXpALwvFO9ZXdGA", "スポーツ対戦表・チーム編成"),
    ("script.google.com", "Portal"),
    ("masmedia.co.jp", "MASMEDIA ROOM"),
    ("heckel.ne.jp", "HECKEL DREAMY LINE"),
    ("amwaylive.com", "ABO向けクレジットカード比較"),
    ("qcrecipe.blog.jp", "QCレシピ"),
    ("youtube.com/playlist", "レシピ（YouTube）"),
    ("notebooklm.google.com/notebook/24db88ba", "Products MASTER（NotebookLM）"),
    ("notebooklm.google.com/notebook/c9e3a6fd", "ABO Business Support（NotebookLM）"),
    ("drive.google.com/drive/folders/17fSpXi5mmosgH7du035dOvErUSdN4Oht", "プロダクツ（Google Drive）"),
    ("drive.google.com/drive/folders/1wAwBGDpu4ao8yaTDkSolVNjda_QbmHSl", "ビジネス・ルール（Google Drive）"),
    ("drive.google.com/drive/folders/19Jr8w28XR1C0JZZ9RURf3aGl8hi0TPnZ", "企業力・UPLINE（Google Drive）"),
    ("drive.google.com/drive/folders/1aaSjUFWCaPmi3aCA9OHwhcuA1b7wiETA", "SNS運用（Google Drive）"),
    ("drive.google.com/drive/folders/1rPi7II0gs533-n7G21CqYYjBV6ERZtaq", "AI活用（Google Drive）"),
    ("drive.google.com/drive/folders/15inuGKFd2X_-sZwJN8tolsG6i6ucLHTT", "上原さんミーティング（Google Drive）"),
    ("drive.google.com/drive/folders/1-SG8IGilgnDNhKpKGhF61aRSKGKaqxK4", "レシピ（Google Drive）"),
    ("drive.google.com/drive/folders", "Google Drive フォルダ"),
    ("docs.google.com/presentation", "マーケティングプランの細かい話（Googleスライド）"),
    ("drive.google.com/file", "Google Drive ファイル"),
    ("sports-timer.nuage21.workers.dev", "タイマー"),
    ("boozeuporder.netlify.app", "BOOZE UP BAR 注文ページ"),
    ("nuage21.github.io/team-quiz", "みんなでチームクイズ"),
    ("nuage21.github.io/karaoke", "カラオケ動画の作り方"),
    ("line.me/ti/p", "りょーた LINEアカウント"),
    ("line.me/R/ti/p", "Portal LINE公式アカウント"),
    ("nutrilite.jp/products/purpose", "NUTRILITE 製品検索"),
    ("nutrilite.jp", "NUTRILITE 公式サイト"),
    ("artistry.jp", "ARTISTRY 公式サイト"),
    ("myaccount.google.com", "Googleアカウント 接続済みアプリ"),
]

def bookmark_label(url):
    for key, label in BOOKMARK_LABELS:
        if key in url:
            return label
    u = urlparse(url)
    return u.netloc + (u.path if u.path not in ("", "/") else "")

def inline(text):
    # 許可タグを退避してからエスケープし、Markdownリンク等を変換する
    stash = []
    def keep(m):
        stash.append(m.group(0) if hasattr(m, "group") else m); return f"\x00{len(stash)-1}\x00"
    text = re.sub(r"</?(?:b|code|small|br\s*/?)>", keep, text)
    text = re.sub(r'<span class="nowrap">|</span>', keep, text) if 'class="nowrap"' in text else text
    text = re.sub(r'<span color="(\w+)">', lambda m: keep(f'<span class="c-{m.group(1)}">'), text)
    text = text.replace("</span>", keep("</span>")) if "</span>" in text else text
    # mention / notionリンク
    def mention(m):
        url, label = m.group(1), re.sub(r"</?b>", "", m.group(2))
        href = internal_href(url) or url
        return keep(f'<a class="mention" href="{html.escape(href)}">📄 {html.escape(label)}</a>')
    text = re.sub(r'<mention url="([^"]+)">(.*?)</mention>', mention, text)
    text = html.escape(text, quote=False)
    text = re.sub(r"\[([^\]]+)\]\((https?://[^)\s]+)\)",
                  lambda m: f'<a href="{m.group(2)}" target="_blank" rel="noopener">{m.group(1)}</a>', text)
    text = re.sub(r"(?<!href=\")(?<!>)(https?://[^\s<]+)",
                  lambda m: f'<a href="{m.group(1)}" target="_blank" rel="noopener">{m.group(1)}</a>', text)
    for i, s in enumerate(stash):
        text = text.replace(f"\x00{i}\x00", s)
    return text

def bookmark_html(url):
    url = url.replace("&amp;", "&")
    href = internal_href(url)
    if href:
        return f'<a class="page-link" href="{href}"><span class="page-icon">📄</span>{html.escape(title_by_id[notion_id(url)])}</a>'
    host = urlparse(url).netloc
    return (f'<a class="bookmark" href="{html.escape(url)}" target="_blank" rel="noopener">'
            f'<span class="bm-title">{html.escape(bookmark_label(url)).replace("（", "<br>（", 1)}</span>'
            f'<span class="bm-url">{html.escape(host)}</span></a>')

CURRENT_SLUG = ""
_heading_n = 0
def toc_anchor(title):
    return "sec-" + re.sub(r"[^0-9A-Za-z\u3040-\u30ff\u4e00-\u9fff]+", "-", title).strip("-")

def make_toc(body):
    return [(toc_anchor(t), t) for t in re.findall(r"^##\s+(.+)$", body, flags=re.M)]

def convert(body, toc=None):
    body = body.replace("Muse活用ガイド｜はじめ方・紹介コード・使い方まとめ", "Muse活用ガイド")
    body = body.replace("\\.", ".")
    body = re.sub(r'<bookmark source="(https://line\.me/[^"]+)">\s*([^<]+?)\s*</bookmark>',
                  r'<a class="line-btn" href="\1" target="_blank" rel="noopener">\2</a>', body)
    lines = body.split("\n")
    out, i, list_type = [], 0, None
    def close_list():
        nonlocal list_type
        if list_type:
            out.append(f"</{list_type}>"); list_type = None
    while i < len(lines):
        line = lines[i].rstrip()
        s = line.strip()
        if not s or s in ("<p />", "<p>", "</p>"):
            close_list(); i += 1; continue
        if s.startswith('<a class="line-btn"'):
            close_list(); out.append(s); i += 1; continue
        m = re.match(r'<callout(?: icon="([^"]*)")?(?: color="([^"]*)")?>', s)
        if m:
            close_list(); buf = []; i += 1
            while i < len(lines) and lines[i].strip() != "</callout>":
                buf.append(lines[i]); i += 1
            i += 1
            inner = convert("\n".join(buf), toc)
            # 「いちばん短い手順」の囲みだけ、番号を左端へ寄せる
            short = 'いちばん短い手順' in "\n".join(buf)
            icon = f'<span class="callout-icon">{m.group(1)}</span>' if m.group(1) and not short else ""
            cls = (m.group(2) or "") + (" short-steps" if short else "")
            out.append(f'<div class="callout {cls}">{icon}<div class="callout-body">{inner}</div></div>')
            continue
        if s.startswith("<toggle"):
            close_list(); buf = []; i += 1
            while i < len(lines) and lines[i].strip() != "</toggle>":
                buf.append(lines[i]); i += 1
            i += 1
            while buf and not buf[0].strip(): buf.pop(0)
            summary = inline(buf.pop(0).strip()) if buf else ""
            out.append(f'<details class="toggle"><summary>{summary}</summary>{convert(chr(10).join(buf), toc)}</details>')
            continue
        if s.startswith("<table>") or s.startswith("<table "):
            close_list(); buf = [line]; i += 1
            while i < len(lines) and "</table>" not in lines[i]:
                buf.append(lines[i]); i += 1
            if i < len(lines): buf.append(lines[i]); i += 1
            tbl = "\n".join(buf)
            # 「やりたいこと／読むところ」表だけ1列目を広くする
            tbl_cls = ' class="wide-first"' if ('やりたいこと' in tbl and '読むところ' in tbl) else ''
            tbl = re.sub(r'<table[^>]*>', f'<div class="table-wrap"><table{tbl_cls}>', tbl)
            tbl = tbl.replace("</table>", "</table></div>")
            tbl = re.sub(r"<colgroup>.*?</colgroup>", "", tbl, flags=re.S)
            # 括弧だけが折り返す表セルは、括弧を外して小さい添え書きにする
            tbl = tbl.replace('<b>未払い・振込合計<br /></b>（黄色の大きい数字）',
                              '<b>未払い・振込合計</b><br /><small>黄色の大きい数字</small>')
            tbl = tbl.replace('（見学0円）', '<br /><small>見学0円</small>')
            tbl = tbl.replace('（アフターのみ0円）', '<br /><small>アフターのみ0円</small>')
            # セル全体を囲む「」は、開き括弧だけが折り返すため外す
            tbl = re.sub(r"<td>\s*「([^<]*)」\s*</td>", r"<td>\1</td>", tbl)
            # 短い引用は括弧と離れないようにする
            tbl = re.sub(r"「([^<]{1,12})」", r'<span class="nowrap">「\1」</span>', tbl)
            tbl = re.sub(r"<td>(.*?)</td>", lambda mm: f"<td>{inline(mm.group(1).strip())}</td>", tbl, flags=re.S)
            out.append(tbl); continue
        if s == "<quote>":
            close_list(); buf = []; i += 1
            while i < len(lines) and lines[i].strip() != "</quote>":
                buf.append(lines[i]); i += 1
            i += 1
            out.append(f"<blockquote>{convert(chr(10).join(buf), toc)}</blockquote>"); continue
        if s == "<columns>":
            close_list(); cols = []; i += 1
            while i < len(lines) and lines[i].strip() != "</columns>":
                cm = re.match(r'<column ratio="(\d+)">', lines[i].strip())
                if cm:
                    ratio = cm.group(1); buf = []; i += 1
                    while i < len(lines) and lines[i].strip() != "</column>":
                        buf.append(lines[i]); i += 1
                    i += 1
                    cols.append(f'<div class="column" style="flex:{ratio} 1 0">{convert(chr(10).join(buf), toc)}</div>')
                else:
                    i += 1
            i += 1
            out.append(f'<div class="columns">{"".join(cols)}</div>'); continue
        if s == "<table-of-contents />":
            close_list(); i += 1
            if toc:
                items = "".join(f'<li><a href="#{a}">{html.escape(t)}</a></li>' for a, t in toc)
                out.append(f'<ul class="toc-manual">{items}</ul>')
            continue
        m = re.match(r'<p color="(\w+)">', s)
        if m:
            close_list(); buf = []; i += 1
            while i < len(lines) and lines[i].strip() != "</p>":
                buf.append(lines[i].strip()); i += 1
            i += 1
            out.append(f'<p class="p-{m.group(1)}">{inline(" ".join(buf))}</p>'); continue
        m = re.match(r'<page url="([^"]+)">', s)
        if m:
            close_list(); buf = []; i += 1
            while i < len(lines) and lines[i].strip() != "</page>":
                buf.append(lines[i].strip()); i += 1
            i += 1
            label = re.sub(r"</?b>", "", " ".join(buf)).strip()
            href = internal_href(m.group(1)) or m.group(1)
            out.append(f'<a class="page-link" href="{html.escape(href)}"><span class="page-icon">📄</span>{html.escape(label)}</a>')
            continue
        m = re.match(r'<bookmark source="([^"]+)"\s*/>', s)
        if m:
            close_list(); out.append(bookmark_html(m.group(1))); i += 1; continue
        m = re.match(r'<link-preview url="[^"]*" source="([^"]+)"\s*/>', s)
        if m:
            close_list(); out.append(bookmark_html(m.group(1))); i += 1; continue
        m = re.match(r'<image source="([^"]+)"\s*/?>', s)
        if m:
            close_list()
            ref = m.group(1).replace("&amp;", "&")
            fn = image_map.get(ref)
            caption = ""
            if not s.endswith("/>"):
                buf = []; i += 1
                while i < len(lines) and lines[i].strip() != "</image>":
                    buf.append(lines[i].strip()); i += 1
                caption = " ".join([b for b in buf if b])
            if fn:
                img = f'<img class="page-img" src="{image_data_uri(fn)}" alt="{html.escape(caption)}" loading="lazy">'
                if CURRENT_SLUG in ("initial-setup", "initial-setup-missed"):
                    img = f'<figure class="step-fig">{img}</figure>'
                elif caption:
                    img = f'<figure class="page-fig">{img}<figcaption>{inline(caption)}</figcaption></figure>'
                out.append(img)
            else:
                out.append('<p class="missing-img">（画像を移行できませんでした）</p>')
            i += 1; continue
        if s.startswith("```"):
            close_list(); buf = []; i += 1
            while i < len(lines) and not lines[i].strip().startswith("```"):
                buf.append(lines[i]); i += 1
            i += 1
            txt = chr(10).join(buf)
            hide = ' style="max-height:120px;overflow-y:auto;overflow-x:hidden"' if len(txt) > 200 else ''
            out.append('<div class="copy-box"><button class="copy-btn" type="button" onclick="copyPre(this)">📋 コピーする</button><span class="copy-done" role="status"></span>' + f"<pre class=\"copy-text\"{hide}><code>{html.escape(txt)}</code></pre></div>"); continue
        m = re.match(r'<h([123])(?: color="([^"]*)")?>', s)
        if m:
            close_list(); buf = []; i += 1
            while i < len(lines) and lines[i].strip() not in ("</h1>", "</h2>", "</h3>"):
                buf.append(lines[i].strip()); i += 1
            i += 1
            cls = f' class="h-{m.group(2)}"' if m.group(2) else ""
            globals().__setitem__("_heading_n", _heading_n + 1)
            out.append(f'<h{m.group(1)} id="sec-{_heading_n}"{cls}>{inline(" ".join(buf))}</h{m.group(1)}>'); continue
        m = re.match(r"(#{1,3})\s+(.*)", s)
        if m:
            close_list(); lv = len(m.group(1))
            globals().__setitem__("_heading_n", _heading_n + 1)
            hid = toc_anchor(m.group(2)) if (toc is not None and lv == 2) else f"sec-{_heading_n}"
            out.append(f'<h{lv} id="{hid}">{inline(m.group(2))}</h{lv}>'); i += 1; continue
        if s == "---":
            close_list(); out.append("<hr>"); i += 1; continue
        m = re.match(r"(\s*)-\s+(.*)", line)
        if m:
            item = m.group(2)
            parts = re.split(r"<br\s*/?>", item)
            first = re.sub(r"</?b>", "", parts[0]).strip()
            # 用語・名称＋説明の形はカードにする（ピンレベル／用語集／ミーティング解説）
            if CURRENT_SLUG in ("pin-level", "glossary", "meeting-guide") and len(parts) > 1 and len(first) <= 32:
                close_list()
                rest = "".join(f"<p>{inline(x.strip())}</p>" for x in parts[1:] if x.strip())
                out.append(f'<section class="def-card"><h3 class="def-term">{inline(first)}</h3>{rest}</section>')
                i += 1; continue
            if list_type != "ul": close_list(); out.append('<ul class="plain-list">'); list_type = "ul"
            chip = ""
            for color, cls in (("青 …", "dot-blue"), ("黄 …", "dot-yellow"), ("赤 …", "dot-red")):
                if item.startswith(color):
                    chip = f'<span class="dot {cls}"></span>'; break
            out.append(f"<li>{chip}{inline(item)}</li>"); i += 1; continue
        m = re.match(r"(\s*)\d+\.\s+(.*)", line)
        if m:
            if list_type != "ol": close_list(); out.append('<ol class="steps">'); list_type = "ol"
            out.append(f"<li>{inline(m.group(2))}</li>"); i += 1; continue
        # 「① 見出し＋説明」が連続する説明は、1項目ごとのカードにする
        # （画像の赤い丸番号と対応が分かるよう、番号は赤丸バッジにする）
        m = re.match(r"<b>([①-⑩])\s*(.*?)</b>(?:<br\s*/?>\s*(.*))?$", s)
        if m:
            close_list()
            num = "①②③④⑤⑥⑦⑧⑨⑩".index(m.group(1)) + 1
            desc = (m.group(3) or "").strip()
            body_html = f"<p>{inline(desc)}</p>" if desc else ""
            i += 1
            if not desc:
                # 見出しだけの項目は、直後の箇条書きを説明としてカードへ入れる
                j = i
                while j < len(lines) and not lines[j].strip():
                    j += 1
                buf = []
                while j < len(lines) and re.match(r"\s*-\s+", lines[j]):
                    buf.append(lines[j]); j += 1
                if buf:
                    body_html = convert("\n".join(buf), toc)
                    i = j
            out.append(
                f'<section class="num-card"><div class="num-head">'
                f'<span class="num-badge">{num}</span>'
                f'<h3 class="num-title">{inline(m.group(2).strip())}</h3></div>'
                + (f'<div class="num-body">{body_html}</div>' if body_html else "")
                + "</section>")
            continue
        close_list()
        if s.startswith("<b>Q."):
            qa = re.split(r"<br\s*/?>", s)
            q = inline(qa[0]); a = inline(" ".join(x.strip() for x in qa[1:]))
            out.append(f'<section class="faq-card"><p class="faq-q">{q}</p><p class="faq-a">{a}</p></section>')
        else:
            out.append(f"<p>{inline(s)}</p>")
        i += 1
    close_list()
    return "\n".join(out)

CSS = """
*{box-sizing:border-box}
html,body{overflow-x:clip}
body{margin:0;background:#191919;color:#d4d4d4;font-family:-apple-system,BlinkMacSystemFont,"Segoe UI","Hiragino Kaku Gothic ProN","Noto Sans JP",sans-serif;line-height:1.65;font-size:16px}
main{max-width:720px;margin:0 auto;padding:48px 24px 96px}
.breadcrumb{white-space:nowrap;overflow:hidden;text-overflow:ellipsis;position:sticky;top:0;z-index:10;background:#191919;font-size:14px;color:#9b9b9b;margin:-24px -24px 24px;padding:14px 24px;border-bottom:1px solid #2f2f2f}
.breadcrumb a{color:#9b9b9b;text-decoration:none}
.breadcrumb a:hover{background:#2c2c2c;border-radius:4px}
h1.page-title{font-size:40px;font-weight:700;line-height:1.2;margin:0 0 28px;word-break:keep-all;overflow-wrap:anywhere}
h1{font-size:26px;margin:40px 0 12px;padding:10px 14px;background:#252525;border-left:5px solid #333333;border-radius:8px} h2{font-size:22px;margin:34px 0 10px;padding-bottom:0;border-bottom:none} body.page-glossary h2,body.page-pin-level h2,body.page-meeting-guide h2{padding-bottom:6px;border-bottom:2px solid #333} body.page-muse-guide h2{background:#2c2c2c;border:1px solid #3a3a3a;border-radius:8px;padding:10px 14px;margin-top:36px} h3{font-size:18px;margin:24px 0 6px;color:#fff} h1,h2,h3{word-break:keep-all;overflow-wrap:anywhere}
h2.h-blue{color:#ffffff;margin-bottom:2px} h2.h-gray_bg{background:#2c2c2c;padding:6px 12px;border-radius:6px}
p{margin:6px 0} ul,ol{margin:6px 0;padding-left:26px} li{margin:3px 0}
hr{border:none;height:14px;margin:4px 0}
a{color:#d4d4d4}
.callout{display:flex;gap:10px;background:#252525;border:1px solid #333;border-radius:12px;padding:14px 16px;margin:14px 0 10px}
h1.page-title + .callout{margin-top:10px}
.callout.ev-card{margin:6px 0}
.callout.blue_bg{background:#252525}.callout.orange_bg{background:#252525}
.callout.red_bg{background:#252525}.callout.yellow_bg{background:#252525}
.callout-icon{font-size:18px;line-height:1.5}
.callout-body{flex:1;min-width:0}.callout-body h2{margin:0;font-size:20px}
.callout-body p:first-child{margin-top:0}.callout-body p:last-child{margin-bottom:0}
.page-link{display:flex;align-items:center;gap:8px;padding:5px 6px;border-radius:6px;text-decoration:none;font-weight:500}
.page-link:hover{background:#2c2c2c}
.page-icon{opacity:.75}
.bookmark{display:block;border:1px solid #2f2f2f;border-radius:8px;padding:12px 16px;margin:8px 0;text-decoration:none}
.bookmark:hover{background:#252525}
.bm-title{display:block;font-weight:500;overflow-wrap:anywhere}
.bm-url{display:block;font-size:13px;color:#9b9b9b;margin-top:2px}
.page-img{max-width:100%;border-radius:8px;margin:10px 0;display:block}
pre{background:#252525;border-radius:8px;padding:16px;overflow-x:auto;font-size:14px;line-height:1.6}
code{font-family:ui-monospace,SFMono-Regular,Menlo,monospace;background:#2c2c2c;border-radius:4px;padding:1px 5px}
pre code{background:none;padding:0}
blockquote{border-left:3px solid #d4d4d4;margin:12px 0;padding:2px 0 2px 16px}
.table-wrap{overflow-x:auto;margin:12px 0}
table{border-collapse:collapse;width:100%;font-size:15px;table-layout:fixed}
td:first-child{width:34%;word-break:keep-all;overflow-wrap:anywhere}
table.wide-first td:first-child{width:75%}
.callout.short-steps ol.steps>li{padding-left:42px}
.callout.short-steps ol.steps>li::before{left:8px}
td small{font-size:13px;color:#9b9b9b;font-weight:400}
.nowrap{white-space:nowrap}
td{border:1px solid #2f2f2f;padding:8px 12px;vertical-align:top}
tr:first-child td{background:#252525;font-weight:600}
.c-orange{color:#ffa344}
.mention{text-decoration:none;border-bottom:1px solid #4a4a4a}
details.toggle{margin:16px 0}
details.toggle>summary{cursor:pointer}
.page-subtitle{font-size:15px;color:#9b9b9b;margin:-18px 0 28px;white-space:nowrap;overflow:hidden;text-overflow:ellipsis}
.line-btn{display:block;text-align:center;background:#06c755;color:#fff;font-weight:700;font-size:17px;border-radius:10px;padding:14px 16px;margin:12px 0;text-decoration:none}
.copy-box{border:1px solid #2f2f2f;border-radius:8px;padding:16px;margin:12px 0}
.copy-btn{display:inline-block;background:#333333;color:#fff;border:none;border-radius:6px;padding:10px 22px;font-size:16px;font-weight:600;cursor:pointer}
.copy-btn:active{opacity:.85}
.copy-done{margin-left:12px;color:#4dab9a;font-weight:600}
.copy-text{max-height:420px;overflow:auto;white-space:pre-wrap;overflow-wrap:anywhere}

.toc{background:#202020;border:1px solid #333;border-radius:12px;padding:14px 16px;margin:0 0 8px}
.toc-title{margin:0 0 8px;font-weight:700;color:#fff}
.toc-links{display:flex;flex-wrap:wrap;gap:8px}
.toc-links a{background:#2c2c2c;border:1px solid #3a3a3a;border-radius:999px;padding:5px 12px;text-decoration:none;font-size:14px;line-height:1.4}
.def-card{background:#222;border:1px solid #333;border-left:5px solid #333333;border-radius:12px;padding:14px 16px;margin:10px 0}
.def-term{margin:0 0 6px;font-size:20px;color:#fff}
.def-card p{margin:4px 0;color:#e6e6e6}
.num-card{background:#252525;border:1px solid #333;border-radius:12px;padding:12px 14px;margin:10px 0}
.num-head{display:flex;align-items:center;gap:10px}
.num-badge{flex:0 0 auto;width:26px;height:26px;border-radius:50%;background:#d81f3e;color:#fff;font-weight:700;font-size:15px;display:flex;align-items:center;justify-content:center}
.num-title{margin:0;font-size:17px;color:#fff}
.num-body{margin-top:6px}
.num-body p{margin:4px 0}
.num-body ul{margin:4px 0}
.faq-card{background:#222;border:1px solid #333;border-radius:12px;padding:14px 16px;margin:10px 0}
.faq-q{margin:0 0 6px;color:#fff}.faq-a{margin:0}
ol.steps{list-style:none;counter-reset:step;padding-left:0}
ol.steps>li{counter-increment:step;position:relative;background:#222;border:1px solid #333;border-radius:12px;padding:12px 14px 12px 52px;margin:10px 0}
ol.steps>li::before{content:counter(step);position:absolute;left:14px;top:12px;width:26px;height:26px;border-radius:50%;background:#333333;color:#fff;font-weight:700;display:flex;align-items:center;justify-content:center;font-size:15px}
ul.plain-list>li{margin:7px 0}
.dot{display:inline-block;width:12px;height:12px;border-radius:50%;margin-right:8px;vertical-align:-1px}
.dot-blue{background:#529cca}.dot-yellow{background:#e8c547}.dot-red{background:#e05d5d}
.step-fig{margin:0;counter-increment:figstep}
main{counter-reset:figstep}
.step-fig{position:relative}
.step-fig::before{content:"手順 " counter(figstep);display:inline-block;background:#333333;color:#fff;font-weight:700;font-size:14px;border-radius:999px;padding:3px 12px;margin:18px 0 2px}
.bookmark{border-radius:12px;background:#202020;padding:16px}
.page-link{background:#202020;border:1px solid #333;border-radius:12px;padding:14px 16px;margin:8px 0}
td:first-child{color:#fff;font-weight:600}
tr:nth-child(even) td{background:#1e1e1e}
img.page-img{border:1px solid #333}
/* トップページ専用：解説ページ見直し前の見た目に戻す */
body.page-index main{padding-top:48px}
body.page-index h1.page-title{background:transparent;border-left:none;padding:0;margin-bottom:28px;color:#d4d4d4;letter-spacing:normal}
body.page-index .callout{align-items:flex-start;background:#252525;border:1px solid #333;border-left:1px solid #333;border-radius:12px;padding:14px 16px;margin:28px 0 12px}
body.page-index h1.page-title + .callout{margin-top:10px}
body.page-index .callout-icon{font-size:18px;line-height:1.5}
body.page-index .callout-body h2{margin:0;padding:0;border-bottom:none;font-size:20px;line-height:1.65;color:#d4d4d4}
body.page-index p{margin:4px 0;color:#d4d4d4}
body.page-index hr{display:block;border:none;height:12px;margin:4px 0}
body.page-index .page-link{background:transparent;border:none;border-radius:6px;padding:3px 6px;margin:0;color:#d4d4d4;font-weight:500}
body.page-index .bookmark{background:transparent;border:1px solid #2f2f2f;border-radius:8px;padding:12px 16px;margin:8px 0;color:#d4d4d4}
body.page-index .page-link:hover,body.page-index .bookmark:hover{background:#2c2c2c;border-color:#2f2f2f}
body.page-index .bm-title{font-weight:500;color:#d4d4d4;line-height:1.65}
body.page-index .bm-url{font-size:13px;color:#9b9b9b;margin-top:2px}
body.page-index ul.plain-list{list-style:disc;padding-left:26px;margin:6px 0}
body.page-index ul.plain-list>li{margin:3px 0;color:#d4d4d4;font-size:16px;font-weight:400}
body.page-index .mention{display:inline;background:transparent;border:none;border-bottom:none;border-radius:0;padding:0;margin:0;color:#d4d4d4;font-weight:400}
body.page-index .mention:hover{background:#2c2c2c;border-radius:6px}
body.page-index .line-btn{margin:12px 0;border-radius:10px}
.columns{display:flex;gap:24px;margin:10px 0}.column{min-width:0}
.page-fig{margin:10px 0}.page-fig figcaption{font-size:13px;color:#9b9b9b;margin-top:4px}
.p-gray_bg{background:#2c2c2c;border-radius:6px;padding:6px 12px;font-weight:600}
.callout.gray_bg{background:#252525}
ul.toc-manual{list-style:none;padding-left:4px}ul.toc-manual a{text-decoration:none}ul.toc-manual a:hover{text-decoration:underline}
details.toggle>summary{font-size:17px;font-weight:600;margin:6px 0;cursor:pointer}
@media(max-width:600px){.columns{flex-direction:column;gap:0}}
@media(max-width:600px){body.page-index main{padding-top:32px}}
@media(max-width:600px){table{font-size:14px}td{padding:8px}main{padding:32px 18px 72px}.breadcrumb{margin:-8px -18px 24px;padding:12px 18px}h1.page-title{font-size:28px}}
"""

COPY_JS = """
async function copySchedule(btn){
  const text=document.getElementById('copy-text').textContent;
  const done=document.getElementById('copy-done');
  try{
    await navigator.clipboard.writeText(text);
  }catch(e){
    const ta=document.createElement('textarea');
    ta.value=text; ta.style.position='fixed'; ta.style.opacity='0';
    document.body.appendChild(ta); ta.select(); ta.setSelectionRange(0,text.length);
    try{ document.execCommand('copy'); }catch(_){}
    document.body.removeChild(ta);
  }
  done.textContent='コピーしました';
  btn.textContent='コピーしました ✓';
  setTimeout(()=>{done.textContent='';btn.textContent='📋 コピーする';},2500);
}
"""

def render_mtg():
    out = [convert(mtg["intro_body"])]
    for month in mtg["months"]:
        out.append(f'<h2 class="h-blue">{html.escape(month["label"])}</h2>')
        for ev in month["events"]:
            lines = [f'<p><b>{html.escape(ev["date_label"])}</b></p>',
                     f'<p><b>{html.escape(ev["title"])}</b></p>']
            for d in ev["detail_lines"]:
                lines.append(f"<p>{inline(d)}</p>")
            out.append(f'<div class="callout ev-card {ev["color"]}"><span class="callout-icon">{ev["icon"]}</span>'
                       f'<div class="callout-body">{"".join(lines)}</div></div>')
    c = mtg["copy"]
    out.append(f'<h2 style="color:#4dab9a">{html.escape(c["title"])}</h2>')
    out.append(f'<p>{inline(c["note"])}</p>')
    out.append('<div class="copy-box">'
               '<button class="copy-btn" type="button" onclick="copySchedule(this)">📋 コピーする</button>'
               '<span class="copy-done" id="copy-done" role="status"></span>'
               f'<pre class="copy-text" id="copy-text">{html.escape(c["text"])}</pre></div>')
    out.append(f"<script>{COPY_JS}</script>")
    return "\n".join(out)

def page_html(p):
    global CURRENT_SLUG, _heading_n
    CURRENT_SLUG = p["slug"]; _heading_n = 0
    body = render_mtg() if p["slug"] == "mtg-schedule" else convert(p["body"], make_toc(p["body"]) if p["slug"] in ("salon-manual", "event-fee") else None)
    if p["slug"] in ("portal-guide", "portal-line-guide", "muse-guide", "pin-level", "meeting-guide", "glossary", "olive"):
        heads = re.findall(r'<h([12]) id="(sec-\d+)"[^>]*>(.*?)</h\1>', body)
        heads = [(i, re.sub(r"<[^>]+>", "", t).strip()) for _, i, t in heads]
        if len(heads) >= 3:
            toc = '<nav class="toc" aria-label="目次"><p class="toc-title">目次</p><div class="toc-links">' + "".join(
                f'<a href="#{i}">{html.escape(t)}</a>' for i, t in heads) + "</div></nav>"
            body = toc + "\n" + body
    crumb_title = "Muse活用ガイド" if p["slug"] == "muse-guide" else p["title"]
    crumb = "" if p["slug"] in ("index", "olive", "salon-manual", "event-fee") else '<nav class="breadcrumb"><a href="index.html">RADIAL</a> / ' + html.escape(crumb_title) + "</nav>"
    if p["slug"] == "muse-guide":
        title_html = '<h1 class="page-title">Muse活用ガイド</h1><p class="page-subtitle">はじめ方・紹介コード・使い方まとめ</p>'
    else:
        title_html = f'<h1 class="page-title">{html.escape(p["title"])}</h1>' 
    return f"""<!DOCTYPE html>
<html lang="ja">
<head>
<meta charset="utf-8">
<meta name="viewport" content="width=device-width, initial-scale=1">
<title>{html.escape(p['title'])}</title>
<style>{CSS}</style>
</head>
<body class="page-{p['slug']}">
<main>
{crumb}
{title_html}
{body}
</main>
<script>
async function copyPre(btn){{
  const text=btn.parentElement.querySelector('pre').textContent;
  const done=btn.parentElement.querySelector('.copy-done');
  try{{ await navigator.clipboard.writeText(text); }}
  catch(e){{ const ta=document.createElement('textarea'); ta.value=text; ta.style.position='fixed'; ta.style.opacity='0'; document.body.appendChild(ta); ta.select(); ta.setSelectionRange(0,text.length); try{{document.execCommand('copy');}}catch(_){{}} document.body.removeChild(ta); }}
  done.textContent='コピーしました'; btn.textContent='コピーしました ✓';
  setTimeout(()=>{{done.textContent='';btn.textContent='📋 コピーする';}},2500);
}}
</script>
</body>
</html>
"""

if __name__ == "__main__":
    for p in pages:
        path = os.path.join(ROOT, p["slug"] + ".html")
        open(path, "w", encoding="utf-8").write(page_html(p))
        print("wrote", p["slug"] + ".html")
