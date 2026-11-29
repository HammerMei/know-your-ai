#!/usr/bin/env python3
"""Stage 2: image segments (Ken Burns + blurred pad), xfade chain, final mux.

Writes build/finding01-60s-short-v3.mp4 (1080x1920, 30fps, H.264 + AAC, 45.89s).
Reads build/endcard.png, build/captions.ass, build/audio.m4a from stage1.py.
"""
import os, subprocess, sys

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from short_config import EP, IMAGES, BUILD, SEGMENTS, TOTAL, CTA_START, FPS, FADE, OUT_NAME


def run(cmd, **kw):
    print("+", " ".join(str(c) for c in cmd[:6]), "...", flush=True)
    subprocess.run(cmd, check=True, **kw)


def probe_dur(path):
    r = subprocess.run(["ffprobe", "-v", "error", "-show_entries",
                        "format=duration", "-of", "csv=p=0", path],
                       capture_output=True, text=True, check=True)
    return float(r.stdout.strip())


def pick_fonts():
    """(fontsdir, bold fontfile) — Noto Sans preferred, DejaVu fallback."""
    candidates = [
        ("/usr/share/fonts/truetype/noto", "NotoSans-Bold.ttf"),
        ("/usr/share/fonts/truetype/dejavu", "DejaVuSans-Bold.ttf"),
    ]
    for d, f in candidates:
        p = os.path.join(d, f)
        if os.path.exists(p):
            return d, p
    raise FileNotFoundError("no usable sans font found (looked for Noto/DejaVu)")


FONTS_DIR, BOLD_FONT = pick_fonts()

media = []
for i, (_, vis) in enumerate(SEGMENTS):
    extra = FADE / 2 if i in (0, len(SEGMENTS) - 1) else FADE
    media.append(vis + extra)
assert abs(sum(v for _, v in SEGMENTS) - TOTAL) < 0.01, sum(v for _, v in SEGMENTS)

# ---- render each segment ----
seg_files = []
for i, ((img, vis), mdur) in enumerate(zip(SEGMENTS, media)):
    src = os.path.join(BUILD, img) if img == "endcard.png" else os.path.join(IMAGES, img)
    dst = os.path.join(BUILD, f"seg{i:02d}.mp4")
    nframes = int(round(mdur * FPS))
    if img == "endcard.png":
        cmd = ["ffmpeg", "-y", "-framerate", str(FPS), "-loop", "1", "-t", f"{mdur:.2f}",
               "-i", src, "-vf", "format=yuv420p",
               "-r", str(FPS), "-c:v", "libx264", "-crf", "18", "-preset", "medium", dst]
    else:
        fc = (
            "[0:v]split=2[bg][fg];"
            "[bg]scale=540:960:force_original_aspect_ratio=increase,crop=540:960,"
            "gblur=sigma=22,scale=1080:1920,eq=brightness=-0.28:saturation=0.9[bg2];"
            f"[fg]scale=1080:-2,zoompan=z='1+0.05*on/{nframes}':x='iw/2-(iw/zoom/2)':"
            f"y='ih/2-(ih/zoom/2)':d=1:s=1080x608:fps={FPS}[fg2];"
            "[bg2][fg2]overlay=(W-w)/2:(H-h)/2,format=yuv420p[v]"
        )
        cmd = ["ffmpeg", "-y", "-framerate", str(FPS), "-loop", "1", "-t", f"{mdur:.2f}",
               "-i", src, "-filter_complex", fc, "-map", "[v]",
               "-r", str(FPS), "-c:v", "libx264", "-crf", "18", "-preset", "medium", dst]
    run(cmd)
    d = probe_dur(dst)
    print(f"  seg{i:02d} {img}: media={mdur:.2f} rendered={d:.3f} frames~{round(d*FPS)}", flush=True)
    if abs(d - mdur) > 0.05:
        print(f"  !! duration mismatch on seg{i:02d} ({d:.3f} vs {mdur:.2f})", flush=True)
    seg_files.append(dst)

# ---- xfade chain ----
cuts = []
acc = 0.0
for _, vis in SEGMENTS[:-1]:
    acc += vis
    cuts.append(acc)
offsets = [c - FADE / 2 for c in cuts]
print("xfade offsets:", [round(o, 2) for o in offsets], flush=True)

inputs = []
for f in seg_files:
    inputs += ["-i", f]
parts = []
prev = "[0:v]"
for k in range(len(seg_files) - 1):
    out = f"[x{k}]" if k < len(seg_files) - 2 else "[vout]"
    parts.append(f"{prev}[{k+1}:v]xfade=transition=fade:duration={FADE}:offset={offsets[k]:.2f}{out}")
    prev = out
fc = ";".join(parts)
video_only = os.path.join(BUILD, "video_only.mp4")
run(["ffmpeg", "-y"] + inputs + ["-filter_complex", fc, "-map", "[vout]",
     "-c:v", "libx264", "-crf", "18", "-preset", "medium", video_only])
print("video_only duration:", probe_dur(video_only), flush=True)

# ---- final mux: subtitles + CTA drawtext + audio ----
final = os.path.join(BUILD, OUT_NAME)
ass = os.path.join(BUILD, "captions.ass")
vf = (
    f"[0:v]subtitles={ass}:fontsdir={FONTS_DIR},"
    f"drawtext=fontfile={BOLD_FONT}:"
    "text='guide.a2hlabs.com':fontsize=64:fontcolor=white:"
    "borderw=2:bordercolor=black@0.8:box=1:boxcolor=black@0.55:boxborderw=24:"
    f"x=(w-text_w)/2:y=1700:enable='between(t,{CTA_START:.2f},{TOTAL:.2f})':"
    f"alpha='if(lt(t,{CTA_START:.2f}),0,min(1,(t-{CTA_START:.2f})))'[v]"
)
run(["ffmpeg", "-y", "-i", video_only, "-i", os.path.join(BUILD, "audio.m4a"),
     "-filter_complex", vf, "-map", "[v]", "-map", "1:a",
     "-c:v", "libx264", "-crf", "18", "-preset", "medium",
     "-c:a", "aac", "-b:a", "192k", "-movflags", "+faststart",
     "-t", f"{TOTAL:.2f}", final])
print("FINAL:", final, "duration:", probe_dur(final), flush=True)
