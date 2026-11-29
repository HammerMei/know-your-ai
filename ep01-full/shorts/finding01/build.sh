#!/bin/sh
# Build the Finding 01 60s Short (v3) — reproduces build/finding01-60s-short-v3.mp4
# Usage: ./build.sh
set -e
cd "$(dirname "$0")"

for cmd in ffmpeg ffprobe python3; do
  command -v "$cmd" >/dev/null 2>&1 || { echo "missing: $cmd" >&2; exit 1; }
done
python3 -c "import PIL" 2>/dev/null || { echo "missing: python3 Pillow (pip install Pillow)" >&2; exit 1; }

python3 stage1.py
python3 stage2.py
echo "OK: build/finding01-60s-short-v3.mp4"
