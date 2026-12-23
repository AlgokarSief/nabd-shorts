# -*- coding: utf-8 -*-
"""اقتراح أحسن اللقطات من فيديو طويل.

بيرتّب اللقطات على أساس اللي بيخلي الشورت يتشاف فعلاً:
- صوت عالي ومفاجآت (صراخ، انفجارات، ضربات موسيقى).
- حركة على الشاشة وتغيير مشاهد.
- بعيد عن الفترات الثابتة (قوايم، شاشات تحميل، كلام من غير حركة).
- ميل للنص والتالت الأخير من الفيديو، لأن البداية غالبًا مقدمة.
"""
from __future__ import annotations

import array
import os
import re
import subprocess
import tempfile
import wave

from . import config, render


# ------------------------------------------------------------------ صوت
def _rms_curve(wav_path: str, win_sec: float = 0.25):
    w = wave.open(wav_path, "rb")
    sr = w.getframerate()
    n = w.getnframes()
    raw = w.readframes(n)
    w.close()
    a = array.array("h")
    a.frombytes(raw[: len(raw) - (len(raw) % 2)])
    win = max(1, int(sr * win_sec))
    out = []
    for i in range(0, len(a) - win + 1, win):
        seg = a[i:i + win]
        s = 0
        for v in seg:
            s += v * v
        out.append((s / win) ** 0.5)
    return out, sr, len(a) / float(sr)


def _smooth(vals, k: int = 8):
    if not vals:
        return vals
    out = []
    acc = 0.0
    q = []
    for v in vals:
        q.append(v)
        acc += v
        if len(q) > k:
            acc -= q.pop(0)
        out.append(acc / len(q))
    return out


def _onsets(rms):
    """قد إيه الصوت بيرتفع فجأة — ده اللي بيبان في الصراخ والانفجارات."""
    out = []
    prev = 0.0
    for v in rms:
        d = v - prev
        out.append(d if d > 0 else 0.0)
        prev = v
    return out


# ------------------------------------------------------------------ صورة
def _motion_curve(src: str, workdir: str, fps: float = 3.0, w: int = 160, h: int = 90):
    """حركة الشاشة لكل لقطة: متوسط الفرق بين كل فريم واللي قبله (0..1)."""
    cmd = [
        config.ffmpeg_exe(), "-hide_banner", "-v", "error",
        "-i", os.path.abspath(src),
        "-vf", f"fps={fps},scale={w}:{h},format=gray",
        "-f", "rawvideo", "-pix_fmt", "gray", "pipe:1",
    ]
    size = w * h
    out = []
    prev = None
    try:
        p = subprocess.Popen(
            cmd, stdout=subprocess.PIPE, stderr=subprocess.DEVNULL,
            creationflags=getattr(subprocess, "CREATE_NO_WINDOW", 0) if os.name == "nt" else 0,
        )
    except Exception:
        return []
    assert p.stdout is not None
    while True:
        buf = p.stdout.read(size)
        if not buf or len(buf) < size:
            break
        if prev is not None:
            diff = 0
            for i in range(0, size, 7):  # عيّنة من البكسلات، أسرع بكتير
                d = buf[i] - prev[i]
                diff += d if d >= 0 else -d
            out.append(diff / (size / 7) / 255.0)
        prev = buf
    p.stdout.close()
    try:
        p.wait(timeout=30)
    except Exception:
        p.kill()
    return out


def _scene_times(src: str, workdir: str, threshold: float = 0.3):
    txt = os.path.join(workdir, "scenes.txt")
    try:
        render.run_ffmpeg(
            [
                "-i", os.path.abspath(src), "-an",
                "-vf", f"select='gt(scene,{threshold})',metadata=print:file=scenes.txt",
                "-f", "null", "-",
            ],
            cwd=workdir,
        )
    except Exception:
        return []
    if not os.path.exists(txt):
        return []
    times = []
    with open(txt, "r", encoding="utf-8", errors="replace") as f:
        for line in f:
            m = re.search(r"pts_time:([0-9.]+)", line)
            if m:
                try:
                    times.append(float(m.group(1)))
                except ValueError:
                    pass
    return times


# ------------------------------------------------------------------ تجميع
def _mean(xs):
    return sum(xs) / len(xs) if xs else 0.0


def _top_mean(xs, frac=0.1):
    if not xs:
        return 0.0
    k = max(1, int(len(xs) * frac))
    return _mean(sorted(xs, reverse=True)[:k])


