"""皇室素材ライブラリ(外付けHDD)から素材を探して取り出す(荒木さん了承 2026-12-01)

- 探す: 人物・行事・場所・年代・キーワード(ライブラリの台帳 library.db の印 tags と、題名・説明の文字)
- 優先: 横幅1920px以上の高画質を先に並べる
- 権利: 出典の記録でライセンスがはっきりしたものだけ(CC0・パブリックドメイン・CC BY・CC BY-SA・
  「学習教材用として利用許諾済み」= 荒木さん報告 2026-11-28、使用指示 2026-12-01)。NC・ND・不明は選ばない
- 選ばない: 小室圭さんの印がある素材(決まり)、文書(Wikipedia の本文)
- 渡し方: ファイルを assets/<制作番号>/L001.jpg のように写し、projects/<制作番号>/ledger.csv に
  台帳と同じ列(+ライセンス・クレジット表記)で1行ずつ足す。人物は出典記録の文字で付けた印なので、
  確認方法は「出典記録の説明(要目視)」とし、当てっこ係の目視確認を経てから使う(第3章)
- HDD が無いとき: 止まらずに「HDD未接続」と知らせて終わる(終了コード0)

使い方:
  python -m pipeline.sozai_library --project KB-… --person 天皇陛下 --event 即位 --n 3
  python -m pipeline.sozai_library --list --person 愛子さま --kind image      (取り出さずに候補を見るだけ)
  python -m pipeline.sozai_library --where                                     (ライブラリの場所を表示)
"""
from __future__ import annotations

import argparse
import csv
import datetime as dt
import glob
import json
import os
import re
import shutil
import sqlite3
import sys
import tempfile
from pathlib import Path

from .common import ROOT

LIB_NAME = "皇室素材ライブラリ"
LICENSE_OK = re.compile(r"(CC[ -]?BY(-SA)?[ -]?\d|CC0|Public domain|パブリックドメイン|学習教材用として利用許諾済み)", re.I)
LICENSE_NG = re.compile(r"(?i)\b(NC|ND)\b|非営利|改変禁止")
EXCLUDE_PEOPLE = {"小室圭さん"}
LEDGER_COLS = ["番号", "ファイル名", "取得元URL", "掲載サイト名", "取得日", "写っている人物", "撮影日・場所・行事",
               "確認したキャプション", "確認方法", "使用する場面", "素材種別", "長辺px", "ライセンス", "クレジット表記"]
CONF = ROOT / "config" / "sozai_library.json"   # 前回見つけたライブラリの目印(同じHDDか見分ける)


class NotConnected(Exception):
    pass


def _lib_id(root: Path) -> str | None:
    for marker, key in (("90_管理/library.json", "library_id"), ("00_管理データ/library_id.json", "library_id")):
        p = root / marker
        if p.is_file():
            try:
                return json.loads(p.read_text(encoding="utf-8")).get(key) or "?"
            except Exception:
                return "?"
    return None


def locate() -> Path:
    """ライブラリの場所を探す。ドライブ文字が変わっても、目印ファイルで同じHDDを見分ける"""
    cands = []
    if os.environ.get("KABU_SOZAI_LIBRARY"):
        cands.append(Path(os.environ["KABU_SOZAI_LIBRARY"]))
    cands += [Path(p) for p in sorted(glob.glob(f"/mnt/*/{LIB_NAME}"))]
    want = json.loads(CONF.read_text(encoding="utf-8")).get("library_id") if CONF.is_file() else None
    found = [(c, _lib_id(c)) for c in cands if c.is_dir() and _lib_id(c)]
    if not found:
        raise NotConnected("HDD未接続: 外付けHDDの「皇室素材ライブラリ」が見つかりません。HDDをつないでから、もう一度実行してください。")
    for c, lid in found:
        if want and lid == want:
            return c
    c, lid = found[0]
    CONF.parent.mkdir(parents=True, exist_ok=True)
    CONF.write_text(json.dumps({"library_id": lid, "last_path": str(c), "at": dt.datetime.now().isoformat(timespec="seconds")},
                               ensure_ascii=False, indent=1), encoding="utf-8")
    return c


