# -*- coding: utf-8 -*-
"""تحميل وتشغيل محرك whisper.cpp لتحويل الكلام المكتوب في الفيديو لنص."""
from __future__ import annotations

import json
import os
import re
import subprocess
import sys
import urllib.request
import zipfile

from . import config

WHISPER_BUILD = "b5907"
ENGINE_URL = (
    f"https://github.com/ggml-org/whisper.cpp/releases/download/{WHISPER_BUILD}/whisper-bin-x64.zip"
)

MODELS = {
    "egyptian": {
        "file": "ggml-ar-turbo-q5_0.bin",
        "urls": [
            "https://github.com/AlgokarSief/nabd-shorts/releases/download/models-v1/ggml-ar-turbo-q5_0.bin",
            "https://huggingface.co/JoaoZaokk/whisper-large-v3-turbo-arabic-dialectal-v2-ggml/resolve/main/ggml-whisper-large-v3-turbo-arabic-dialectal-v2-q5_0.bin",
        ],
        "bytes": 574041195,
        "label": "مصري — 574 ميجا",
        "hint": "مدرّب على اللهجة المصرية، أدق في الكلام العامي",
    },
    "fast": {
        "file": "ggml-small-q5_1.bin",
        "url": "https://huggingface.co/ggerganov/whisper.cpp/resolve/main/ggml-small-q5_1.bin",
        "bytes": 190085487,
        "label": "سريع — 190 ميجا",
        "hint": "أسرع ٣ مرات، دقة أقل شوية",
    },
    "accurate": {
        "file": "ggml-large-v3-turbo-q5_0.bin",
        "url": "https://huggingface.co/ggerganov/whisper.cpp/resolve/main/ggml-large-v3-turbo-q5_0.bin",
        "bytes": 574041195,
        "label": "دقيق — 574 ميجا",
        "hint": "أبطأ، بيفهم العامية المصرية أحسن",
    },
}

PROMPT = (
    "الكلام باللهجة المصرية العامية. شورتس، كابشن، فيديو، مونتاج، لينك في الوصف، "
    "اشترك في القناة، جيمنج، كارت شاشة، بروسيسور."
)

LANGS = {"ar": "عربي", "en": "إنجليزي", "auto": "تلقائي"}


class ASRError(RuntimeError):
    pass


def engine_dir(model_dir: str) -> str:
    return os.path.join(model_dir, "whisper")


def find_cli(model_dir: str) -> str:
    """يدوّر على whisper-cli جوه فولدر المحرك."""
    env = os.environ.get("NABD_WHISPER_CLI")
    if env and os.path.exists(env):
        return env
    root = engine_dir(model_dir)
    names = {"whisper-cli.exe", "whisper-cli"}
    if not os.path.isdir(root):
        return ""
    for dirpath, _dirnames, filenames in os.walk(root):
        for fn in filenames:
            if fn.lower() in names:
                return os.path.join(dirpath, fn)
    return ""


def model_path(model_dir: str, key: str) -> str:
    return os.path.join(model_dir, MODELS.get(key, MODELS["egyptian"])["file"])


def has_model(model_dir: str, key: str) -> bool:
    p = model_path(model_dir, key)
    if not os.path.exists(p):
        return False
    want = MODELS.get(key, MODELS["egyptian"])["bytes"]
    return abs(os.path.getsize(p) - want) < 1024 * 1024


def ready(model_dir: str, key: str) -> bool:
    return bool(find_cli(model_dir)) and has_model(model_dir, key)


def _download(url: str, dest: str, on_progress=None, label: str = ""):
    os.makedirs(os.path.dirname(dest), exist_ok=True)
    tmp = dest + ".part"
    req = urllib.request.Request(url, headers={"User-Agent": "NabdShorts/1.0"})
    with urllib.request.urlopen(req, timeout=60) as r, open(tmp, "wb") as f:
        total = int(r.headers.get("Content-Length") or 0)
        done = 0
        while True:
            chunk = r.read(1024 * 512)
            if not chunk:
                break
            f.write(chunk)
            done += len(chunk)
            if on_progress and total:
                on_progress(int(done * 100 / total), label)
    os.replace(tmp, dest)
    return dest


