"""从母版视频按固定帧率重抽关键帧，并用平色背景（绿幕）直接抠像。

与 KeyFrame.py 的分工：
  KeyFrame.py      - 按画面变化阈值抽帧，适合"内容不知道多少帧"的素材
  VideoKeyFrame.py - 按目标帧率等分抽帧 + 平色抠像，适合"要均匀帧率、不能卡顿"的素材

用法:
  python VideoKeyFrame.py -i F:/Project/asset_product/xxx.mp4
  python VideoKeyFrame.py -i xxx.mp4 -f 12 -o assets/characters/deepseek/idle/no_bg

输出: <输出目录>/keyframe_XXXX_00-00-SS.mmm.png（序号 + 时-分-秒.毫秒，带 Alpha）
"""
from __future__ import annotations

import argparse
from pathlib import Path

import cv2
import numpy as np

ROOT = Path(__file__).resolve().parent.parent
DEFAULT_OUT = ROOT / "assets" / "characters" / "deepseek" / "idle" / "no_bg"


def parse_pair(text: str) -> tuple[float, float]:
    a, b = text.split(",")
    return float(a), float(b)


def parse_bg(text: str) -> np.ndarray:
    """接受 "B,G,R"（OpenCV 顺序）或 "#RRGGBB"。"""
    if text.startswith("#"):
        h = text.lstrip("#")
        r, g, b = int(h[0:2], 16), int(h[2:4], 16), int(h[4:6], 16)
        return np.array([b, g, r], np.float32)
    return np.array([float(x) for x in text.split(",")], np.float32)


def make_matte(frame: np.ndarray, bg: np.ndarray, t0: float, t1: float,
               alpha_cut: float, border: int) -> np.ndarray:
    px = frame.astype(np.float32)
    d = np.linalg.norm(px - bg, axis=2)
    a = np.clip((d - t0) / max(t1 - t0, 1e-6), 0.0, 1.0)
    a[a < alpha_cut] = 0.0
    if border > 0:  # 视频最外圈常有 1px 边缘复制，直接清掉
        a[:border, :] = 0.0
        a[-border:, :] = 0.0
        a[:, :border] = 0.0
        a[:, -border:] = 0.0
    # 去溢色：按透明度把背景渗到边缘的多余绿压掉（G 不超过 R/B 均值太多）
    b, g, r = px[..., 0], px[..., 1], px[..., 2]
    spill = np.maximum(0.0, g - 0.5 * (r + b))
    g = np.clip(g - spill * (1.0 - a), 0.0, 255.0)
    return np.dstack([b, g, r, a * 255.0]).astype(np.uint8)


def main() -> None:
    ap = argparse.ArgumentParser(description="等分重抽帧 + 平色抠像")
    ap.add_argument("-i", "--input", required=True, help="母版视频路径")
    ap.add_argument("-o", "--output", default=str(DEFAULT_OUT), help="输出目录")
    ap.add_argument("-f", "--fps", type=float, default=12.0, help="目标帧率（默认 12）")
    ap.add_argument("--bg", default="63.9,77.9,26.6", help="背景色，B,G,R（默认母版绿幕）")
    ap.add_argument("-t", "--threshold", default="10,38", help="色距 alpha 斜坡 T0,T1（默认 10,38）")
    ap.add_argument("--alpha-cut", type=float, default=0.06, help="低于此 alpha 判为背景（默认 0.06）")
    ap.add_argument("--border", type=int, default=2, help="清零的外圈像素数（默认 2）")
    args = ap.parse_args()

    out = Path(args.output)
    bg = parse_bg(args.bg)
    t0, t1 = parse_pair(args.threshold)

    cap = cv2.VideoCapture(str(args.input))
    if not cap.isOpened():
        raise SystemExit(f"打不开视频: {args.input}")
    fps = cap.get(cv2.CAP_PROP_FPS) or 60.0
    total = int(cap.get(cv2.CAP_PROP_FRAME_COUNT))
    duration = total / fps
    n_out = max(1, round(duration * args.fps))
    step = total / n_out  # 用总帧数等分，首尾正好差一步，循环闭合
    print(f"video {total} frames @ {fps:.2f}fps = {duration:.3f}s -> {n_out} frames @ {args.fps}fps")

    out.mkdir(parents=True, exist_ok=True)
    targets = {int(round(i * step)) for i in range(n_out)}
    idx = written = 0
    while True:
        ok, frame = cap.read()
        if not ok:
            break
        if idx in targets:
            ms = int(round(written / args.fps * 1000))
            name = f"keyframe_{written + 1:04d}_00-00-{ms // 1000:02d}.{ms % 1000:03d}.png"
            cv2.imwrite(str(out / name), make_matte(frame, bg, t0, t1, args.alpha_cut, args.border))
            written += 1
        idx += 1
    cap.release()
    print("written", written, "->", out)


if __name__ == "__main__":
    main()
