"""把若干张「绿幕姿态图」整成与 idle 同规格的 1080x1080 帧序列。

用法：
    python assets/pose_to_frames.py -o assets/characters/deepseek/walk/no_bg \
        pose1.png pose2.png ... [-f 10]

做的事：
1. 平色绿幕抠像 + 去溢色（与 VideoKeyFrame.py 同参数）；
2. 全组用**同一个**缩放系数（角色高度中位数对齐 --target-h），保住姿态之间的起伏；
3. 逐帧对齐：头部（顶部 30% alpha 带）水平质心落到 --head-x，最低点落到 --feet-y。
   这样 idle / walk 互换时人物不会横跳或上下沉。
4. 输出文件名沿用 `<动作>/keyframe_%04d_00-00-<m:ss.mmm>.png`，时间戳 = i / fps。
"""

import argparse
import os
import sys

import cv2
import numpy as np

CANVAS = 1080


def load_rgba(path, bg, t0, t1, alpha_cut):
    img = cv2.imread(path, cv2.IMREAD_UNCHANGED)
    if img is None:
        sys.exit("读不到 %s" % path)
    if img.shape[2] == 4:
        return img[:, :, :3].astype(np.float32), img[:, :, 3].astype(np.float32) / 255.0
    bgr = img[:, :, :3].astype(np.float32)
    d = np.linalg.norm(bgr - bg, axis=2)
    a = np.clip((d - t0) / (t1 - t0), 0.0, 1.0)
    a[a < alpha_cut] = 0.0
    spill = np.maximum(0.0, bgr[:, :, 1] - 0.5 * (bgr[:, :, 0] + bgr[:, :, 2]))
    bgr[:, :, 1] -= spill * (1.0 - a)
    a[:2, :] = 0
    a[-2:, :] = 0
    a[:, :2] = 0
    a[:, -2:] = 0
    return bgr, a


def parse_bg(text):
    if text.startswith("#"):
        h = text.lstrip("#")
        r, g, b = (int(h[i:i + 2], 16) for i in (0, 2, 4))
        return np.array([b, g, r], np.float32)  # BGR
    vals = [float(v) for v in text.split(",")]
    if len(vals) != 3:
        sys.exit("--bg 需要 'B,G,R' 或 '#RRGGBB'")
    return np.array(vals, np.float32)


def head_width(alpha):
    """顶部 30% 前景带内、前景列的跨度。头/发饰的尺寸与腿部姿势无关，适合当缩放基准。"""
    mask = alpha > 0.5
    ys = np.nonzero(mask)[0]
    if not len(ys):
        return 0.0
    y0, y1 = int(ys.min()), int(ys.max())
    band = mask[y0:y0 + max(2, int(0.30 * (y1 - y0)))]
    cols = np.nonzero(band.any(axis=0))[0]
    return float(cols.max() - cols.min()) if len(cols) else 0.0


def body_axis(alpha):
    """躯干主轴长度（PCA 主方向上的跨度）。前倾、后仰、蜷腿都不会改变它，
    比"整体高度"和"头部宽度"都稳，适合给倾斜姿态做缩放基准。"""
    ys, xs = np.nonzero(alpha > 0.5)
    if len(xs) < 10:
        return 0.0
    pts = np.column_stack([xs, ys]).astype(np.float32)
    mean, eigvec = cv2.PCACompute(pts, mean=None, maxComponents=2)
    proj = (pts - mean) @ eigvec[0]
    lo, hi = np.percentile(proj, 1.0), np.percentile(proj, 99.0)
    return float(hi - lo)


