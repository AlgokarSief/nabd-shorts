# -*- coding: utf-8 -*-
"""اقتراح أحسن اللقطات من فيديو طويل (طاقة الصوت + تغيّر المشهد)."""
from __future__ import annotations

import array
import os
import re
import tempfile
import wave

from . import config, render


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


def analyze(src: str, target: float = 25.0, count: int = 5, on_progress=None, workdir: str | None = None):
    """يرجع لستة لقطات مقترحة: start/end/score/thumb."""
    def step(pct, msg=""):
        if on_progress:
            on_progress(pct, msg)

    work = workdir or tempfile.mkdtemp(prefix="nabd_hl_")
    step(4, "بيقرا الصوت…")
    wav = os.path.join(work, "hl.wav")
    render.extract_audio(src, wav)
    rms, sr, total = _rms_curve(wav)
    if not rms or total < 3:
        return []
    step(35, "بيدوّر على تغيّر المشاهد…")
    scenes = _scene_times(src, work)
    step(55, "بيحسب أحسن اللقطات…")

    # تطبيع الطاقة
    ordered = sorted(rms)
    p90 = ordered[int(len(ordered) * 0.9)] or 1.0
    norm = [min(1.0, v / p90) for v in rms]
    norm = _smooth(norm, 6)

    win_sec = 0.25
    L = max(8.0, min(target, total))
    if total <= L:
        L = total
    step_sec = max(3.0, L / 2)
    cands = []
    t = 0.0
    while t + L <= total + 0.01:
        a = int(t / win_sec)
        b = int((t + L) / win_sec)
        seg = norm[a:b]
        if seg:
            energy = sum(seg) / len(seg)
            peak = max(seg)
            sc = sum(1 for s in scenes if t <= s <= t + L)
            score = energy * 0.62 + peak * 0.22 + min(1.0, sc / 14.0) * 0.16
            cands.append({"start": t, "end": t + L, "score": score, "scenes": sc})
        t += step_sec
    if not cands:
        return []

    cands.sort(key=lambda c: c["score"], reverse=True)
    picked = []
    for c in cands:
        if len(picked) >= count:
            break
        if all(c["end"] <= p["start"] + 1.0 or c["start"] >= p["end"] - 1.0 for p in picked):
            picked.append(c)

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
        strong = [c for c in picked if c["score"] >= best * 0.6]
        if len(strong) >= 2:
            picked = strong

    picked.sort(key=lambda c: c["start"])
    for i, c in enumerate(picked):
        step(55 + int(40 * (i + 1) / len(picked)), "بيجهّز صور اللقطات…")
        thumb = os.path.join(work, f"thumb{i}.jpg")
        try:
            render.extract_frame(src, c["start"] + 1.5, thumb, width=320)
            c["thumb"] = thumb
        except Exception:
            c["thumb"] = ""
    step(100, "")
    return picked