def _db_path(root: Path) -> Path:
    for p in (root / "90_管理" / "library.db", root / "00_管理データ" / "データベース" / "materials.sqlite3"):
        if p.is_file():
            return p
    raise NotConnected(f"台帳(library.db)が見つかりません: {root}")


def open_db(root: Path) -> sqlite3.Connection:
    """外付けHDDの台帳は収集中に書き換わることがあるので、写しを読む(元は変えない)"""
    tmp = Path(tempfile.gettempdir()) / "kabu_sozai_library.db"
    shutil.copy2(_db_path(root), tmp)
    con = sqlite3.connect(tmp)
    con.row_factory = sqlite3.Row
    return con


def _tags(con, iid) -> dict[str, list[str]]:
    out: dict[str, list[str]] = {}
    try:
        for t, v in con.execute("SELECT type, value FROM tags WHERE item_id=?", (iid,)):
            out.setdefault(t, []).append(v)
    except sqlite3.OperationalError:
        pass  # 印の表がまだ無いライブラリ
    return out


def search(con, person=None, event=None, place=None, decade=None, keyword=None, kind=None, limit=20):
    where, args = ["kind IN ('image','video')"], []
    if kind:
        where.append("kind=?"); args.append(kind)
    has_tags = con.execute("SELECT 1 FROM sqlite_master WHERE name='tags'").fetchone() is not None
    for t, v in (("人物", person), ("行事", event), ("場所", place), ("年代", decade)):
        if not v:
            continue
        if has_tags:
            where.append("id IN (SELECT item_id FROM tags WHERE type=? AND value=?)"); args += [t, v]
        else:
            where.append("(title LIKE ? OR description LIKE ? OR query LIKE ?)"); args += [f"%{v}%"] * 3
    for w in (keyword or "").split():
        where.append("(title LIKE ? OR description LIKE ? OR query LIKE ?)"); args += [f"%{w}%"] * 3
    rows = con.execute(f"SELECT * FROM items WHERE {' AND '.join(where)}", args).fetchall()
    ok = []
    for r in rows:
        lic = r["license"] or ""
        if not LICENSE_OK.search(lic) or LICENSE_NG.search(lic):
            continue                                   # ライセンスが不明・NC・ND は選ばない
        tg = _tags(con, r["id"])
        if EXCLUDE_PEOPLE & set(tg.get("人物", [])):
            continue                                   # 小室圭さんの写真は使わない
        ok.append((r, tg))
    # 横幅1920px以上を先に、次に画素の多い順
    ok.sort(key=lambda x: (-(1 if (x[0]["width"] or 0) >= 1920 else 0), -((x[0]["width"] or 0) * (x[0]["height"] or 0))))
    return ok[:limit]


def _event_text(r, tg) -> str:
    parts = tg.get("年", []) + tg.get("場所", []) + tg.get("行事", [])
    return " / ".join(parts + [r["title"] or ""])