def main():
    ap = argparse.ArgumentParser(description="姿态图 -> 与 idle 同规格的帧序列")
    ap.add_argument("images", nargs="+", help="按播放顺序排列的姿态图")
    ap.add_argument("-o", "--output", required=True, help="输出目录")
    ap.add_argument("-f", "--fps", type=float, default=10.0, help="帧率（默认 10）")
    ap.add_argument("--target-h", type=float, default=725.0, help="角色高度目标（默认 725）")
    ap.add_argument("--feet-y", type=int, default=895, help="脚底线 y（默认 895）")
    ap.add_argument("--head-x", type=float, default=564.0, help="头部质心 x（默认 564）")
    ap.add_argument("--bg", default="63.9,77.9,26.6", help="背景色 B,G,R（默认绿幕）")
    ap.add_argument("-t", "--threshold", default="10,38", help="alpha 起止色距（默认 10,38）")
    ap.add_argument("--alpha-cut", type=float, default=0.06, help="低于此 alpha 判为背景（默认 0.06）")
    ap.add_argument("--ref", default="", help="基准帧（如 idle 或 walk 的首帧）；给了它就按头部宽度对齐")
    ap.add_argument("--normalize", choices=["head", "height", "axis"], default="head",
                    help="缩放基准：head=头部宽度（有 --ref 时，默认），"
                         "axis=躯干主轴长度（倾斜姿态用它，最稳），height=整体高度（无 --ref 时使用）")
    ap.add_argument("--scale-mul", type=float, default=1.0,
                    help="在算出的缩放上再乘一个系数，用于微调整组大小（默认 1.0，如 1.05 = 放大 5%）")
    args = ap.parse_args()

    t0, t1 = (float(v) for v in args.threshold.split(","))
    bg = parse_bg(args.bg)

    items = []
    for p in args.images:
        bgr, a = load_rgba(p, bg, t0, t1, args.alpha_cut)
        ys = np.nonzero(a > 0.5)[0]
        if not len(ys):
            sys.exit("抠不出前景：%s" % p)
        items.append((bgr, a, int(ys.max() - ys.min()), head_width(a)))

    if args.normalize == "axis" and args.ref:
        rb, ra = load_rgba(args.ref, bg, t0, t1, args.alpha_cut)
        ref_axis = body_axis(ra)
        if ref_axis <= 0:
            sys.exit("基准帧抠不出前景：%s" % args.ref)
        group_axis = float(np.median([body_axis(a) for _, a, _, _ in items]))
        if group_axis <= 0:
            sys.exit("这组姿态图抠不出前景，改回 --normalize height")
        scale = ref_axis / group_axis
        print("normalize=axis ref_axis=%.1f group_axis=%.1f scale=%.4f" % (ref_axis, group_axis, scale))
    elif args.normalize == "head" and args.ref:
        rb, ra = load_rgba(args.ref, bg, t0, t1, args.alpha_cut)
        ref_head = head_width(ra)
        if ref_head <= 0:
            sys.exit("基准帧抠不出头部：%s" % args.ref)
        group_head = float(np.median([hw for _, _, _, hw in items]))
        if group_head <= 0:
            sys.exit("这组姿态图抠不出头部，改回 --normalize height")
        scale = ref_head / group_head
        print("normalize=head ref_head=%.1f group_head=%.1f scale=%.4f" % (ref_head, group_head, scale))
    else:
        scale = args.target_h / float(np.median([h for _, _, h, _ in items]))
        print("normalize=height scale=%.4f heights=%s" % (scale, [h for _, _, h, _ in items]))
    print("heights=%s head_widths=%s" % ([h for _, _, h, _ in items], [round(hw, 1) for _, _, _, hw in items]))
    if abs(args.scale_mul - 1.0) > 1e-9:
        print("scale_mul=%.4f  ->  effective scale=%.4f" % (args.scale_mul, scale * args.scale_mul))
        scale *= args.scale_mul

    os.makedirs(args.output, exist_ok=True)
    for f in os.listdir(args.output):
        if f.endswith(".png"):
            os.remove(os.path.join(args.output, f))

    for i, (bgr, a, _h, _hw) in enumerate(items):
        rgba = np.dstack([bgr, a * 255.0])
        nw, nh = int(round(rgba.shape[1] * scale)), int(round(rgba.shape[0] * scale))
        big = cv2.resize(rgba, (nw, nh), interpolation=cv2.INTER_AREA)
        chan = np.clip(big[:, :, 3], 0, 255)
        mask = (chan > 127).astype(np.uint8)
        n, labels, stats, _ = cv2.connectedComponentsWithStats(mask, 8)
        if n > 1:  # 丢掉重采样振铃造成的游离像素
            keep = 1 + int(np.argmax(stats[1:, cv2.CC_STAT_AREA]))
            mask = (labels == keep).astype(np.uint8)
        big[:, :, 3] = np.where(mask > 0, np.maximum(chan, 200), 0)

        ys = np.nonzero(mask)[0]
        y0, y1 = int(ys.min()), int(ys.max())
        band = mask[y0:y0 + max(2, int(0.30 * (y1 - y0)))]
        cols = np.nonzero(band.any(axis=0))[0]
        head_cx = float(cols.mean()) if len(cols) else 0.5 * nw

        dx = int(round(args.head_x - head_cx))
        dy = int(round(args.feet_y - y1))
        out = np.zeros((CANVAS, CANVAS, 4), np.uint8)
        sx0, sy0 = max(0, -dx), max(0, -dy)
        ex0, ey0 = min(nw, CANVAS - dx), min(nh, CANVAS - dy)
        out[dy + sy0:dy + ey0, dx + sx0:dx + ex0] = big[sy0:ey0, sx0:ex0]

        ms = int(round(i * 1000.0 / args.fps))
        name = "keyframe_%04d_00-00-%02d.%03d.png" % (i + 1, ms // 1000, ms % 1000)
        cv2.imwrite(os.path.join(args.output, name), out)

    print("写出 %d 帧 -> %s" % (len(items), args.output))


if __name__ == "__main__":
    main()
