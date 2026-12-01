import os as _os
# リポジトリの位置(bin/kabu がある場所)をこのファイルから求める
_REPO = _os.path.dirname(_os.path.abspath(__file__))
while not _os.path.exists(_os.path.join(_REPO, "bin", "kabu")) and _os.path.dirname(_REPO) != _REPO:
    _REPO = _os.path.dirname(_REPO)
# 速報ショートのカバー(1080×1920) 2026-11-30
# 確定の型 = projects/PLAN-20261127-DRAMA/thumb_v3/make_v3.py の S()(黒い帯の型)と S_raised()(パターンBの比率に引き上げた版)。
# 決まり: production_rules.md 第5章・第5-2章4-2・第9章②、handoff_20261127.md 6.
# 写真は宮内庁(各 ledger.csv で照合済み)。切り抜き・拡大縮小のみ。皇族方以外は写っていない。
# 文字は黒い帯の中だけ(写真の上には小さな出典だけ)。お顔・頭の枠(書き出し後の座標)から30px以上離れているかと、
# 文字どうしの重なりを機械で検査し、1つでも重なれば書き出さずに止まる(make_v3.py の HEADS と check と同じ考え方)。
# 使い方: python3 make_cover.py 02   /   python3 make_cover.py 03   (引数なしは置き場所の案件)
import sys, os
sys.path.insert(0, _REPO + "/projects/PLAN-20261127-DRAMA/thumb_gptimage")
from compose import text, F, SANS, credit, fit
from PIL import Image, ImageDraw, ImageFont
import numpy as np

ROOT = _REPO + "/"
YEL = (255, 222, 0); WHITE = (255, 255, 255)   # 確定の型の配色(黒の帯・白・黄)。赤は使わない
MARGIN = 30
KAIKEN = ROOT + "research/SOKUHOU-20261130/raw/kaiken.txt"   # 宮内庁 会見全文(事実確認係が照合に使ったもの)

# ---- make_v3.py から流用: 文字の範囲を記録し、お顔・頭と文字どうしの重なりを検査する ----
BOXES = []
def T(im, xy, s, font, stroke=0, **kw):
    bb = text(im, xy, s, font, stroke=stroke, **kw)
    if bb: BOXES.append((s, (bb[0] - stroke, bb[1] - stroke, bb[2] + stroke, bb[3] + stroke)))
    return bb
def check(name, heads):
    bad = []
    for s, (a, b, c, d) in BOXES:
        for (x0, y0, x1, y1) in heads:
            if a < x1 + MARGIN and c > x0 - MARGIN and b < y1 + MARGIN and d > y0 - MARGIN: bad.append((s, (x0, y0, x1, y1)))
    for i in range(len(BOXES)):
        for j in range(i + 1, len(BOXES)):
            (s1, (a, b, c, d)), (s2, (e, f, g, h)) = BOXES[i], BOXES[j]
            if a < g and c > e and b < h and d > f: bad.append(("文字どうし", s1, s2))
    assert not bad, f"{name}: 重なり {bad} 文字の範囲={BOXES}"
    print(name, "お顔・頭への重なり: なし / 文字どうしの重なり: なし")
    BOXES.clear()

def photo(path, box, size):
    """make_v3.py の photo と同じ(切り出し→縦横比を保って拡大縮小→中央で切りそろえる)。
    あわせて、元写真の座標を書き出し後の座標に直す関数を返す(お顔の枠の登録用)。"""
    im = Image.open(path).convert("RGB").crop(box)
    W, H = size; s = max(W / im.width, H / im.height)
    im = im.resize((round(im.width * s), round(im.height * s)), Image.LANCZOS)
    l, t = (im.width - W) // 2, (im.height - H) // 2
    def to_out(hb, ox, oy):
        x0, y0, x1, y1 = hb
        return (round((x0 - box[0]) * s - l + ox), round((y0 - box[1]) * s - t + oy),
                round((x1 - box[0]) * s - l + ox), round((y1 - box[1]) * s - t + oy))
    return im.crop((l, t, l + W, t + H)).convert("RGBA"), to_out, s

