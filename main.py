#!/usr/bin/env python3

import os
import re
import json
import argparse
import subprocess
from rich.console import Console
from rich.progress import Progress, BarColumn, TextColumn
VIDEO_EXTENSIONS = ('.mp4', '.mov', '.mkv', '.avi', '.webm')
TEMP_SUFFIX = ".temp.mp4"
CACHE_FILE = ".hevc_cache.json"
console = Console()
TIME_RE = re.compile(r"time=(\d+):(\d+):(\d+\.\d+)")
stats = {
    "total": 0,
    "encoded": 0,
    "skipped": 0,
    "errors": 0,
    "saved_bytes": 0,
}
BACKENDS = {
    "vaapi": {
        "label": "VAAPI (AMD/Intel)",
        "hwaccel": ["vaapi"],
        "hwaccel_extra": ["-vaapi_device", "/dev/dri/renderD128"],
        "vf": "hwupload,scale_vaapi=format=nv12",
        "encoder": "hevc_vaapi",
        "quality_flag": "-global_quality",
    },
    "nvidia": {
        "label": "NVIDIA (NVDEC + NVENC)",
        "hwaccel": ["cuda"],
        "hwaccel_extra": ["-hwaccel_device", "0", "-hwaccel_output_format", "cuda"],
        "vf": None,
        "encoder": "hevc_nvenc",
        "quality_flag": "-cq",
    },
    "software": {
        "label": "Software (libx265)",
        "hwaccel": [],
        "hwaccel_extra": [],
        "vf": None,
        "encoder": "libx265",
        "quality_flag": "-crf",
    },
}

def load_cache():
    if not os.path.exists(CACHE_FILE):
        return {}
    try:
        with open(CACHE_FILE, "r", encoding="utf-8") as f:
            return json.load(f)
    except Exception:
        return {}

def save_cache(cache):
    tmp = CACHE_FILE + ".tmp"
    with open(tmp, "w", encoding="utf-8") as f:
        json.dump(cache, f, indent=2)
    os.replace(tmp, CACHE_FILE)

def file_signature(path):
    try:
        st = os.stat(path)
        return f"{st.st_size}:{int(st.st_mtime)}"
    except FileNotFoundError:
        return None
cache = load_cache()

def auto_quality_by_size(size_bytes: int, backend_key: str) -> int:
    """Return appropriate quality value for the chosen backend."""
    mb = size_bytes / 1024 / 1024
    if backend_key == "vaapi":
        if mb > 4000: return 28
        if mb > 2000: return 26
        if mb > 1000: return 24
        return 23
    elif backend_key == "nvidia":
        if mb > 4000: return 28
        if mb > 2000: return 26
        if mb > 1000: return 24
        return 22
    else:
        if mb > 4000: return 28
        if mb > 2000: return 26
        if mb > 1000: return 24
        return 23

def get_codec_and_duration(filepath):
    result = subprocess.run(
        [
            'ffprobe', '-v', 'error',
            '-select_streams', 'v:0',
            '-show_entries', 'stream=codec_name',
            '-show_entries', 'format=duration',
            '-of', 'default=noprint_wrappers=1:nokey=1',
            filepath
        ],
        stdout=subprocess.PIPE,
        stderr=subprocess.PIPE,
        text=True
    )
    lines = result.stdout.strip().splitlines()
    if len(lines) < 2:
        return None, 0.0
    return lines[0].lower(), float(lines[1])

def parse_ffmpeg_time(line):
    m = TIME_RE.search(line)
    if not m:
        return None
    h, m_, s = m.groups()
    return int(h) * 3600 + int(m_) * 60 + float(s)

def build_ffmpeg_command(path, temp_file, quality, backend_key):
    b = BACKENDS[backend_key]
    cmd = ['ffmpeg', '-y']
    if b["hwaccel"]:
        cmd += ['-hwaccel'] + b["hwaccel"]
    if b["hwaccel_extra"]:
        cmd += b["hwaccel_extra"]
    cmd += ['-i', path]
    if b["vf"]:
        cmd += ['-vf', b["vf"]]
    cmd += ['-c:v', b["encoder"], b["quality_flag"], str(quality)]
    if backend_key == "nvidia":
        cmd += [
            '-preset', 'p4',
            '-tune', 'hq',
            '-rc', 'vbr',
            '-b:v', '0',
        ]
    if backend_key == "software":
        cmd += ['-preset', 'medium']
    cmd += ['-c:a', 'aac', '-b:a', '128k', temp_file]
    return cmd

