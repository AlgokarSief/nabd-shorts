# -*- coding: utf-8 -*-
"""مسارات وألوان وإعدادات مشتركة لبرنامج نبض شورتس."""
from __future__ import annotations

import json
import os
import re
import shutil
import subprocess
import sys

APP_NAME = "نبض شورتس"
APP_NAME_EN = "Nabd Shorts"
APP_VERSION = "1.0.2"

# ------------------------------------------------------------------ ألوان
C_BG = "#0E1117"
C_SIDEBAR = "#0A0D13"
C_CARD = "#151A23"
C_CARD_HI = "#1A212C"
C_LINE = "#232B38"
C_TEXT = "#E9EEF6"
C_MUTED = "#8B95A7"
C_DIM = "#5D6779"
C_ACCENT = "#2DD4BF"
C_ACCENT_2 = "#F5A524"
C_DANGER = "#F05252"
C_OK = "#34D399"

W, H = 1080, 1920  # مقاس الشورت


def L(x) -> str:
    """يعزل الرقم في اتجاه LTR جوه جملة عربي."""
    return "\u2066" + str(x) + "\u2069"


def human_size(n: float) -> str:
    if n >= 1024 ** 3:
        return L(f"{n / 1024 ** 3:.1f}") + " جيجا"
    return L(f"{n / 1024 ** 2:.0f}") + " ميجا"


def human_dur(sec: float) -> str:
    sec = max(0, int(round(sec)))
    m, s = divmod(sec, 60)
    if m >= 60:
        h, m = divmod(m, 60)
        return L(f"{h}:{m:02d}:{s:02d}")
    return L(f"{m}:{s:02d}")


# ------------------------------------------------------------------ مسارات
def is_frozen() -> bool:
    return bool(getattr(sys, "frozen", False))


def res_dir() -> str:
    if is_frozen():
        return getattr(sys, "_MEIPASS", os.path.dirname(sys.executable))
    return os.path.dirname(os.path.dirname(os.path.abspath(__file__)))


def app_dir() -> str:
    if is_frozen():
        return os.path.dirname(sys.executable)
    return os.path.dirname(os.path.dirname(os.path.abspath(__file__)))


def fonts_dir() -> str:
    for c in (os.path.join(res_dir(), "fonts"), os.path.join(app_dir(), "fonts")):
        if os.path.isdir(c):
            return c
    return res_dir()


def app_data_dir() -> str:
    if os.name == "nt":
        base = os.environ.get("APPDATA") or os.path.expanduser("~")
        p = os.path.join(base, "NabdShorts")
    else:
        base = os.environ.get("XDG_CONFIG_HOME") or os.path.expanduser("~/.config")
        p = os.path.join(base, "nabd-shorts")
    os.makedirs(p, exist_ok=True)
    return p


def default_model_dir() -> str:
    """مكان النموذج: على ويندوز أول درايف غير C فيه مساحة (الـ C عنده مليان)."""
    if os.name == "nt":
        for letter in "DEFGHIJ":
            root = f"{letter}:\\"
            if not os.path.exists(root):
                continue
            try:
                free = shutil.disk_usage(root).free
            except OSError:
                continue
            if free > 8 * 1024 ** 3:
                return os.path.join(root, "NabdShorts", "models")
        base = os.environ.get("LOCALAPPDATA") or os.path.expanduser("~")
        return os.path.join(base, "NabdShorts", "models")
    return os.path.join(app_data_dir(), "models")


def default_output_dir() -> str:
    home = os.path.expanduser("~")
    vids = os.path.join(home, "Videos")
    if not os.path.isdir(vids):
        vids = home
    return os.path.join(vids, "NabdShorts")


def default_threads() -> int:
    n = os.cpu_count() or 4
    return max(4, min(16, n - 2))


# ------------------------------------------------------------------ إعدادات
DEFAULTS = {
    "model_dir": "",
    "model_key": "accurate",
    "output_dir": "",
    "voice": "male",
    "rate": 0,
    "threads": 0,
    "caption_size": 88,
    "mode": "blur",
}


def settings_path() -> str:
    return os.path.join(app_data_dir(), "settings.json")


def load_settings() -> dict:
    s = dict(DEFAULTS)
    try:
        with open(settings_path(), "r", encoding="utf-8") as f:
            s.update(json.load(f))
    except Exception:
        pass
    if not s.get("model_dir"):
        s["model_dir"] = default_model_dir()
    if not s.get("output_dir"):
        s["output_dir"] = default_output_dir()
    if not s.get("threads"):
        s["threads"] = default_threads()
    return s


def save_settings(s: dict) -> None:
    try:
        with open(settings_path(), "w", encoding="utf-8") as f:
            json.dump(s, f, ensure_ascii=False, indent=2)
    except Exception:
        pass


# ------------------------------------------------------------------ ffmpeg
_FFMPEG = None


def ffmpeg_exe() -> str:
    global _FFMPEG
    if _FFMPEG:
        return _FFMPEG
    cands = []
    if is_frozen():
        cands += [os.path.join(app_dir(), "ffmpeg.exe"), os.path.join(res_dir(), "ffmpeg.exe")]
    try:
        import imageio_ffmpeg

        cands.append(imageio_ffmpeg.get_ffmpeg_exe())
    except Exception:
        pass
    cands.append(shutil.which("ffmpeg") or "")
    for c in cands:
        if c and os.path.exists(c):
            _FFMPEG = c
            return c
    raise RuntimeError("في ملف ناقص في البرنامج. نزّل البرنامج تاني.")


def run(cmd, timeout=None, cwd=None):
    flags = 0
    if os.name == "nt":
        flags = getattr(subprocess, "CREATE_NO_WINDOW", 0)
    p = subprocess.run(
        cmd,
        capture_output=True,
        timeout=timeout,
        cwd=cwd,
        creationflags=flags,
        text=True,
        encoding="utf-8",
        errors="replace",
    )
    return p.returncode, p.stdout or "", p.stderr or ""


def probe(path: str) -> dict:
    """مدة وأبعاد الملف من غير ffprobe."""
    d = {"duration": 0.0, "width": 0, "height": 0, "fps": 0.0, "audio": False}
    try:
        _, _, err = run([ffmpeg_exe(), "-hide_banner", "-i", path])
    except Exception:
        return d
    m = re.search(r"Duration:\s*(\d+):(\d+):(\d+(?:\.\d+)?)", err)
    if m:
        d["duration"] = int(m.group(1)) * 3600 + int(m.group(2)) * 60 + float(m.group(3))
    m = re.search(r"Video:.*?(\d{2,5})x(\d{2,5})", err)
    if m:
        d["width"], d["height"] = int(m.group(1)), int(m.group(2))
    m = re.search(r"(\d+(?:\.\d+)?)\s*fps", err)
    if m:
        d["fps"] = float(m.group(1))
    d["audio"] = "Audio:" in err
    return d
