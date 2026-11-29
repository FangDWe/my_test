#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
KeyFrame.py - 从视频中提取关键帧

用法:
    python KeyFrame.py videoname [输出文件夹]
    python KeyFrame.py videoname -o 输出文件夹

示例:
    python KeyFrame.py demo.mp4
    python KeyFrame.py demo            # 自动补全扩展名
    python KeyFrame.py "D:/videos/演示.mp4"
    python KeyFrame.py demo.mp4 "D:/frames/demo"
    python KeyFrame.py demo.mp4 -o "D:/frames/demo"

输出:
    未指定输出文件夹时，在视频所在目录下创建与视频同名的文件夹，例如:
        D:/videos/演示.mp4  ->  D:/videos/演示/keyframe_0001_00-00-00.000.jpg
    指定输出文件夹时，直接保存到该文件夹。

依赖（需要自行安装）:
    pip install opencv-python numpy

    如果使用 Python 3.7，请安装兼容版本:
    pip install "opencv-python==4.6.0.66" "numpy==1.21.6"
"""

import argparse
import math
import os
import shutil
import sys
import tempfile
import time
from pathlib import Path

cv2 = None
np = None

# 未写扩展名时，依次尝试这些常见视频扩展名
VIDEO_SUFFIXES = (
    ".mp4", ".avi", ".mov", ".mkv", ".wmv",
    ".flv", ".webm", ".m4v", ".mpg", ".mpeg", ".ts",
)


def load_dependencies():
    """延迟导入依赖，保证 --help 在未安装依赖时也能使用。"""
    global cv2, np
    try:
        import cv2 as _cv2
        import numpy as _np
    except ImportError:
        sys.stderr.write(
            "\n缺少依赖，请先安装：\n"
            "    pip install opencv-python numpy\n\n"
            "如果使用 Python 3.7，请安装兼容版本：\n"
            "    pip install \"opencv-python==4.6.0.66\" \"numpy==1.21.6\"\n"
        )
        sys.exit(2)
    cv2 = _cv2
    np = _np


def parse_args():
    parser = argparse.ArgumentParser(
        prog="KeyFrame.py",
        description="读取视频并提取关键帧。默认保存在视频同目录下的同名文件夹，也可指定输出文件夹。",
        formatter_class=argparse.RawDescriptionHelpFormatter,
        epilog=(
            "示例:\n"
            "  python KeyFrame.py demo.mp4\n"
            "  python KeyFrame.py demo\n"
            "  python KeyFrame.py demo.mp4 D:/frames/demo\n"
            "  python KeyFrame.py demo.mp4 -o D:/frames/demo\n"
            "  python KeyFrame.py demo.mp4 -t 0.30 -i 0.4 -o frames\n"
        ),
    )
    parser.add_argument("video", help="视频文件路径（可省略扩展名）")
    parser.add_argument(
        "output", nargs="?", default=None, metavar="OUTPUT_DIR",
        help="可选：关键帧输出文件夹；省略时使用视频同目录下的同名文件夹",
    )
    parser.add_argument(
        "-o", "--output-dir", dest="output_opt", default=None, metavar="DIR",
        help="关键帧输出文件夹（与位置参数二选一，优先使用本参数）",
    )
    parser.add_argument(
        "-t", "--threshold", type=float, default=0.35,
        help="关键帧判定阈值，范围 0~1，越小提取越多（默认: 0.35）",
    )
    parser.add_argument(
        "-i", "--min-interval", type=float, default=0.5,
        help="相邻关键帧的最小时间间隔，单位秒（默认: 0.5）",
    )
    parser.add_argument(
        "-f", "--format", choices=("jpg", "png"), default="jpg",
        help="输出图片格式（默认: jpg）",
    )
    parser.add_argument(
        "-q", "--quality", type=int, default=95,
        help="JPG 输出质量 1~100（默认: 95）",
    )
    parser.add_argument(
        "--analyze-width", type=int, default=320,
        help="分析时缩放到的最大宽度，越小越快（默认: 320）",
    )
    parser.add_argument(
        "--force", action="store_true",
        help="输出文件夹已有本脚本生成的关键帧时，先删除旧关键帧再继续",
    )
    parser.add_argument(
        "-v", "--verbose", action="store_true",
        help="输出每个关键帧的时间点和得分",
    )
    args = parser.parse_args()

    if not (0.0 < args.threshold <= 1.0):
        parser.error("--threshold 必须在 (0, 1] 范围内")
    if args.min_interval < 0:
        parser.error("--min-interval 不能为负数")
    if not (1 <= args.quality <= 100):
        parser.error("--quality 必须在 1~100 范围内")
    if args.analyze_width < 64:
        parser.error("--analyze-width 不能小于 64")
    return args


def resolve_video(name):
    """把命令行参数解析为实际存在的视频文件，未写扩展名时自动尝试补全。"""
    path = Path(name).expanduser()
    if path.is_file():
        return path

    if not path.suffix:
        for suffix in VIDEO_SUFFIXES:
            candidate = Path(str(path) + suffix)
            if candidate.is_file():
                return candidate
        # Windows 下扩展名大小写不敏感，再按忽略大小写查找一次
        if path.parent.is_dir():
            lowered = path.name.lower()
            for item in path.parent.iterdir():
                if item.is_file() and item.stem.lower() == lowered:
                    return item
    return None


def open_capture(video_path):
    """
    打开视频。Windows 下 OpenCV 对非 ASCII 路径支持不佳，
    直接打开失败时复制到临时 ASCII 路径再打开。
    返回 (capture, 临时目录或 None)。
    """
    cap = cv2.VideoCapture(str(video_path))
    if cap.isOpened():
        return cap, None
    cap.release()

    if os.name != "nt":
        return None, None

    temp_dir = tempfile.mkdtemp(prefix="keyframe_")
    temp_path = os.path.join(temp_dir, "input" + video_path.suffix.lower())
    try:
        shutil.copyfile(str(video_path), temp_path)
    except OSError:
        shutil.rmtree(temp_dir, ignore_errors=True)
        return None, None

    cap = cv2.VideoCapture(temp_path)
    if cap.isOpened():
        return cap, temp_dir

    cap.release()
    shutil.rmtree(temp_dir, ignore_errors=True)
    return None, None


def make_signature(frame, analyze_width):
    """计算用于比较的 HSV 直方图和灰度缩略图。"""
    height, width = frame.shape[:2]
    if width > analyze_width:
        scale = float(analyze_width) / width
        new_size = (analyze_width, max(1, int(round(height * scale))))
        small = cv2.resize(frame, new_size, interpolation=cv2.INTER_AREA)
    else:
        small = frame

    hsv = cv2.cvtColor(small, cv2.COLOR_BGR2HSV)
    hist = cv2.calcHist([hsv], [0, 1], None, [50, 60], [0, 180, 0, 256])
    cv2.normalize(hist, hist, 0.0, 1.0, cv2.NORM_MINMAX)

    gray = cv2.cvtColor(small, cv2.COLOR_BGR2GRAY)
    gray = cv2.resize(gray, (64, 64), interpolation=cv2.INTER_AREA)
    return hist, gray.astype(np.float32)


def change_score(hist, gray, last_hist, last_gray):
    """计算当前帧与上一个关键帧的差异，结果范围约 0~1。"""
    correlation = float(cv2.compareHist(hist, last_hist, cv2.HISTCMP_CORREL))
    if not math.isfinite(correlation):
        correlation = 1.0
    correlation = max(-1.0, min(1.0, correlation))
    hist_score = 1.0 - correlation

    pixel_score = float(np.mean(np.abs(gray - last_gray))) / 255.0
    score = max(hist_score, pixel_score * 2.5)
    return max(0.0, min(1.0, score))


def format_timestamp(seconds):
    """秒数转成 时-分-秒.毫秒 的文件名片段。"""
    if seconds < 0:
        seconds = 0.0
    total_ms = int(round(seconds * 1000.0))
    ms = total_ms % 1000
    total_seconds = total_ms // 1000
    sec = total_seconds % 60
    minute = (total_seconds // 60) % 60
    hour = total_seconds // 3600
    return "{:02d}-{:02d}-{:02d}.{:03d}".format(hour, minute, sec, ms)


def save_frame(frame, output_path, image_format, quality):
    """用 imencode + tofile 保存，兼容中文/Unicode 输出路径。"""
    if image_format == "jpg":
        ext = ".jpg"
        params = [int(cv2.IMWRITE_JPEG_QUALITY), int(quality)]
    else:
        ext = ".png"
        params = [int(cv2.IMWRITE_PNG_COMPRESSION), 3]

    if output_path.suffix.lower() != ext:
        output_path = output_path.with_suffix(ext)

    ok, buffer = cv2.imencode(ext, frame, params)
    if not ok:
        raise RuntimeError("图片编码失败: {}".format(output_path))
    buffer.tofile(str(output_path))


def prepare_output_dir(video_path, force, output=None):
    """创建输出文件夹，必要时清理上一次生成的关键帧。"""
    if output:
        output_dir = Path(output).expanduser()
        if not output_dir.is_absolute():
            output_dir = Path.cwd() / output_dir
    else:
        output_dir = video_path.parent / video_path.stem
    if output_dir.exists() and not output_dir.is_dir():
        raise RuntimeError("输出路径已存在且不是文件夹: {}".format(output_dir))

    old_frames = []
    if output_dir.is_dir():
        for item in output_dir.iterdir():
            if (
                item.is_file()
                and item.name.lower().startswith("keyframe_")
                and item.suffix.lower() in (".jpg", ".jpeg", ".png")
            ):
                old_frames.append(item)

    if old_frames and not force:
        raise RuntimeError(
            "输出文件夹中已有 {} 张关键帧:\n    {}\n"
            "如需重新生成，请加 --force 参数。".format(len(old_frames), output_dir)
        )

    output_dir.mkdir(parents=True, exist_ok=True)
    if force:
        for item in old_frames:
            try:
                item.unlink()
            except OSError as exc:
                raise RuntimeError("无法删除旧文件 {}: {}".format(item, exc))
    return output_dir


def show_progress(frame_index, total_frames, keyframe_count):
    """在同一行刷新处理进度。"""
    if total_frames > 0:
        percent = min(100.0, frame_index * 100.0 / total_frames)
        message = "\r处理中: {}/{} ({:5.1f}%) | 关键帧: {}".format(
            frame_index, total_frames, percent, keyframe_count
        )
    else:
        message = "\r处理中: 已读取 {} 帧 | 关键帧: {}".format(
            frame_index, keyframe_count
        )
    sys.stdout.write(message + "   ")
    sys.stdout.flush()


def extract_keyframes(args):
    video_path = resolve_video(args.video)
    if video_path is None:
        sys.stderr.write("错误: 找不到视频文件: {}\n".format(args.video))
        return 1

    video_path = video_path.absolute()

    cap, temp_dir = open_capture(video_path)
    if cap is None:
        sys.stderr.write("错误: 无法打开视频（文件可能损坏或编码不受支持）: {}\n".format(video_path))
        return 1

    try:
        output_dir = prepare_output_dir(
            video_path, args.force, args.output_opt or args.output
        )
    except Exception:
        cap.release()
        if temp_dir:
            shutil.rmtree(temp_dir, ignore_errors=True)
        raise

    if hasattr(cv2, "CAP_PROP_ORIENTATION_AUTO"):
        cap.set(cv2.CAP_PROP_ORIENTATION_AUTO, 1)

    fps = cap.get(cv2.CAP_PROP_FPS)
    if not fps or not math.isfinite(fps) or fps <= 0:
        fps = 25.0
    total_frames = int(cap.get(cv2.CAP_PROP_FRAME_COUNT) or 0)
    duration = total_frames / fps if total_frames > 0 else 0.0

    print("视频: {}".format(video_path))
    print("输出: {}".format(output_dir))
    print("信息: {:.2f} FPS, 共 {} 帧, 时长约 {}".format(
        fps, total_frames if total_frames > 0 else "未知",
        "{:.1f} 秒".format(duration) if duration > 0 else "未知",
    ))
    print("参数: 阈值={}, 最小间隔={} 秒".format(args.threshold, args.min_interval))

    start_time = time.time()
    keyframe_count = 0
    frame_index = 0
    last_hist = None
    last_gray = None
    last_selected_time = 0.0
    interrupted = False

    try:
        while True:
            ok, frame = cap.read()
            if not ok or frame is None:
                break

            current_time = frame_index / fps
            should_keep = False
            score = 0.0

            if last_hist is None:
                # 第一帧总是关键帧
                should_keep = True
            elif current_time - last_selected_time >= args.min_interval:
                hist, gray = make_signature(frame, args.analyze_width)
                score = change_score(hist, gray, last_hist, last_gray)
                if score >= args.threshold:
                    should_keep = True

            if should_keep:
                hist, gray = make_signature(frame, args.analyze_width)
                keyframe_count += 1
                filename = "keyframe_{:04d}_{}.{}".format(
                    keyframe_count,
                    format_timestamp(current_time),
                    args.format,
                )
                save_frame(
                    frame,
                    output_dir / filename,
                    args.format,
                    args.quality,
                )
                last_hist = hist
                last_gray = gray
                last_selected_time = current_time

                if args.verbose:
                    sys.stdout.write(
                        "\n  关键帧 {:04d}: {:>10.3f} 秒  score={:.3f}  {}\n".format(
                            keyframe_count, current_time, score, filename
                        )
                    )

            frame_index += 1
            if frame_index % 50 == 0 or frame_index == total_frames:
                show_progress(frame_index, total_frames, keyframe_count)

    except KeyboardInterrupt:
        interrupted = True
        sys.stdout.write("\n已中断，正在收尾...\n")
    finally:
        cap.release()
        if temp_dir:
            shutil.rmtree(temp_dir, ignore_errors=True)

    elapsed = time.time() - start_time
    sys.stdout.write("\n")
    if interrupted:
        print("已中断: 共处理 {} 帧，保存 {} 张关键帧。".format(frame_index, keyframe_count))
        return 130

    print("完成: 共处理 {} 帧，保存 {} 张关键帧，用时 {:.1f} 秒。".format(
        frame_index, keyframe_count, elapsed
    ))
    print("关键帧目录: {}".format(output_dir))
    if keyframe_count <= 1:
        print("提示: 只提取到 1 张关键帧，可尝试降低 --threshold（如 0.25）。")
    return 0


def main():
    args = parse_args()
    load_dependencies()
    try:
        return extract_keyframes(args)
    except RuntimeError as exc:
        sys.stderr.write("\n错误: {}\n".format(exc))
        return 1
    except OSError as exc:
        sys.stderr.write("\n错误: 文件操作失败: {}\n".format(exc))
        return 1


if __name__ == "__main__":
    sys.exit(main())
