# -*- coding: utf-8 -*-
"""بناء ملف ASS للكابشن العربي (RTL) اللي بيتحرق على الفيديو."""
from __future__ import annotations

FONT_NAME = "IBM Plex Sans Arabic"


def fmt_time(t: float) -> str:
    if t < 0:
        t = 0.0
    h = int(t // 3600)
    m = int((t % 3600) // 60)
    s = t - h * 3600 - m * 60
    return f"{h}:{m:02d}:{s:05.2f}"


def clean(text: str) -> str:
    text = (text or "").replace("\r", " ").replace("\n", " ")
    text = text.replace("{", "(").replace("}", ")")
    text = " ".join(text.split())
    return text.strip()


def wrap(text: str, max_chars: int = 24, max_lines: int = 2):
    """يقسّم الكلام على سطرين بالكتير، من غير ما يقطع كلمة."""
    words = text.split()
    if not words:
        return [""]
    lines, cur = [], ""
    for w in words:
        cand = (cur + " " + w).strip()
        if len(cand) <= max_chars or not cur:
            cur = cand
        else:
            lines.append(cur)
            cur = w
    if cur:
        lines.append(cur)
    if len(lines) > max_lines:
        # لمّ الزيادة في آخر سطر
        lines = lines[: max_lines - 1] + [" ".join(lines[max_lines - 1:])]
    return lines


def build_ass(
    captions,
    path: str,
    size: int = 96,
    margin_v: int = 330,
    margin_h: int = 70,
    outline: int = 9,
    color: str = "&H00FFFFFF",
    accent: str = "&H00BFD4D4",
    pop: bool = True,
) -> str:
    """captions: [(start, end, text)] بالثواني."""
    head = f"""[Script Info]
Title: Nabd Shorts captions
ScriptType: v4.00+
PlayResX: 1080
PlayResY: 1920
WrapStyle: 2
ScaledBorderAndShadow: yes
YCbCr Matrix: TV.709

[V4+ Styles]
Format: Name, Fontname, Fontsize, PrimaryColour, SecondaryColour, OutlineColour, BackColour, Bold, Italic, Underline, StrikeOut, ScaleX, ScaleY, Spacing, Angle, BorderStyle, Outline, Shadow, Alignment, MarginL, MarginR, MarginV, Encoding
Style: Cap,{FONT_NAME},{size},{color},&H000000FF,&H00120F14,&HA0000000,-1,0,0,0,100,100,0,0,1,{outline},3,2,{margin_h},{margin_h},{margin_v},1

[Events]
Format: Layer, Start, End, Style, Name, MarginL, MarginR, MarginV, Effect, Text
"""
    out = [head]
    for start, end, text in captions:
        body = clean(text)
        if not body:
            continue
        if end <= start:
            end = start + 0.6
        lines = wrap(body)
        shown = "\\N".join(lines)
        tags = "{\\fad(70,50)"
        if pop:
            tags += "\\t(0,140,\\fscx104\\fscy104)\\t(140,300,\\fscx100\\fscy100)"
        tags += "}"
        out.append(
            f"Dialogue: 0,{fmt_time(start)},{fmt_time(end)},Cap,,0,0,0,,{tags}{shown}\n"
        )
    data = "".join(out)
    with open(path, "w", encoding="utf-8-sig") as f:
        f.write(data)
    return path


def chunk_words(words, max_words: int = 4, max_chars: int = 26):
    """words: [(text, start, end)] -> [(start, end, text)] بمقاطع قصيرة."""
    chunks, cur = [], []
    for w in words:
        cand = cur + [w]
        chars = len(" ".join(x[0] for x in cand))
        if cur and (len(cand) > max_words or chars > max_chars):
            chunks.append(cur)
            cur = [w]
        else:
            cur = cand
    if cur:
        chunks.append(cur)
    out = []
    for ch in chunks:
        txt = " ".join(x[0] for x in ch).strip()
        if not txt:
            continue
        out.append((ch[0][1], ch[-1][2], txt))
    return out


def split_segment(start: float, end: float, text: str, max_words: int = 4, max_chars: int = 26):
    """يقسّم مقطع طويل لمقاطع قصيرة، ويوزّع الوقت بالنسبة لطول الكلام."""
    words = text.split()
    if not words:
        return []
    groups, cur = [], []
    for w in words:
        cand = cur + [w]
        if cur and (len(cand) > max_words or len(" ".join(cand)) > max_chars):
            groups.append(cur)
            cur = [w]
        else:
            cur = cand
    if cur:
        groups.append(cur)
    total_chars = sum(len(" ".join(g)) for g in groups) or 1
    out, t = [], start
    span = max(0.4, end - start)
    for g in groups:
        share = len(" ".join(g)) / total_chars
        dur = max(0.35, span * share)
        out.append((t, min(end, t + dur), " ".join(g)))
        t += dur
    return out