def credit_box(im, xy, lines, size, anchor="rd"):
    """出典の小さな文字も文字の範囲として検査に入れる(お顔に掛からないことを確かめる)"""
    al = "right" if anchor[0] == "r" else ("center" if anchor[0] == "m" else "left")
    f = F(ROOT + "templates/fonts/NotoSansJP-Bold.ttf", size)
    if al == "center":   # compose.credit は左寄せか右寄せだけなので、中央そろえは同じ書式(太字・黒縁2px)で直接書く
        ImageDraw.Draw(im).multiline_text(xy, "\n".join(lines), font=f, fill=(235, 235, 235), anchor=anchor, align="center",
                                          stroke_width=2, stroke_fill=(0, 0, 0), spacing=3)
    else:
        credit(im, xy, lines, size, anchor=anchor)
    d = ImageDraw.Draw(Image.new("L", (1, 1)))
    bb = d.multiline_textbbox(xy, "\n".join(lines), font=f, anchor=anchor, spacing=3, stroke_width=2, align=al)
    BOXES.append(("出典:" + lines[0][:10], bb))

# ================= KB-20261130-02 定年制 「あと10年ぐらい」 =================
def cover_02():
    a = ROOT + "assets/KB-20261130-02/A001.jpg"   # 令和8年 お誕生日に際してのご近影(殿下お一方・ユリノキの前)
    QUOTE = "「あと10年ぐらい」"
    assert "あと10年ぐらい" in open(KAIKEN).read()   # 「」の中は宮内庁の会見全文の一字一句
    im = Image.new("RGBA", (1080, 1920), (0, 0, 0, 255))
    ph, to_out, sc = photo(a, (130, 250, 870, 1060), (1080, 1180))
    im.paste(ph, (0, 400))
    heads = [to_out((405, 325, 620, 570), 0, 400)]   # 殿下のお顔・頭(元写真の座標で登録)
    T(im, (540, 115), "61歳のお誕生日会見で語られた", fit("61歳のお誕生日会見で語られた", SANS, 96, 1020), fill=WHITE, shadow=False)
    T(im, (540, 285), QUOTE, fit(QUOTE, SANS, 150, 1050), fill=YEL, shadow=False)
    credit_box(im, (1064, 1566), ["写真:宮内庁 令和8年 秋篠宮皇嗣殿下お誕生日に際してのご近影",
                                  "「」:宮内庁 令和8年 お誕生日会見より"], 22)
    T(im, (540, 1752), "意味とは…", F(SANS, 190), fill=WHITE, shadow=False)
    return im, heads