def process_video(path, duration, backend_key):
    filename = os.path.basename(path)
    temp_file = path + TEMP_SUFFIX
    if os.path.exists(temp_file):
        console.print(f"[yellow]Found temp file, removing:[/yellow] {filename}")
        try:
            os.remove(temp_file)
        except Exception:
            stats["skipped"] += 1
            return
    original_size = os.path.getsize(path)
    quality = auto_quality_by_size(original_size, backend_key)
    command = build_ffmpeg_command(path, temp_file, quality, backend_key)
    with Progress(
        TextColumn("[cyan]{task.description}"),
        BarColumn(),
        TextColumn("{task.percentage:>3.0f}%"),
        console=console,
        transient=True,
    ) as p:
        task = p.add_task(
            f"Q={quality} [{backend_key}] | {filename}",
            total=duration if duration > 0 else 100,
        )
        proc = subprocess.Popen(
            command,
            stderr=subprocess.PIPE,
            stdout=subprocess.DEVNULL,
            text=True,
            bufsize=1,
        )
        stderr_tail = []
        for line in proc.stderr:
            stderr_tail.append(line.rstrip())
            t = parse_ffmpeg_time(line)
            if t is not None and duration > 0:
                p.update(task, completed=min(t, duration))
        proc.wait()
        if proc.returncode != 0:
            stats["errors"] += 1
            if os.path.exists(temp_file):
                os.remove(temp_file)
            tail = "\n".join(stderr_tail[-10:])
            raise RuntimeError(f"ffmpeg exit {proc.returncode}:\n{tail}")
    if not os.path.exists(temp_file):
        stats["errors"] += 1
        return
    new_size = os.path.getsize(temp_file)
    saved = original_size - new_size
    if saved <= 0:
        console.print(f"[yellow]No size gain:[/yellow] {filename}")
        os.remove(temp_file)
        sig = file_signature(path)
        if sig:
            cache[path] = {"sig": sig, "status": "no_gain"}
            save_cache(cache)
        stats["skipped"] += 1
        return
    os.replace(temp_file, path)
    sig = file_signature(path)
    if sig:
        cache[path] = {"sig": sig, "status": "encoded", "backend": backend_key}
        save_cache(cache)
    stats["encoded"] += 1
    stats["saved_bytes"] += saved
    console.print(f"[green]Compressed:[/green] {filename} (-{saved/1024/1024:.2f} MB)")

def collect_videos(root_dir="."):
    videos = []
    for root, dirs, files in os.walk(root_dir):
        dirs.sort()
        files.sort()
        for f in files:
            if f.endswith(TEMP_SUFFIX):
                continue
            if f.lower().endswith(VIDEO_EXTENSIONS):
                videos.append(os.path.join(root, f))
    return videos

def compress_videos_recursive(root_dir=".", backend_key="vaapi"):
    backend_label = BACKENDS[backend_key]["label"]
    console.print(f"[bold magenta]Backend: {backend_label}[/bold magenta]\n")
    videos = collect_videos(root_dir)
    stats["total"] = len(videos)
    if not videos:
        console.print("[yellow]No videos found[/yellow]")
        return
    current_dir = None
    for path in videos:
        if not os.path.exists(path):
            continue
        name = os.path.basename(path)
        directory = os.path.dirname(path) or "."
        if directory != current_dir:
            current_dir = directory
            console.print(f"\n[bold blue]📂 {current_dir}[/bold blue]")
        sig = file_signature(path)
        cached = cache.get(path)
        if cached and cached.get("sig") == sig:
            console.print(f"[blue]Cache skip:[/blue] {name}")
            stats["skipped"] += 1
            continue
        try:
            codec, duration = get_codec_and_duration(path)
            if codec == 'hevc':
                console.print(f"[blue]Skipped:[/blue] {name} (already HEVC)")
                cache[path] = {"sig": sig, "status": "hevc"}
                save_cache(cache)
                stats["skipped"] += 1
                continue
            if codec != 'h264':
                console.print(f"[yellow]Skipped:[/yellow] {name} (codec={codec})")
                cache[path] = {"sig": sig, "status": "other"}
                save_cache(cache)
                stats["skipped"] += 1
                continue
            process_video(path, duration, backend_key)
        except Exception as e:
            console.print(f"[red]Error:[/red] {name} ({e})")
            stats["errors"] += 1
    console.print("\n[bold]=== Summary ===[/bold]")
    console.print(f"Total files : {stats['total']}")
    console.print(f"Compressed  : {stats['encoded']}")
    console.print(f"Skipped     : {stats['skipped']}")
    console.print(f"Errors      : {stats['errors']}")
    console.print(f"Saved space : {stats['saved_bytes']/1024/1024:.2f} MB")
    save_cache(cache)

if __name__ == "__main__":
    parser = argparse.ArgumentParser(
        description="Recursively re-encode H.264 videos to HEVC."
    )
    parser.add_argument(
        "directory",
        nargs="?",
        default=".",
        help="Root directory to scan (default: current directory)",
    )
    parser.add_argument(
        "--backend",
        choices=list(BACKENDS.keys()),
        default="vaapi",
        help=(
            "Hardware/software backend to use for encoding:\n"
            "  vaapi    – AMD/Intel GPU via VAAPI (default)\n"
            "  nvidia   – NVIDIA GPU via NVENC + NVDEC (CUDA)\n"
            "  software – CPU via libx265"
        ),
    )
    args = parser.parse_args()
    compress_videos_recursive(root_dir=args.directory, backend_key=args.backend)