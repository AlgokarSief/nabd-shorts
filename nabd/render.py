# -*- coding: utf-8 -*-
"""الرندر: خلفيات، تجميع الصوت، حرق الكابشن، وقص اللقطات — كله بـ ffmpeg."""
from __future__ import annotations

import os
import shutil
import subprocess
import sys
import tempfile
import wave

from . import ass, config


class RenderError(RuntimeError):
    pass


# ------------------------------------------------------------------ أدوات
def _flags():
    if os.name == "nt":
        return getattr(subprocess, "CREATE_NO_WINDOW", 0)
    return 0


def run_ffmpeg(args, total=None, on_progress=None, cwd=None):
    """يشغّل ffmpeg، ولو فيه مدة معروفة يبلّغ نسبة التقدم."""
    cmd = [config.ffmpeg_exe(), "-hide_banner", "-nostats", "-y"] + args
    if total and total > 0:
        cmd = cmd[:-1] + ["-progress", "pipe:1", cmd[-1]]
    err_path = os.path.join(cwd or tempfile.gettempdir(), "ff.err")
    with open(err_path, "w+", encoding="utf-8", errors="replace") as errf:
        p = subprocess.Popen(
            cmd,
            stdout=subprocess.PIPE,
            stderr=errf,
            cwd=cwd,
            creationflags=_flags(),
            text=True,
            encoding="utf-8",
            errors="replace",
        )
        last = -1
        if p.stdout is not None:
            for line in p.stdout:
                line = line.strip()
                if line.startswith("out_time_ms=") and total:
                    try:
                        ms = int(line.split("=", 1)[1])
                    except ValueError:
                        continue
                    pct = max(0, min(99, int(ms / 1e6 / total * 100)))
                    if pct != last:
                        last = pct
                        if on_progress:
                            on_progress(pct)
            p.stdout.close()
        code = p.wait()
        errf.seek(0)
        err = errf.read()
    if code != 0:
        tail = "\n".join([ln for ln in err.strip().splitlines() if ln.strip()][-6:])
        print("ffmpeg:", tail or f"exit {code}", file=sys.stderr)
        raise RenderError("مش قادر يخلّص الفيديو. جرّب تاني، ولو المشكلة فضلت جرّب فيديو تاني.")
    return True


def _copy_fonts(dest: str) -> str:
    """نسخة من الخطوط جنب ملف الكابشن عشان libass يلاقيها."""
    d = os.path.join(dest, "fonts")
    os.makedirs(d, exist_ok=True)
    src = config.fonts_dir()
    for name in os.listdir(src):
        if name.lower().endswith((".ttf", ".otf")):
            target = os.path.join(d, name)
            if not os.path.exists(target):
                shutil.copyfile(os.path.join(src, name), target)
    return d


def _hex(c: str):
    c = c.lstrip("#")
    return tuple(int(c[i:i + 2], 16) for i in (0, 2, 4))


def make_gradient(path: str, w: int = 1300, h: int = 2300) -> str:
    """خلفية داكنة بتدرّج ووهج فيروزي — ستايل البرنامج."""
    from PIL import Image, ImageDraw, ImageFilter

    top, bot = _hex("#0A0F17"), _hex("#16202D")
    img = Image.new("RGB", (w, h))
    d = ImageDraw.Draw(img)
    for y in range(h):
        t = y / max(1, h - 1)
        d.line([(0, y), (w, y)], fill=tuple(int(top[i] + (bot[i] - top[i]) * t) for i in range(3)))

    def blob(cx, cy, rx, ry, color, peak, blur):
        m = Image.new("L", (w, h), 0)
        md = ImageDraw.Draw(m)
        steps = 26
        for i in range(steps, 0, -1):
            f = i / steps
            md.ellipse(
                [cx - rx * f, cy - ry * f, cx + rx * f, cy + ry * f],
                fill=int(peak * (1 - f) ** 1.35),
            )
        m = m.filter(ImageFilter.GaussianBlur(blur))
        img.paste(Image.new("RGB", (w, h), _hex(color)), (0, 0), m)

    blob(int(w * 0.5), int(h * 0.20), int(w * 0.95), int(h * 0.30), "#2DD4BF", 96, 90)
    blob(int(w * 0.12), int(h * 0.78), int(w * 0.7), int(h * 0.26), "#2563EB", 46, 110)
    blob(int(w * 0.9), int(h * 0.55), int(w * 0.6), int(h * 0.22), "#0F766E", 40, 110)

    # فينييت على الأطراف
    v = Image.new("L", (w, h), 0)
    vd = ImageDraw.Draw(v)
    vd.rectangle([0, 0, w, h], fill=120)
    vd.ellipse([-int(w * 0.25), -int(h * 0.12), int(w * 1.25), int(h * 1.12)], fill=0)
    v = v.filter(ImageFilter.GaussianBlur(120))
    img.paste(Image.new("RGB", (w, h), (0, 0, 0)), (0, 0), v)

    img.save(path, "PNG")
    return path