# ================= KB-20261130-03 長女・眞子さんへの思い =================
def cover_03():
    a8 = ROOT + "assets/KB-20261130-03/A008.jpg"    # 令和8年 お誕生日に際してのご近影(赤坂御用地)。殿下の部分だけを切り抜く
    a12 = ROOT + "assets/KB-20261130-03/A012.jpg"   # 令和3年(2021年) 新年 秋篠宮ご一家(赤坂東邸)。長辺400px
    im = Image.new("RGBA", (1080, 1920), (0, 0, 0, 255))
    # 上: 殿下(妃殿下が入らないよう x<=545 で切る)
    p1, to1, s1 = photo(a8, (0, 108, 545, 465), (1080, 708))
    im.paste(p1, (0, 300))
    # 下: 眞子さんが写るご一家の写真。小さい写真なので拡大は約2.4倍までにとどめ、左右は黒で残す
    box12 = (42, 72, 358, 262); W12 = 720; H12 = round(W12 * (box12[3] - box12[1]) / (box12[2] - box12[0]))
    p2, to2, s2 = photo(a12, box12, (W12, H12))
    x12 = (1080 - W12) // 2; y12 = 1026
    im.paste(p2, (x12, y12))
    heads = [to1((200, 170, 440, 435), 0, 300),          # 殿下のお顔・頭
             to2((60, 88, 340, 140), x12, y12)]          # ご一家5方のお顔・頭(まとめて1つの枠)
    print("A012 の拡大率", round(s2, 2), "大きさ", W12, H12)
    T(im, (540, 98), "【秋篠宮さま】", F(SANS, 124), fill=YEL, shadow=False)
    T(im, (540, 232), "61歳のお誕生日会見で語られた", fit("61歳のお誕生日会見で語られた", SANS, 96, 1020), fill=WHITE, shadow=False)
    # 殿下のお顔が大きく写真の右下にも余白がないため、2枚の出典はまとめてご一家の写真のすぐ下(黒地)に置く
    credit_box(im, (540, y12 + H12 + 12), ["上:令和8年 秋篠宮皇嗣殿下お誕生日に際してのご近影(赤坂御用地にて)",
                                          "下:令和3年(2021年) 新年に際しての秋篠宮ご一家のご近影(赤坂東邸にて)",
                                          "写真:宮内庁"], 22, anchor="ma")
    T(im, (540, 1672), "長女・眞子さんへの", fit("長女・眞子さんへの", SANS, 140, 1040), fill=YEL, shadow=False)
    T(im, (540, 1818), "思いとは…", F(SANS, 136), fill=WHITE, shadow=False)
    return im, heads

def raised(im):
    """make_v3.py の S_raised と同じ: 中身を y=60〜1400 に縦横比そのままで収め、1400より下は空ける(パターンBの比率)"""
    im = im.convert("RGB"); a = np.asarray(im.convert("L"))
    rows = np.where(a.max(axis=1) > 30)[0]; top, bot = int(rows.min()), int(rows.max()) + 1
    part = im.crop((0, top, 1080, bot)); k = (1400 - 60) / (bot - top)
    part = part.resize((round(1080 * k), 1400 - 60), Image.LANCZOS)
    out = Image.new("RGB", (1080, 1920), (0, 0, 0)); out.paste(part, ((1080 - part.width) // 2, 60))
    return out, (top, k, (1080 - part.width) // 2)

def heads_overlay(im, heads, path):
    """登録したお顔・頭の枠(緑)と余白30px(黄)を重ねた確認用の画像(目視確認用)"""
    v = im.convert("RGB").copy(); d = ImageDraw.Draw(v)
    for (x0, y0, x1, y1) in heads:
        d.rectangle((x0, y0, x1, y1), outline=(0, 255, 0), width=4)
        d.rectangle((x0 - MARGIN, y0 - MARGIN, x1 + MARGIN, y1 + MARGIN), outline=(255, 255, 0), width=2)
    v.save(path)

if __name__ == "__main__":
    here = os.path.dirname(os.path.abspath(__file__))
    key = sys.argv[1] if len(sys.argv) > 1 else os.path.basename(os.path.dirname(here))[-2:]
    out = f"{ROOT}projects/KB-20261130-{key}/thumb/"; os.makedirs(out, exist_ok=True)
    im, heads = {"02": cover_02, "03": cover_03}[key]()
    check(f"KB-20261130-{key} short_cover_1", heads)
    im.convert("RGB").save(out + "short_cover_1.png"); print(out + "short_cover_1.png")
    heads_overlay(im, heads, out + "check_heads_1.jpg")
    r, (top, k, ox) = raised(im)
    r.save(out + "short_cover_2_raised.png"); print(out + "short_cover_2_raised.png")
    heads_overlay(r, [(round(x0 * k + ox), round((y0 - top) * k + 60), round(x1 * k + ox), round((y1 - top) * k + 60)) for x0, y0, x1, y1 in heads],
                  out + "check_heads_2_raised.jpg")
