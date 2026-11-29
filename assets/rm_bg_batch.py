#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
rm_bg_batch.py - 用本机 ComfyUI 批量去除图片背景，输出带 Alpha 通道的 PNG。

用法:
    python rm_bg_batch.py 输入文件夹
    python rm_bg_batch.py 输入文件夹 输出文件夹
    python rm_bg_batch.py 输入文件夹 -o 输出文件夹

示例:
    python rm_bg_batch.py 202611250215
    python rm_bg_batch.py 202611250215 -o 202611250215/no_bg
    python rm_bg_batch.py frames --pattern "*.jpg" --limit 5

说明:
    - 默认读取输入文件夹下匹配 keyframe_* 的图片（jpg/jpeg/png/webp/bmp）。
    - 默认输出到 <输入文件夹>/no_bg/，可用第二个位置参数或 -o 指定。
    - 输出文件名与原图同名，扩展名为 .png，保留透明通道。
    - 已存在的非空输出文件会被跳过，便于中断后继续。
    - 仅使用 Python 标准库，无需额外安装依赖。
    - 需要本机 ComfyUI 正在运行（默认 http://127.0.0.1:8188），并安装 RMBG 节点。
"""

import argparse
import fnmatch
import json
import os
import sys
import time
import uuid
from urllib.error import HTTPError, URLError
from urllib.parse import quote
from urllib.request import Request, urlopen

DEFAULT_BASE_URL = "http://127.0.0.1:8188"
IMAGE_EXTS = (".jpg", ".jpeg", ".png", ".webp", ".bmp")
MIME_TYPES = {
    ".jpg": "image/jpeg",
    ".jpeg": "image/jpeg",
    ".png": "image/png",
    ".webp": "image/webp",
    ".bmp": "image/bmp",
}


def http_json(base_url, path, payload=None, timeout=30):
    data = None
    headers = {}
    if payload is not None:
        data = json.dumps(payload).encode("utf-8")
        headers["Content-Type"] = "application/json"
    req = Request(base_url + path, data=data, headers=headers)
    with urlopen(req, timeout=timeout) as resp:
        return json.loads(resp.read().decode("utf-8"))


def upload_image(base_url, path):
    boundary = "----rmbg" + uuid.uuid4().hex
    filename = os.path.basename(path)
    ext = os.path.splitext(filename)[1].lower()
    mime = MIME_TYPES.get(ext, "application/octet-stream")
    with open(path, "rb") as f:
        content = f.read()

    parts = []
    parts.append(("--" + boundary + "\r\n").encode())
    parts.append((
        'Content-Disposition: form-data; name="image"; filename="%s"\r\n'
        % filename
    ).encode("utf-8"))
    parts.append(("Content-Type: %s\r\n\r\n" % mime).encode())
    parts.append(content)
    parts.append(b"\r\n")
    parts.append(("--" + boundary + "\r\n").encode())
    parts.append(b'Content-Disposition: form-data; name="overwrite"\r\n\r\ntrue\r\n')
    parts.append(("--" + boundary + "--\r\n").encode())
    body = b"".join(parts)

    req = Request(base_url + "/upload/image", data=body)
    req.add_header("Content-Type", "multipart/form-data; boundary=" + boundary)
    with urlopen(req, timeout=120) as resp:
        return json.loads(resp.read().decode("utf-8"))


def build_prompt(image_name):
    return {
        "3": {
            "class_type": "LoadImage",
            "inputs": {"image": image_name},
        },
        "30": {
            "class_type": "SaveImage",
            "inputs": {"filename_prefix": "no_bg_tmp", "images": ["38", 0]},
        },
        "38": {
            "class_type": "RMBG",
            "inputs": {
                "model": "RMBG-2.0",
                "sensitivity": 1.0,
                "process_res": 1024,
                "mask_blur": 0,
                "mask_offset": 0,
                "invert_output": False,
                "refine_foreground": False,
                "unload_model": False,
                "background": "Alpha",
                "background_color": "#222222",
                "image": ["3", 0],
            },
        },
    }


def queue_prompt(base_url, workflow, client_id):
    return http_json(base_url, "/prompt", {"prompt": workflow, "client_id": client_id})


def wait_history(base_url, prompt_id, timeout=600):
    deadline = time.time() + timeout
    last = None
    while time.time() < deadline:
        try:
            hist = http_json(base_url, "/history/" + prompt_id, timeout=30)
        except (HTTPError, URLError) as exc:
            last = str(exc)
            time.sleep(1)
            continue
        entry = hist.get(prompt_id)
        if entry is not None:
            status = entry.get("status") or {}
            if status.get("status_str") == "error":
                msgs = status.get("messages") or []
                raise RuntimeError(
                    "ComfyUI error: " + json.dumps(msgs, ensure_ascii=False)[:2000]
                )
            images = (entry.get("outputs") or {}).get("30", {}).get("images") or []
            if images:
                return images
            if status.get("completed"):
                raise RuntimeError(
                    "completed but no SaveImage output: "
                    + json.dumps(entry, ensure_ascii=False)[:1500]
                )
        time.sleep(1)
    raise TimeoutError(
        "timed out waiting for prompt %s (%s)" % (prompt_id, last)
    )


def download_image(base_url, img):
    qs = "filename=%s&subfolder=%s&type=%s" % (
        quote(img["filename"], safe=""),
        quote(img.get("subfolder", ""), safe=""),
        quote(img.get("type", "output"), safe=""),
    )
    with urlopen(base_url + "/view?" + qs, timeout=120) as resp:
        return resp.read()


def png_has_alpha(data):
    if not data.startswith(b"\x89PNG\r\n\x1a\n") or len(data) < 26:
        return False
    return data[25] in (4, 6)


def collect_images(input_dir, pattern):
    files = []
    for name in os.listdir(input_dir):
        path = os.path.join(input_dir, name)
        if not os.path.isfile(path):
            continue
        if os.path.splitext(name)[1].lower() not in IMAGE_EXTS:
            continue
        if not fnmatch.fnmatch(name, pattern):
            continue
        files.append(path)
    return sorted(files)


def parse_args():
    ap = argparse.ArgumentParser(
        prog="rm_bg_batch.py",
        description="用本机 ComfyUI 批量去除图片背景，输出透明 PNG。",
        formatter_class=argparse.RawDescriptionHelpFormatter,
        epilog=(
            "示例:\n"
            "  python rm_bg_batch.py 202611250215\n"
            "  python rm_bg_batch.py 202611250215 202611250215/no_bg\n"
            "  python rm_bg_batch.py 202611250215 -o 202611250215/no_bg\n"
            "  python rm_bg_batch.py frames --pattern \"*.jpg\" --limit 5\n"
        ),
    )
    ap.add_argument("input_dir", help="输入图片文件夹")
    ap.add_argument(
        "output_dir", nargs="?", default=None,
        help="输出文件夹；省略时为 <输入文件夹>/no_bg",
    )
    ap.add_argument(
        "-o", "--output-dir", dest="output_opt", default=None, metavar="DIR",
        help="输出文件夹（与位置参数二选一，优先使用本参数）",
    )
    ap.add_argument(
        "--pattern", default="keyframe_*",
        help="输入文件名匹配模式（默认: keyframe_*）",
    )
    ap.add_argument(
        "--base-url", default=DEFAULT_BASE_URL,
        help="ComfyUI 地址（默认: %(default)s）",
    )
    ap.add_argument(
        "--start", type=int, default=1,
        help="从第 N 张开始处理，便于分批（默认: 1）",
    )
    ap.add_argument(
        "--limit", type=int, default=0,
        help="最多处理 N 张，0 表示全部（默认: 0）",
    )
    ap.add_argument(
        "--timeout", type=int, default=600,
        help="单张图片等待超时秒数（默认: 600）",
    )
    return ap.parse_args()


def main():
    args = parse_args()
    input_dir = os.path.abspath(os.path.expanduser(args.input_dir))
    if not os.path.isdir(input_dir):
        print("错误: 输入文件夹不存在: %s" % input_dir, file=sys.stderr)
        return 2

    output = args.output_opt or args.output_dir
    if output:
        output_dir = os.path.abspath(os.path.expanduser(output))
    else:
        output_dir = os.path.join(input_dir, "no_bg")
    if os.path.normcase(output_dir) == os.path.normcase(input_dir):
        print("错误: 输出文件夹不能与输入文件夹相同", file=sys.stderr)
        return 2
    if args.start < 1:
        print("错误: --start 必须大于等于 1", file=sys.stderr)
        return 2
    if args.limit < 0:
        print("错误: --limit 不能为负数", file=sys.stderr)
        return 2

    base_url = args.base_url.rstrip("/")
    files = collect_images(input_dir, args.pattern)
    if args.start > 1:
        files = files[args.start - 1:]
    if args.limit:
        files = files[:args.limit]
    if not files:
        print(
            "错误: %s 中没有匹配 %s 的图片" % (input_dir, args.pattern),
            file=sys.stderr,
        )
        return 2

    try:
        stats = http_json(base_url, "/system_stats", timeout=10)
        version = (stats.get("system") or {}).get("comfyui_version", "unknown")
    except (HTTPError, URLError, OSError) as exc:
        print(
            "错误: 无法连接 ComfyUI (%s): %s\n"
            "请先启动 ComfyUI，或用 --base-url 指定地址。" % (base_url, exc),
            file=sys.stderr,
        )
        return 2

    os.makedirs(output_dir, exist_ok=True)
    print("ComfyUI: %s (version %s)" % (base_url, version))
    print("输入: %s (%d 张)" % (input_dir, len(files)))
    print("输出: %s" % output_dir)

    client_id = uuid.uuid4().hex
    ok = 0
    skipped = 0
    failed = []
    for idx, path in enumerate(files, 1):
        stem = os.path.splitext(os.path.basename(path))[0]
        dest = os.path.join(output_dir, stem + ".png")
        if os.path.exists(dest) and os.path.getsize(dest) > 0:
            skipped += 1
            print("[%d/%d] 跳过已存在 %s" % (idx, len(files), os.path.basename(dest)), flush=True)
            continue

        t0 = time.time()
        try:
            up = upload_image(base_url, path)
            name = up.get("name") or os.path.basename(path)
            res = queue_prompt(base_url, build_prompt(name), client_id)
            pid = res.get("prompt_id")
            if not pid:
                raise RuntimeError("no prompt_id in %r" % (res,))
            images = wait_history(base_url, pid, timeout=args.timeout)
            data = download_image(base_url, images[0])
            with open(dest, "wb") as f:
                f.write(data)
            ok += 1
            print("[%d/%d] 完成 %s (%d 字节, Alpha=%s, %.1f 秒)" % (
                idx, len(files), os.path.basename(dest), len(data),
                png_has_alpha(data), time.time() - t0,
            ), flush=True)
        except Exception as exc:
            failed.append((path, str(exc)))
            print("[%d/%d] 失败 %s: %s" % (
                idx, len(files), os.path.basename(path), exc,
            ), flush=True)

    print("结束: 新处理 %d 张, 跳过 %d 张, 失败 %d 张" % (ok, skipped, len(failed)))
    for path, err in failed:
        print("失败文件: %s\n  原因: %s" % (path, err))
    return 0 if not failed else 1


if __name__ == "__main__":
    sys.exit(main())
