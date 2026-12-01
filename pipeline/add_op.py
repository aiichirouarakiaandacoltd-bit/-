"""動画の冒頭に OP 素材を付ける(荒木さん指示 2026-12-01「今後は動画の冒頭に OP 素材を使用」)

- OP 素材: assets/op/op_16x9.mp4(1920×1080・約2秒・音あり。荒木さん提供のチャンネルの素材)
- 横型: そのまま本編の前につなぐ。縦型: OP を横幅いっぱいに置き、上下は OP の背景と同じ紺色で埋める
- 本編(検査に合格した output/<番号>_<種類>_internal.mp4)は変えずに、OP 付きの完成版
  output/<番号>_<種類>_final.mp4 を作る。納品はこの完成版を使う
使い方: python -m pipeline.add_op --project KB-… --kind 横型
"""
from __future__ import annotations

import argparse
import json
import subprocess
import sys
from pathlib import Path

from .common import ROOT

OP = ROOT / "assets" / "op" / "op_16x9.mp4"


def probe(p: Path) -> dict:
    r = subprocess.run(["ffprobe", "-v", "error", "-show_streams", "-show_format", "-of", "json", str(p)],
                       capture_output=True, text=True)
    return json.loads(r.stdout or "{}")


def bg_color() -> str:
    """OP の左上の色(紺)を取り、縦型の余白の色にする"""
    r = subprocess.run(["ffmpeg", "-v", "error", "-i", str(OP), "-vf", "crop=8:8:4:4,scale=1:1", "-frames:v", "1",
                        "-f", "rawvideo", "-pix_fmt", "rgb24", "-"], capture_output=True)
    b = r.stdout[:3]
    return "0x%02x%02x%02x" % tuple(b) if len(b) == 3 else "0x1e2147"


def add_op(project: str, kind: str) -> Path:
    out_dir = ROOT / "projects" / project / "output"
    body = out_dir / f"{project}_{kind}_internal.mp4"
    final = out_dir / f"{project}_{kind}_final.mp4"
    if not OP.is_file():
        sys.exit(f"OP 素材がありません: {OP}")
    if not body.is_file():
        sys.exit(f"本編がありません(先に書き出しと検査): {body}")
    v = next(s for s in probe(body)["streams"] if s["codec_type"] == "video")
    W, H = int(v["width"]), int(v["height"])
    if W >= H:
        opv = f"[0:v]scale={W}:{H}:force_original_aspect_ratio=decrease,pad={W}:{H}:(ow-iw)/2:(oh-ih)/2:color=black"
    else:
        opv = f"[0:v]scale={W}:-2,pad={W}:{H}:(ow-iw)/2:(oh-ih)/2:color={bg_color()}"
    fc = (f"{opv},fps=30,setsar=1,format=yuv420p[ov];"
          f"[0:a]aresample=48000,aformat=channel_layouts=stereo[oa];"
          f"[1:v]fps=30,setsar=1,format=yuv420p[bv];"
          f"[1:a]aresample=48000,aformat=channel_layouts=stereo[ba];"
          f"[ov][oa][bv][ba]concat=n=2:v=1:a=1[v][a]")
    cmd = ["ffmpeg", "-v", "error", "-y", "-i", str(OP), "-i", str(body), "-filter_complex", fc,
           "-map", "[v]", "-map", "[a]", "-c:v", "libx264", "-preset", "medium", "-crf", "18",
           "-c:a", "aac", "-b:a", "192k", "-movflags", "+faststart", str(final)]
    r = subprocess.run(cmd, capture_output=True, text=True)
    if r.returncode:
        sys.exit(r.stderr[-2000:])
    d_op = float(probe(OP)["format"]["duration"]); d_b = float(probe(body)["format"]["duration"])
    d_f = float(probe(final)["format"]["duration"])
    print(f"OP 付きの完成版: {final}(OP {d_op:.2f}秒 + 本編 {d_b:.2f}秒 = {d_f:.2f}秒)")
    return final


if __name__ == "__main__":
    ap = argparse.ArgumentParser()
    ap.add_argument("--project", required=True)
    ap.add_argument("--kind", default="縦型", choices=["縦型", "横型"])
    a = ap.parse_args()
    add_op(a.project, a.kind)
