# -*- coding: utf-8 -*-
"""تحويل السكريبت لصوت مصري (edge-tts) مع توقيت كل كلمة."""
from __future__ import annotations

import asyncio
import os

VOICES = {
    "male": ("ar-EG-ShakirNeural", "صوت راجل"),
    "female": ("ar-EG-SalmaNeural", "صوت ست"),
}


class TTSError(RuntimeError):
    pass


async def _synth_one(text: str, voice: str, rate: int, path: str):
    import edge_tts

    sign = "+" if rate >= 0 else ""
    comm = edge_tts.Communicate(text, voice, rate=f"{sign}{rate}%")
    words = []
    with open(path, "wb") as f:
        async for chunk in comm.stream():
            if chunk["type"] == "audio":
                f.write(chunk["data"])
            elif chunk["type"] == "WordBoundary":
                off = chunk["offset"] / 1e7
                dur = chunk["duration"] / 1e7
                words.append((chunk["text"], off, off + dur))
    return words


def synth_lines(lines, voice_key: str, rate: int, out_dir: str, on_progress=None):
    """يرجع [(path, words)] لكل سطر."""
    voice = VOICES.get(voice_key, VOICES["male"])[0]
    os.makedirs(out_dir, exist_ok=True)
    results = []

    async def main():
        for i, text in enumerate(lines):
            path = os.path.join(out_dir, f"line{i:03d}.mp3")
            try:
                words = await _synth_one(text, voice, rate, path)
            except Exception as exc:  # noqa: BLE001
                raise TTSError(
                    "الصوت محتاج إنترنت. اتأكد إن النت شغال وجرب تاني."
                ) from exc
            results.append((path, words))
            if on_progress:
                on_progress(i + 1, len(lines))

    loop = asyncio.new_event_loop()
    try:
        loop.run_until_complete(main())
    finally:
        loop.close()
    return results


async def _voices():
    import edge_tts

    return await edge_tts.list_voices()


def available_voices():
    """يتأكد من الأصوات المتاحة فعلاً على الخدمة."""
    loop = asyncio.new_event_loop()
    try:
        vs = loop.run_until_complete(_voices())
    except Exception:
        return []
    finally:
        loop.close()
    return [v["ShortName"] for v in vs if v.get("Locale") == "ar-EG"]
