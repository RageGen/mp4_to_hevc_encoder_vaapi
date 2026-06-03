# HEVC Video Compressor

A recursive video compression script for Linux that converts H.264 videos to HEVC (H.265) using FFmpeg hardware acceleration.

The script scans directories recursively, skips already processed files using a cache system, and replaces original files only if compression reduces file size.

## Features

- Recursive video discovery
- H.264 to HEVC conversion
- Multiple hardware backends: VAAPI (AMD/Intel), NVIDIA (NVDEC + NVENC), Software (libx265)
- Automatic quality selection based on file size
- Progress bar for encoding
- Persistent cache system
- Safe temporary file handling
- Automatic skipping of:
  - already encoded HEVC videos
  - unsupported codecs
  - previously processed files
  - files without compression gain

## Requirements

- Python 3.8+
- FFmpeg compiled with VAAPI and/or NVENC support
- Python packages: `rich`

### Per backend

| Backend | Hardware | Extra requirement |
|---|---|---|
| `vaapi` | AMD / Intel GPU | `/dev/dri/renderD128`, FFmpeg with VAAPI |
| `nvidia` | NVIDIA GPU | CUDA drivers, FFmpeg with NVENC/NVDEC |
| `software` | CPU only | FFmpeg with libx265 |

## Installation

```bash
pip install rich
```

Install FFmpeg with the codecs for your backend if not already present.

## Usage

```bash
python3 main.py [directory] [--backend vaapi|nvidia|software]
```

| Argument | Default | Description |
|---|---|---|
| `directory` | `.` (current) | Root directory to scan recursively |
| `--backend` | `vaapi` | Encoding backend to use |

### Examples

```bash
# VAAPI (AMD/Intel) — current directory
python3 main.py --backend vaapi

# NVIDIA — specific directory
python3 main.py /mnt/videos --backend nvidia

# Software (CPU) fallback
python3 main.py /mnt/videos --backend software
```

## Supported Formats

**Input:** `.mp4`, `.mov`, `.mkv`, `.avi`, `.webm`  
**Output:** HEVC H.265 in MP4 container

## Quality Logic

Quality is selected automatically based on source file size:

| File size | VAAPI `global_quality` | NVIDIA `-cq` | Software `-crf` |
|---|---|---|---|
| > 4 GB | 28 | 28 | 28 |
| > 2 GB | 26 | 26 | 26 |
| > 1 GB | 24 | 24 | 24 |
| ≤ 1 GB | 23 | 22 | 23 |

Lower value = better quality / larger file.

## Cache System

Processed file metadata is stored in `.hevc_cache.json` next to where the script is run. Files are skipped if size and modification time have not changed since last run.

## Notes

- Original files are replaced only when compression saves disk space.
- Audio is re-encoded to AAC 128 kbps.
- Stale `.temp.mp4` files from interrupted runs are cleaned up automatically.

## Example Output

```
Backend: NVIDIA (NVDEC + NVENC)

📂 /mnt/videos/Movies
Compressed: video1.mp4 (-523.41 MB)
Skipped: video2.mkv (already HEVC)
Cache skip: video3.mp4

=== Summary ===
Total files: 12
Compressed: 5
Skipped: 6
Errors: 1
Saved space: 4123.77 MB
```

## License

This project is licensed under the [MIT](https://choosealicense.com/licenses/mit/) License.
