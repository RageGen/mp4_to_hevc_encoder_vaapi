# HEVC Video Compressor

A recursive video compression script for Linux that converts H.264 videos to HEVC (H.265) using FFmpeg VAAPI hardware acceleration.

The script scans directories recursively, skips already processed files using a cache system, and replaces original files only if compression reduces file size.

## Features

- Recursive video discovery
- H.264 to HEVC conversion
- VAAPI hardware acceleration support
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
- FFmpeg compiled with VAAPI support
- Intel or AMD GPU with VAAPI support
- Linux system with `/dev/dri/renderD128`
- Python packages:
  - rich

# HEVC Video Compressor

A recursive video compression script for Linux that converts H.264 videos to HEVC (H.265) using FFmpeg VAAPI hardware acceleration.

The script scans directories recursively, skips already processed files using a cache system, and replaces original files only if compression reduces file size.

## Features

- Recursive video discovery
- H.264 to HEVC conversion
- VAAPI hardware acceleration support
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
- FFmpeg compiled with VAAPI support
- Intel or AMD GPU with VAAPI support
- Linux system with `/dev/dri/renderD128`
- Python packages:
  - rich

## Installation

Install dependencies:

```bash
pip install rich
```
Install FFmpeg with standart codecs if it is not already installed.

## Usage

Run the script inside a directory containing videos:

```bash
python3 main.py 
```
## Supported Formats

Input formats:

- .mp4
- .mov
- .mkv
- .avi
- .webm

Output format:

- HEVC H.265 in MP4 container

## Quality Logic

The script automatically selects encoding quality depending on source file size.

## Cache System

The script stores processed file metadata in:
```
.hevc_cache.json
```
Files are skipped if size and modification time have not changed.

## Notes
- Original files are replaced only when compression saves disk space.
- Audio is re-encoded to AAC 128 kbps.
- Files already encoded with HEVC are skipped.
- Unsupported codecs are ignored.

## Example Output

```
📂 ./Movies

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
This project is licensed under the [MIT](https://choosealicense.com/licenses/mit/) License - see the LICENSE file for details.