def prepare_image(src: str, path: str, w: int = 1300, h: int = 2300) -> str:
    from PIL import Image, ImageOps

    img = Image.open(src).convert("RGB")
    img = ImageOps.fit(img, (w, h), method=Image.LANCZOS)
    img.save(path, "PNG")
    return path


# ------------------------------------------------------------------ صوت
def build_master_audio(mp3_paths, workdir: str, gap: float = 0.22, sr: int = 24000):
    """يحوّل السطور لـ wav ويلزّقها بفواصل صغيرة. يرجع (path, [(t0,t1)], total)."""
    frames = []
    timeline = []
    t = 0.0
    for i, mp3 in enumerate(mp3_paths):
        wav = os.path.join(workdir, f"a{i:03d}.wav")
        run_ffmpeg(["-v", "error", "-i", mp3, "-ac", "1", "-ar", str(sr), "-c:a", "pcm_s16le", wav])
        w = wave.open(wav, "rb")
        n = w.getnframes()
        data = w.readframes(n)
        w.close()
        dur = n / float(sr)
        timeline.append((t, t + dur))
        frames.append(data)
        if i < len(mp3_paths) - 1:
            frames.append(b"\x00\x00" * int(sr * gap))
            t += dur + gap
        else:
            t += dur
    tail = b"\x00\x00" * int(sr * 0.6)
    frames.append(tail)
    total = t + 0.6
    master = os.path.join(workdir, "master.wav")
    out = wave.open(master, "wb")
    out.setnchannels(1)
    out.setsampwidth(2)
    out.setframerate(sr)
    for f in frames:
        out.writeframes(f)
    out.close()
    return master, timeline, total


# ------------------------------------------------------------------ كابشن
def _caption_args(workdir: str, size: int):
    fonts = _copy_fonts(workdir)
    return f"subtitles=cap.ass:fontsdir={os.path.basename(fonts)}", fonts


def _write_ass(captions, workdir: str, size: int):
    path = os.path.join(workdir, "cap.ass")
    ass.build_ass(captions, path, size=size)
    return path


def _fit_chain() -> str:
    """الفيديو الحاد: يتظبّط جوّه 1080×1920 بنسبته الأصلية، والأبعاد تفضل زوجية."""
    return (
        "scale=1080:1920:force_original_aspect_ratio=decrease:flags=lanczos,"
        "scale=trunc(iw/2)*2:trunc(ih/2)*2"
    )


def _vert_filter(mode: str, tail: str = "") -> str:
    """سلسلة فلاتر تحوّل أي فيديو لشورت 1080×1920.

    crop: قص كامل الشاشة (زوم).
    blur: خلفية مموّهة مكبّرة، وفوقها الفيديو الأصلي حاد في النص.
    """
    if mode == "crop":
        return (
            "scale=1080:1920:force_original_aspect_ratio=increase,"
            "crop=1080:1920,setsar=1,fps=30" + tail
        )
    return (
        "split=2[bga][fga];"
        "[bga]scale=1080:1920:force_original_aspect_ratio=increase,crop=1080:1920,"
        "gblur=sigma=26,eq=brightness=-0.16:saturation=0.92[bgb];"
        "[fga]" + _fit_chain() + "[fgb];"
        "[bgb][fgb]overlay=(W-w)/2:(H-h)/2,setsar=1,fps=30" + tail
    )


