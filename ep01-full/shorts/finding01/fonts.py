"""Cross-platform font resolution for the Finding 01 Short build.

Linux behavior is unchanged: the Linux candidates are tried first, in the
same order as before, so a rebuild on Linux picks exactly the same files
and stays byte-identical.

On macOS (sys.platform == "darwin") the search continues into the macOS
font locations. If nothing is found anywhere, pick_font_pair() returns
(None, None, None) and the caller falls back to PIL's default font
(stage1) or fails loudly (stage2 needs a real font for ffmpeg).

Env overrides (explicit paths, for unusual setups):
  KYA_FONT            a directory searched first, using the same filenames
                      as the preferred families, or "bold.ttf:regular.ttf"
                      (two existing files, separated by os.pathsep)
  KYA_FONT_BOLD / KYA_FONT_REGULAR
                      explicit bold / regular font files (both must exist)
  KYA_FONT_FAMILY     family name to report for an env-override pair
                      (default: derived from the bold filename)
"""
import os
import sys

# A font family: (bold file, regular file, family name for libass).
DEJAVU_LINUX = ("/usr/share/fonts/truetype/dejavu/DejaVuSans-Bold.ttf",
                "/usr/share/fonts/truetype/dejavu/DejaVuSans.ttf",
                "DejaVu Sans")
NOTO_LINUX = ("/usr/share/fonts/truetype/noto/NotoSans-Bold.ttf",
              "/usr/share/fonts/truetype/noto/NotoSans-Regular.ttf",
              "Noto Sans")

MACOS_FONT_DIRS = (
    "/System/Library/Fonts/Supplemental",
    "/Library/Fonts",
    os.path.expanduser("~/Library/Fonts"),
)


def _macos_families():
    """Font families in the macOS locations: Arial first, then DejaVu
    (Homebrew / user-installed, e.g. in ~/Library/Fonts)."""
    fams = []
    for d in MACOS_FONT_DIRS:
        fams.append((os.path.join(d, "Arial Bold.ttf"),
                     os.path.join(d, "Arial.ttf"), "Arial"))
        fams.append((os.path.join(d, "DejaVuSans-Bold.ttf"),
                     os.path.join(d, "DejaVuSans.ttf"), "DejaVu Sans"))
    return fams


def _family_from_filename(path):
    name = os.path.splitext(os.path.basename(path))[0]
    for suffix in (" Bold", "-Bold", "Bold"):
        if name.endswith(suffix):
            name = name[:-len(suffix)]
            break
    return name


def _env_pair(preferred):
    """(bold, regular, family) from the KYA_FONT* env vars, or None."""
    bold = os.environ.get("KYA_FONT_BOLD")
    regular = os.environ.get("KYA_FONT_REGULAR")
    if bold and regular and os.path.isfile(bold) and os.path.isfile(regular):
        return (bold, regular,
                os.environ.get("KYA_FONT_FAMILY") or _family_from_filename(bold))
    font = os.environ.get("KYA_FONT")
    if not font:
        return None
    if os.pathsep in font:
        parts = font.split(os.pathsep)
        if len(parts) == 2 and os.path.isfile(parts[0]) and os.path.isfile(parts[1]):
            return (parts[0], parts[1],
                    os.environ.get("KYA_FONT_FAMILY") or _family_from_filename(parts[0]))
        return None
    if os.path.isdir(font):
        for b, r, fam in preferred:
            cand = (os.path.join(font, os.path.basename(b)),
                    os.path.join(font, os.path.basename(r)), fam)
            if os.path.isfile(cand[0]) and os.path.isfile(cand[1]):
                return cand
    return None


def pick_font_pair(preferred):
    """First (bold, regular, family) whose files both exist, or (None, None, None).

    Search order: KYA_FONT* env override, then `preferred` (the caller's
    Linux candidates, in order), then the macOS font locations (macOS only).
    """
    env = _env_pair(preferred)
    if env is not None:
        return env
    candidates = list(preferred)
    if sys.platform == "darwin":
        candidates += _macos_families()
    for bold, regular, family in candidates:
        if os.path.isfile(bold) and os.path.isfile(regular):
            return bold, regular, family
    return None, None, None


def caption_font():
    """(fontsdir, bold file, family) for ffmpeg captions + drawtext.

    Noto preferred, DejaVu fallback — the same pick stage2 makes, so
    stage1's ASS style name and stage2's fontsdir always agree.
    Returns (None, None, None) when no font is found.
    """
    bold, _regular, family = pick_font_pair([NOTO_LINUX, DEJAVU_LINUX])
    if bold is None:
        return None, None, None
    return os.path.dirname(bold), bold, family