def analyze(src: str, target: float = 25.0, count: int = 5, on_progress=None, workdir: str | None = None):
    """يرجع أحسن اللقطات مرتّبة: start/end/score/thumb/preview."""
    def step(pct, msg=""):
        if on_progress:
            on_progress(pct, msg)

    work = workdir or tempfile.mkdtemp(prefix="nabd_hl_")
    step(4, "بيسمع الفيديو…")
    wav = os.path.join(work, "hl.wav")
    info = config.probe(src)
    try:
        if not info.get("audio"):
            raise RuntimeError("no audio")
        render.extract_audio(src, wav)
        rms, sr, total = _rms_curve(wav)
    except Exception:
        # فيديو من غير صوت: نمشي بالحركة لوحدها
        rms, sr = [], 16000
        total = float(info.get("duration") or 0)
    if total < 3:
        return []
    tick = 0.25
    has_audio = bool(rms)

    step(22, "بيشوف الحركة على الشاشة…")
    motion = _motion_curve(src, work)
    m_tick = 3.0  # نفس fps اللي فوق

    step(48, "بيدوّر على تغيّر المشاهد…")
    scenes = _scene_times(src, work)

    step(62, "بيرتّب أحسن اللقطات…")
    # تطبيع الصوت
    if has_audio:
        p90 = sorted(rms)[int(len(rms) * 0.9)] or 1.0
        energy = _smooth([min(1.0, v / p90) for v in rms], 4)
        onsets = _smooth(_onsets(rms), 2)
        on_p90 = sorted(onsets)[int(len(onsets) * 0.95)] or 1.0
        onsets = [min(1.0, v / on_p90) for v in onsets]
    else:
        n = int(total / tick) + 2
        energy = [0.0] * n
        onsets = [0.0] * n

    # تطبيع الحركة
    if motion:
        m_p90 = sorted(motion)[int(len(motion) * 0.9)] or 1.0
        motion = [min(1.0, v / m_p90) for v in motion]
        m_med = sorted(motion)[len(motion) // 2] or 0.05
    else:
        m_med = 0.05

    L = max(8.0, min(target, total))
    if total <= L:
        L = total
    step_sec = max(1.0, L / 4.0)
    cands = []
    t = 0.0
    while t + L <= total + 0.01:
        a, b = int(t / tick), int((t + L) / tick)
        seg = energy[a:b]
        if not seg:
            break
        ma, mb = int(t * m_tick), int((t + L) * m_tick)
        mseg = motion[ma:mb] if motion else []
        # الفترات الثابتة: الشاشة واقفة (قوايم، شاشات تحميل) — الصوت لوحده مش مقياس
        static = 0
        for i in range(ma, mb):
            mv = motion[i] if i < len(motion) else 0.0
            if mv < max(0.02, m_med * 0.35):
                static += 1
        static_frac = static / max(1, len(mseg)) if mseg else 0.5
        cuts = sum(1 for s in scenes if t <= s <= t + L)

        e_mean = _mean(seg)
        e_peak = _top_mean(seg, 0.1)
        o_mean = _mean(onsets[a:b])
        m_mean = _mean(mseg)

        m_peak = _top_mean(mseg, 0.15)
        if has_audio:
            score = (
                e_mean * 0.16
                + e_peak * 0.24
                + o_mean * 0.18
                + m_mean * 0.26
                + m_peak * 0.08
                + min(1.0, cuts / 8.0) * 0.08
            )
        else:
            score = m_mean * 0.58 + m_peak * 0.22 + min(1.0, cuts / 8.0) * 0.20
        score *= (1.0 - 0.8 * min(1.0, static_frac * 1.4))
        # ميل للنص والتالت الأخير: البداية غالبًا مقدمة
        pos = 0.86 + 0.26 * ((t + L) / total)
        score *= pos

        cands.append({
            "start": t, "end": t + L, "score": score, "scenes": cuts,
            "static": static_frac, "motion": m_mean, "energy": e_mean,
        })
        t += step_sec
    if not cands:
        return []

    cands.sort(key=lambda c: c["score"], reverse=True)
    picked = []
    gap = max(3.0, L * 0.5)
    spread = max(60.0, L * 3.0)  # مش أكتر من لقطتين من نفس الجزء
    for c in cands:
        if len(picked) >= count:
            break
        if all(c["end"] <= p["start"] + 1.0 or c["start"] >= p["end"] - 1.0 for p in picked):
            if all(abs(c["start"] - p["start"]) >= gap for p in picked):
                near = [p for p in picked if abs(c["start"] - p["start"]) < spread]
                if len(near) < 2:
                    picked.append(c)
    if not picked:
        picked = cands[:count]

    # نظّف البداية على أقرب قطع مشهد
    for c in picked:
        near = [s for s in scenes if abs(s - c["start"]) <= 2.5]
        if near:
            best = min(near, key=lambda s: abs(s - c["start"]))
            c["start"] = max(0.0, min(best, c["end"] - 4.0))
        c["start"] = round(c["start"], 2)
        c["end"] = round(min(total, c["start"] + L), 2)

    # شيل اللقطات الضعيفة لو عندنا أحسن منها كفاية
    if len(picked) > 2:
        best = max(c["score"] for c in picked)
        strong = [c for c in picked if c["score"] >= best * 0.55]
        if len(strong) >= 2:
            picked = strong

    top = max(c["score"] for c in picked) or 1.0
    for c in picked:
        c["rank_score"] = round(100.0 * c["score"] / top, 1)

    picked.sort(key=lambda c: c["score"], reverse=True)
    for i, c in enumerate(picked):
        step(62 + int(30 * (i + 1) / len(picked)), "بيجهّز صور اللقطات…")
        thumb = os.path.join(work, f"thumb{i}.jpg")
        try:
            render.extract_frame(src, c["start"] + 1.5, thumb, width=320)
            c["thumb"] = thumb
        except Exception:
            c["thumb"] = ""
        # معاينة قصيرة ٤ ثواني عشان يشوف اللقطة قبل ما يختار
        prev = os.path.join(work, f"preview{i}.mp4")
        try:
            dur = min(4.0, max(1.0, c["end"] - c["start"]))
            render.run_ffmpeg([
                "-ss", f"{c['start']:.3f}", "-t", f"{dur:.3f}", "-i", os.path.abspath(src),
                "-vf", "scale=360:640:force_original_aspect_ratio=increase,crop=360:640,setsar=1",
                "-map", "0:v:0", "-map", "0:a?",
                "-c:v", "libx264", "-preset", "veryfast", "-crf", "24", "-pix_fmt", "yuv420p",
                "-c:a", "aac", "-b:a", "96k", "-movflags", "+faststart",
                os.path.abspath(prev),
            ])
            c["preview"] = prev
        except Exception:
            c["preview"] = ""
    step(100, "")
    return picked
