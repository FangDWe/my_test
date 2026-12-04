"""把一组 RGBA 帧的整体色调对齐到参考帧（按"蓝色系像素"的 H/S/V 均值匹配）。

用途：视频生成的帧常比原始立绘偏灰、偏暗几个百分点，逐帧校正后动画才不会
和待机/走路"不是一个颜色"。

用法：
    python assets/match_color.py -o <输出目录> --ref <参考帧或目录> <待校正帧...>

参数：
    --ref      参考帧（PNG，可给多个，取平均）。一般用同角色"已验收"的动作首帧。
    --mode     匹配方式：hsv（默认，调 H 偏移 + S/V 增益）| lab（调 a/b 偏移）
    -q         输出质量（无损 PNG 不涉及）
    --dry-run  只打印统计，不写文件
"""
import argparse
from pathlib import Path

import cv2
import numpy as np

# 蓝色系像素的判定：头发/裙子都落在这个范围
HUE_LO, HUE_HI, SAT_MIN = 95, 140, 40


def _blue_mask(hsv):
    h, s = hsv[..., 0], hsv[..., 1]
    return (h > HUE_LO) & (h < HUE_HI) & (s > SAT_MIN)


def _frame_hsv_stats(path: Path):
    img = cv2.imread(str(path), cv2.IMREAD_UNCHANGED)
    if img is None or img.shape[2] < 4:
        raise SystemExit(f"读不到或不是 RGBA：{path}")
    alpha = img[..., 3] > 200
    hsv = cv2.cvtColor(img[..., :3], cv2.COLOR_BGR2HSV).astype(np.float32)
    m = alpha & _blue_mask(hsv)
    if m.sum() < 500:
        raise SystemExit(f"{path.name} 的蓝色像素太少（{m.sum()}），无法统计")
    return hsv[m].mean(axis=0), int(m.sum())


def _target_stats(refs):
    acc = []
    for p in refs:
        st, n = _frame_hsv_stats(p)
        acc.append((st, n))
    st = np.average([a[0] for a in acc], axis=0, weights=[a[1] for a in acc])
    return st


def main():
    ap = argparse.ArgumentParser(description="按参考帧匹配整组帧的色调")
    ap.add_argument("frames", nargs="+", help="待校正的 PNG 帧")
    ap.add_argument("-o", "--output", required=True, help="输出目录")
    ap.add_argument("--ref", nargs="+", required=True, help="参考帧（1 张或多张）")
    ap.add_argument("--mode", choices=["hsv", "lab"], default="hsv")
    ap.add_argument("--per-frame", action="store_true",
                    help="逐帧各自匹配到目标（整组颜色更统一；默认是整组用同一组增益）")
    ap.add_argument("--dry-run", action="store_true")
    a = ap.parse_args()

    refs = []
    for r in a.ref:
        p = Path(r)
        refs.extend(sorted(p.glob("*.png"))[:1] if p.is_dir() else [p])
    target = _target_stats(refs)
    print(f"参考 H={target[0]:.1f} S={target[1]:.1f} V={target[2]:.1f}（{len(refs)} 张）")

    frames = [Path(f) for f in a.frames]
    stats = [_frame_hsv_stats(f)[0] for f in frames]
    cur = np.mean(stats, axis=0)
    d_h = target[0] - cur[0]
    k_s = target[1] / max(cur[1], 1e-6)
    k_v = target[2] / max(cur[2], 1e-6)
    print(f"当前 H={cur[0]:.1f} S={cur[1]:.1f} V={cur[2]:.1f}"
          f" → dH={d_h:+.2f}  kS={k_s:.4f}  kV={k_v:.4f}")
    if a.per_frame:
        deltas = [(target[0] - s[0], target[1] / max(s[1], 1e-6), target[2] / max(s[2], 1e-6))
                  for s in stats]
        print("逐帧：dH=%.2f…%.2f  kS=%.3f…%.3f  kV=%.3f…%.3f" % (
            min(d[0] for d in deltas), max(d[0] for d in deltas),
            min(d[1] for d in deltas), max(d[1] for d in deltas),
            min(d[2] for d in deltas), max(d[2] for d in deltas)))
    else:
        deltas = [(d_h, k_s, k_v)] * len(frames)
    if a.dry_run:
        return

    out = Path(a.output)
    out.mkdir(parents=True, exist_ok=True)
    for f, (fd_h, fk_s, fk_v) in zip(frames, deltas):
        img = cv2.imread(str(f), cv2.IMREAD_UNCHANGED)
        alpha = img[..., 3:4].astype(np.float32) / 255.0
        hsv = cv2.cvtColor(img[..., :3], cv2.COLOR_BGR2HSV).astype(np.float32)
        hsv[..., 0] = (hsv[..., 0] + fd_h) % 180.0
        hsv[..., 1] = np.clip(hsv[..., 1] * fk_s, 0, 255)
        hsv[..., 2] = np.clip(hsv[..., 2] * fk_v, 0, 255)
        # cv2 的浮点 HSV 期望 H∈[0,360)、S/V∈[0,1]，这里仍是 8bit 量程，必须先转回 uint8
        bgr = cv2.cvtColor(np.clip(hsv, 0, 255).astype(np.uint8), cv2.COLOR_HSV2BGR)
        # 只改不透明区域，透明区保持原样以免出现描边色晕
        out_bgr = img[..., :3] * (1.0 - alpha) + bgr * alpha
        res = np.dstack([out_bgr.clip(0, 255).astype(np.uint8), img[..., 3]])
        cv2.imwrite(str(out / f.name), res)
    print(f"写出 {len(frames)} 帧 → {out}")


if __name__ == "__main__":
    main()