# ------------------------------------------------------------------ رندر
def render_script(
    lines,
    voice_key: str,
    rate: int,
    bg_kind: str,
    bg_file: str,
    out_path: str,
    size: int = 96,
    on_progress=None,
):
    """سكريبت -> صوت + كابشن + فيديو."""
    from . import tts

    def step(pct, msg):
        if on_progress:
            on_progress(pct, msg)

    work = tempfile.mkdtemp(prefix="nabd_script_")
    step(4, "بيحوّل الكلام لصوت…")
    synths = tts.synth_lines(
        lines,
        voice_key,
        rate,
        os.path.join(work, "tts"),
        on_progress=lambda i, n: step(4 + int(30 * i / max(1, n)), f"بيجهّز الصوت {i} من {n}"),
    )
    step(36, "بيجمّع الصوت…")
    mp3s = [p for p, _ in synths]
    master, timeline, total = build_master_audio(mp3s, work)

    captions = []
    for (path, words), (t0, t1), text in zip(synths, timeline, lines):
        if words:
            w2 = [(w[0], t0 + w[1], t0 + w[2]) for w in words]
            captions += ass.chunk_words(w2)
        else:
            captions += ass.split_segment(t0, t1, text)
    _write_ass(captions, work, size)

    step(42, "بيعمل الفيديو…")
    if bg_kind == "video" and bg_file and os.path.exists(bg_file):
        vf = _vert_filter("crop", ",subtitles=cap.ass:fontsdir=fonts")
        args = [
            "-stream_loop", "-1", "-i", os.path.abspath(bg_file),
            "-i", os.path.abspath(master),
            "-filter_complex", f"[0:v]{vf}[v]",
            "-map", "[v]", "-map", "1:a",
            "-c:v", "libx264", "-preset", "veryfast", "-crf", "20", "-pix_fmt", "yuv420p",
            "-c:a", "aac", "-b:a", "192k", "-movflags", "+faststart",
            "-shortest", "-t", f"{total:.2f}", os.path.abspath(out_path),
        ]
    else:
        if bg_kind == "image" and bg_file and os.path.exists(bg_file):
            bg = prepare_image(bg_file, os.path.join(work, "bg.png"))
        else:
            bg = make_gradient(os.path.join(work, "bg.png"))
        _copy_fonts(work)
        vf = (
            "crop=1080:1920:x='(in_w-1080)/2+14*sin(t/7)':y='(in_h-1920)/2+10*cos(t/9)',"
            "setsar=1,fps=30,subtitles=cap.ass:fontsdir=fonts"
        )
        args = [
            "-loop", "1", "-framerate", "30", "-i", bg,
            "-i", os.path.abspath(master),
            "-filter_complex", f"[0:v]{vf}[v]",
            "-map", "[v]", "-map", "1:a",
            "-c:v", "libx264", "-preset", "veryfast", "-crf", "20", "-pix_fmt", "yuv420p",
            "-c:a", "aac", "-b:a", "192k", "-movflags", "+faststart",
            "-shortest", "-t", f"{total:.2f}", os.path.abspath(out_path),
        ]
    os.makedirs(os.path.dirname(os.path.abspath(out_path)), exist_ok=True)
    run_ffmpeg(
        args,
        total=total,
        on_progress=lambda p: step(42 + int(56 * p / 100), "بيرندر الفيديو…"),
        cwd=work,
    )
    step(100, "خلص")
    return out_path, total


def render_captioned_video(
    src: str,
    captions,
    out_path: str,
    mode: str = "blur",
    size: int = 96,
    duration: float | None = None,
    on_progress=None,
):
    """فيديو + كابشن محروق -> شورت 1080×1920."""
    work = tempfile.mkdtemp(prefix="nabd_cap_")
    _write_ass(captions, work, size)
    _copy_fonts(work)
    info = config.probe(src)
    total = duration or info["duration"] or 1.0

    vf = _vert_filter("crop" if mode == "crop" else "blur", ",subtitles=cap.ass:fontsdir=fonts")
    filt = f"[0:v]{vf}[v]"
    args = [
        "-i", os.path.abspath(src),
        "-filter_complex", filt,
        "-map", "[v]", "-map", "0:a?",
        "-c:v", "libx264", "-preset", "veryfast", "-crf", "20", "-pix_fmt", "yuv420p",
        "-c:a", "aac", "-b:a", "192k", "-movflags", "+faststart",
        os.path.abspath(out_path),
    ]
    os.makedirs(os.path.dirname(os.path.abspath(out_path)), exist_ok=True)
    run_ffmpeg(
        args,
        total=total,
        on_progress=(lambda p: on_progress(int(p))) if on_progress else None,
        cwd=work,
    )
    return out_path, total


def cut_clip(src: str, start: float, end: float, out_path: str, mode: str = "crop", on_progress=None):
    dur = max(0.5, end - start)
    vf = _vert_filter(mode)
    args = [
        "-ss", f"{start:.3f}", "-i", os.path.abspath(src), "-t", f"{dur:.3f}",
        "-vf", vf,
        "-c:v", "libx264", "-preset", "veryfast", "-crf", "20", "-pix_fmt", "yuv420p",
        "-c:a", "aac", "-b:a", "160k", "-movflags", "+faststart",
        os.path.abspath(out_path),
    ]
    os.makedirs(os.path.dirname(os.path.abspath(out_path)), exist_ok=True)
    run_ffmpeg(args, total=dur, on_progress=on_progress)
    return out_path, dur


def extract_frame(src: str, t: float, path: str, width: int = 360) -> str:
    args = [
        "-ss", f"{max(0.0, t):.3f}", "-i", os.path.abspath(src), "-frames:v", "1",
        "-vf", f"scale={width}:-2", "-q:v", "3", os.path.abspath(path),
    ]
    run_ffmpeg(args)
    return path


def extract_audio(src: str, path: str, sr: int = 16000) -> str:
    args = [
        "-v", "error", "-i", os.path.abspath(src), "-vn", "-ac", "1", "-ar", str(sr),
        "-c:a", "pcm_s16le", os.path.abspath(path),
    ]
    run_ffmpeg(args)
    return path