def ensure_engine(model_dir: str, on_progress=None):
    if find_cli(model_dir):
        return find_cli(model_dir)
    zip_path = os.path.join(model_dir, "whisper-engine.zip")
    if on_progress:
        on_progress(0, "بينزّل ملف تفريغ الكلام…")
    _download(ENGINE_URL, zip_path, on_progress, "بينزّل ملف تفريغ الكلام…")
    root = engine_dir(model_dir)
    os.makedirs(root, exist_ok=True)
    with zipfile.ZipFile(zip_path) as z:
        z.extractall(root)
    try:
        os.remove(zip_path)
    except OSError:
        pass
    cli = find_cli(model_dir)
    if not cli:
        raise ASRError("الملف ناقص. جرّب تنزّله تاني من الإعدادات.")
    if os.name != "nt":
        try:
            os.chmod(cli, 0o755)
        except OSError:
            pass
    return cli


def ensure_model(model_dir: str, key: str, on_progress=None):
    if has_model(model_dir, key):
        return model_path(model_dir, key)
    info = MODELS.get(key, MODELS["egyptian"])
    label = f"بينزّل ملف تفريغ الكلام — {info['label']}…"
    if on_progress:
        on_progress(0, label)
    path = model_path(model_dir, key)
    urls = info.get("urls") or [info["url"]]
    last = None
    for url in urls:
        try:
            _download(url, path, on_progress, label)
            if has_model(model_dir, key):
                return path
            last = ASRError("الملف اللي اتنزل مش كامل. جرّب تنزّله تاني.")
        except Exception as exc:  # noqa: BLE001
            last = exc
            continue
    raise last if isinstance(last, Exception) else ASRError("التنزيل فشل. جرّب تاني.")


def ensure_all(model_dir: str, key: str, on_progress=None):
    os.makedirs(model_dir, exist_ok=True)
    ensure_engine(model_dir, on_progress)
    ensure_model(model_dir, key, on_progress)
    return True


def transcribe(
    model_dir: str,
    key: str,
    audio_path: str,
    workdir: str,
    threads: int = 8,
    lang: str = "ar",
    on_progress=None,
):
    cli = find_cli(model_dir)
    if not cli:
        raise ASRError("ملف تفريغ الكلام مش موجود. نزّله من الإعدادات الأول.")
    model = model_path(model_dir, key)
    if not has_model(model_dir, key):
        raise ASRError("ملف تفريغ الكلام مش موجود. نزّله من الإعدادات الأول.")

    out_base = os.path.join(workdir, "asr")
    cmd = [
        cli, "-m", model, "-l", lang, "-t", str(threads),
        "-ml", "40", "-sow", "--prompt", PROMPT,
        "-oj", "-of", out_base, "-pp", audio_path,
    ]
    err_path = os.path.join(workdir, "asr.err")
    with open(err_path, "w+", encoding="utf-8", errors="replace") as errf:
        p = subprocess.Popen(
            cmd,
            stdout=subprocess.PIPE,
            stderr=subprocess.STDOUT,
            cwd=workdir,
            text=True,
            encoding="utf-8",
            errors="replace",
            creationflags=getattr(subprocess, "CREATE_NO_WINDOW", 0) if os.name == "nt" else 0,
        )
        assert p.stdout is not None
        for line in p.stdout:
            m = re.search(r"progress\s*=\s*(\d+)%", line)
            if m and on_progress:
                on_progress(int(m.group(1)))
        code = p.wait()
        errf.seek(0)
        log = errf.read()
    if code != 0:
        print(" | ".join(log.strip().splitlines()[-3:]), file=sys.stderr)
        raise ASRError("سماع الفيديو وقف. جرّب تاني.")

    json_path = out_base + ".json"
    if not os.path.exists(json_path):
        raise ASRError("مفيش كلام اتكتب من الفيديو. جرّب فيديو فيه صوت واضح.")
    with open(json_path, "r", encoding="utf-8") as f:
        data = json.load(f)

    segs = []
    for s in data.get("transcription", []):
        off = s.get("offsets") or {}
        start = float(off.get("from", 0)) / 1000.0
        end = float(off.get("to", 0)) / 1000.0
        text = " ".join((s.get("text") or "").split())
        if not text or end <= start:
            continue
        segs.append({"start": start, "end": end, "text": text})
    return segs


def captions_from_segments(segs):
    """مقاطع التفريغ -> كابشن قصير مناسب للشورت."""
    from . import ass

    caps = []
    for s in segs:
        caps += ass.split_segment(s["start"], s["end"], s["text"])
    return caps
