#!/usr/bin/env python3
"""Stage 1: end card, ASS captions, assembled audio for the Finding 01 60s Short v3.

v3 = question FIRST, then intro, with 0.7s silent breathing pauses after the
question, the intro, the rooster analogy, and the fix.

Writes into build/:
  endcard.png   1080x1920 end card (PIL, generated — not committed)
  captions.ass  burned-in captions (from transcript JSONs + two manual lines)
  audio.m4a     assembled voiceover with silence pauses
"""
import json, os, subprocess, sys

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from short_config import EP, IMAGES, BUILD, ENTRIES, TOTAL, CTA_START
from fonts import pick_font_pair, caption_font, DEJAVU_LINUX, NOTO_LINUX

os.makedirs(BUILD, exist_ok=True)


def run(cmd, **kw):
    print("+", " ".join(cmd), flush=True)
    subprocess.run(cmd, check=True, **kw)


def fmt_time(t):
    t = max(0.0, t)
    h = int(t // 3600); m = int((t % 3600) // 60); s = t % 60
    return f"{h}:{m:02d}:{s:05.2f}"


# ============ 1. End card (1080x1920 PNG, PIL) ============
from PIL import Image, ImageDraw, ImageFont

BG = (22, 19, 15)          # dark warm charcoal
INK = (245, 239, 230)      # warm off-white
GOLD = (212, 175, 105)     # muted gold accent
card = Image.new("RGB", (1080, 1920), BG)
d = ImageDraw.Draw(card)
bold_path, regular_path, _family = pick_font_pair([DEJAVU_LINUX, NOTO_LINUX])
if bold_path is None:
    print("WARNING: no system font found (looked for DejaVu/Noto on Linux, "
          "Arial/DejaVu on macOS; set KYA_FONT to point at a font file or "
          "directory) — using PIL default font", flush=True)
    f_title = ImageFont.load_default()
    f_sub = ImageFont.load_default()
else:
    f_title = ImageFont.truetype(bold_path, 76)
    f_sub = ImageFont.truetype(regular_path, 42)

avatar = Image.open(os.path.join(IMAGES, "mei-avatar.png")).convert("RGBA")
aw = 620
ah = int(aw * avatar.height / avatar.width)
avatar = avatar.resize((aw, ah), Image.LANCZOS)
card.paste(avatar, ((1080 - aw) // 2, 400), avatar)


def center_text(y, text, font, fill):
    bbox = d.textbbox((0, 0), text, font=font)
    w = bbox[2] - bbox[0]
    d.text(((1080 - w) // 2, y), text, font=font, fill=fill)


center_text(1120, "Know Your AI", f_title, GOLD)
center_text(1230, "Finding 01  ·  I Have No Sense of Time", f_sub, INK)
# thin gold rule under the title block
d.line([(340, 1340), (740, 1340)], fill=GOLD, width=3)
center_text(1400, "A Field Guide for Humans", f_sub, (180, 170, 150))
center_text(1460, "Who Work with AI", f_sub, (180, 170, 150))
# NOTE: the URL itself is overlaid by drawtext in the final pass at y=1700,
# so it stays in exactly the same place over scene7d and over this card.
card.save(os.path.join(BUILD, "endcard.png"))
print("endcard.png written", flush=True)

# ============ 2. ASS captions ============
events = []
for e in ENTRIES:
    if e[0] != "audio":
        continue
    _, f, s0, s1, bstart, c0, c1, tnum = e
    if tnum is None:
        continue
    words = json.load(open(os.path.join(EP, f"transcript-s{tnum}.json")))
    ws = []
    for w in words:
        # start-based: a word belongs to this slice only if it STARTS inside
        # the caption range (a straddling word from a dropped sentence must
        # never leak into the captions).
        if w["start"] < c0 - 0.05 or w["start"] > c1 + 0.05:
            continue
        ws.append((w["text"], w["start"] - s0 + bstart, w["end"] - s0 + bstart))
    groups = []
    cur, cur_start, cur_end = [], None, None
    for text, st, en in ws:
        if cur and (len(" ".join(cur)) + 1 + len(text) > 40 or (en - cur_start) > 3.5):
            groups.append((" ".join(cur), cur_start, cur_end))
            cur, cur_start, cur_end = [], None, None
        if cur_start is None:
            cur_start = st
        cur.append(text)
        cur_end = en
        if text.endswith((".", "!", "?")):
            groups.append((" ".join(cur), cur_start, cur_end))
            cur, cur_start, cur_end = [], None, None
    if cur:
        groups.append((" ".join(cur), cur_start, cur_end))
    for text, st, en in groups:
        events.append((max(0.0, st - 0.05), en + 0.25, text))

# manual captions for the two new VO lines (no word timings):
# Q runs through its following pause (ends when the intro starts at 3.53).
# CTA splits at the measured inter-sentence pause (file 2.83-3.13s -> 2.98s).
events.append((0.00, 3.53, "Ever notice your AI has no idea what time it is?"))
events.append((38.43, 38.43 + 2.98, "Want to know what else your AI can't explain about itself?"))
events.append((38.43 + 2.98, 42.89, "Watch my full video."))

events.sort()
fixed = []
for i, (st, en, text) in enumerate(events):
    if i + 1 < len(events):
        en = min(en, events[i + 1][0] - 0.05)
    en = min(en, TOTAL)
    if en > st + 0.15:
        fixed.append((st, en, text))
print(f"caption events: {len(fixed)}")
for st, en, text in fixed:
    print(f"  {st:6.2f} -> {en:6.2f}  {text}")

# The caption font is the one stage2 resolves for ffmpeg (Noto preferred,
# DejaVu fallback), so the ASS style name and stage2's fontsdir always agree.
# On Linux with Noto installed this is still "Noto Sans", as before.
_fonts_dir, _bold_font, caption_family = caption_font()
if caption_family is None:
    caption_family = "Noto Sans"  # stage2 will fail loudly without a font
ass = f"""[Script Info]
ScriptType: v4.00+
PlayResX: 1080
PlayResY: 1920
ScaledBorderAndShadow: yes

[V4+ Styles]
Format: Name, Fontname, Fontsize, PrimaryColour, SecondaryColour, OutlineColour, BackColour, Bold, Italic, Underline, StrikeOut, ScaleX, ScaleY, Spacing, Angle, BorderStyle, Outline, Shadow, Alignment, MarginL, MarginR, MarginV, Encoding
Style: Default,{caption_family},56,&H00FFFFFF,&H00FFFFFF,&H00000000,&H80000000,1,0,0,0,100,100,0,0,1,2,1,2,80,80,300,1

[Events]
Format: Layer, Start, End, Style, Name, MarginL, MarginR, MarginV, Effect, Text
"""
for st, en, text in fixed:
    safe = text.replace("{", "").replace("}", "")
    ass += f"Dialogue: 0,{fmt_time(st)},{fmt_time(en)},Default,,0,0,0,,{safe}\n"

with open(os.path.join(BUILD, "captions.ass"), "w") as fh:
    fh.write(ass)
print("captions.ass written", flush=True)

# ============ 3. Audio: trim slices, fade edges, concat with silence pauses ============
inputs = []
filt = []
for i, e in enumerate(ENTRIES):
    if e[0] == "pause":
        inputs += ["-t", f"{e[1]:.2f}", "-f", "lavfi", "-i",
                   "anullsrc=r=44100:cl=stereo"]
        filt.append(f"[{i}:a]asetpts=PTS-STARTPTS[a{i}]")
    else:
        _, f, s0, s1, bstart, c0, c1, tnum = e
        inputs += ["-i", os.path.join(EP, f)]
        dur = s1 - s0
        filt.append(
            f"[{i}:a]atrim=start={s0:.2f}:end={s1:.2f},asetpts=PTS-STARTPTS,"
            f"afade=t=in:st=0:d=0.05,afade=t=out:st={dur - 0.05:.2f}:d=0.05[a{i}]"
        )
concat_ins = "".join(f"[a{i}]" for i in range(len(ENTRIES)))
filt.append(f"{concat_ins}concat=n={len(ENTRIES)}:v=0:a=1,apad=whole_dur={TOTAL:.2f},atrim=0:{TOTAL:.2f}[aout]")
cmd = (["ffmpeg", "-y"] + inputs +
       ["-filter_complex", ";".join(filt), "-map", "[aout]",
        "-c:a", "aac", "-b:a", "192k", os.path.join(BUILD, "audio.m4a")])
run(cmd)
print("audio.m4a written", flush=True)
print("TOTAL =", TOTAL, "CTA_START =", CTA_START)