def take(root: Path, con, project: str, picks, scene: str = "") -> list[dict]:
    """選んだ素材を案件の assets に写し、ledger.csv に足す"""
    adir = ROOT / "assets" / project
    adir.mkdir(parents=True, exist_ok=True)
    pdir = ROOT / "projects" / project
    pdir.mkdir(parents=True, exist_ok=True)
    ledger = pdir / "ledger.csv"
    rows = list(csv.DictReader(open(ledger, encoding="utf-8"))) if ledger.exists() else []
    cols = list(rows[0].keys()) if rows else []
    cols += [c for c in LEDGER_COLS if c not in cols]
    seen = {r.get("取得元URL") for r in rows}
    n_l = sum(1 for r in rows if re.fullmatch(r"L\d{3}", r.get("番号", "")))
    added = []
    for r, tg in picks:
        src = r["page_url"] or r["file_url"]
        if src in seen:
            continue
        rel = (r["extra_rel_path"] if (r["kind"] == "video" and r["extra_rel_path"]) else r["rel_path"]) or ""
        f = root / rel.replace("\\", "/")
        if not f.is_file():
            print(f"  見送り: ファイルが見つかりません {rel}")
            continue
        n_l += 1
        no = f"L{n_l:03d}"
        dst = adir / f"{no}{f.suffix.lower()}"
        shutil.copy2(f, dst)
        row = {"番号": no, "ファイル名": f"assets/{project}/{dst.name}", "取得元URL": src,
               "掲載サイト名": {"commons": "Wikimedia Commons"}.get(r["source"], r["artist"] or r["source"]),
               "取得日": (r["added_at"] or "")[:10] or dt.date.today().isoformat(),
               "写っている人物": "・".join(tg.get("人物", [])),
               "撮影日・場所・行事": _event_text(r, tg),
               "確認したキャプション": f"[皇室素材ライブラリ #{r['id']}] {' '.join((r['description'] or r['title'] or '').split())[:300]}",
               "確認方法": "出典記録の説明(要目視)",
               "使用する場面": scene, "素材種別": "映像" if r["kind"] == "video" else "写真",
               "長辺px": max(r["width"] or 0, r["height"] or 0),
               "ライセンス": r["license"] or "", "クレジット表記": r["credit"] or ""}
        rows.append(row); added.append(row); seen.add(src)
    with open(ledger, "w", encoding="utf-8", newline="") as fh:
        w = csv.DictWriter(fh, fieldnames=cols)
        w.writeheader()
        for x in rows:
            w.writerow({k: x.get(k, "") for k in cols})
    return added


def main(argv=None):
    ap = argparse.ArgumentParser(description="皇室素材ライブラリから素材を探して取り出す")
    ap.add_argument("--project", help="制作番号(取り出すとき必須)")
    ap.add_argument("--person"); ap.add_argument("--event"); ap.add_argument("--place"); ap.add_argument("--decade")
    ap.add_argument("--keyword"); ap.add_argument("--kind", choices=["image", "video"])
    ap.add_argument("--n", type=int, default=5, help="取り出す件数")
    ap.add_argument("--scene", default="", help="台帳の「使用する場面」")
    ap.add_argument("--list", action="store_true", help="取り出さずに候補だけ表示")
    ap.add_argument("--where", action="store_true", help="ライブラリの場所を表示")
    a = ap.parse_args(argv)
    try:
        root = locate()
        con = open_db(root)
    except NotConnected as e:
        print(e)
        return 0
    if a.where:
        print(f"ライブラリ: {root}(目印 {_lib_id(root)})"); return 0
    picks = search(con, a.person, a.event, a.place, a.decade, a.keyword, a.kind, limit=max(a.n, 20) if a.list else a.n)
    if not picks:
        print("条件に合う素材がライブラリにありません(ライセンスが不明なもの・小室圭さんの写真は除いています)。")
        return 0
    if a.list or not a.project:
        for r, tg in picks:
            print(f"#{r['id']} {r['kind']} {r['width']}x{r['height']} {r['license']} | {r['title'][:60]} | "
                  f"人物:{'・'.join(tg.get('人物', [])) or '-'} 行事:{'・'.join(tg.get('行事', [])) or '-'}")
        return 0
    added = take(root, con, a.project, picks, a.scene)
    for x in added:
        print(f"{x['番号']} {x['ファイル名']} | {x['写っている人物'] or '-'} | {x['クレジット表記']}")
    print(f"台帳に {len(added)} 件を足しました → projects/{a.project}/ledger.csv(人物は要目視)")
    return 0


if __name__ == "__main__":
    sys.exit(main())
