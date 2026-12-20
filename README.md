# Nabd Shorts — نبض شورتس

A Windows app that turns a long video, or a typed script, into a ready vertical Short (1080×1920)
with Arabic captions burned in.

## What it does

1. **Captions from a video** — pick a video, the app listens to the speech and transcribes it locally,
   shows the segments with their timings, lets you fix the text, then renders a Short with the captions
   burned on screen, synced to the audio.
2. **From a script** — type the lines, get an Egyptian Arabic voice-over (male or female), captions timed
   from the generated speech, and a finished video.
3. **Clips from a long video** — audio energy plus scene changes rank the best moments; each candidate
   shows a frame and a time range, and only the ones you tick get cut.

## Run

- `NabdShorts.exe` — double-click, nothing to install.
- From source: `pip install -r requirements.txt`, then `python app.py`.

## Your library

Every video you add is remembered in **مكتبتي**: its path, its transcript, and the caption settings you
used. Close the app in the middle of a long transcription and the transcript is still there when you
open it again — reopening a project brings the segments back ready to edit or render. The same screen
keeps every Short the app produced, so you can find an export later without digging through folders.

It is stored in `%APPDATA%\NabdShorts\library.json` (not next to the exe, not in the root of `C:`), and
nothing is removed from it without your own delete action. If a video was moved or deleted outside the
app, its row says **الملف مش موجود** and offers to point at the new location, keeping the transcript.

## What needs the internet, and what does not

**Needs the internet:**

- **Voice-over** (the "from a script" screen) sends the text to Microsoft's speech service through
  `edge-tts`. Without a connection, that screen cannot produce audio. Transcription and rendering are
  not affected.
- **The first run of the "captions from a video" screen** downloads two files once, into a folder you
  choose: the transcription engine (~9 MB) and a speech model (181 MB "fast" or 547 MB "accurate").

**Works fully offline, after that one-time download:**

- Speech-to-text for any video (whisper.cpp runs on your own machine, the model is on your disk).
- Rendering, Arabic caption timing and shaping, cutting clips, the highlight analysis.
- Every other part of the app.

Nothing is uploaded anywhere: the video, the audio and the transcript stay on the machine. Only the
script-to-voice screen talks to a server, and only with the text you typed.

## Models

- The app defaults the model folder to the first non-`C:` drive with free space, and it can be changed in
  Settings — the models never have to live on a full system drive.
- `fast` = ggml-small-q5_1 (181 MB), `accurate` = ggml-large-v3-turbo-q5_0 (547 MB, better on Egyptian
  dialect). The engine is whisper.cpp build b5907.

## Bundled software and licenses

The exe bundles an unmodified **FFmpeg 9.0.2** static build, the gyan.dev "essentials" build, which is
licensed **GPLv3** (https://www.gyan.dev/ffmpeg/builds/). FFmpeg source for 9.0.2:
https://github.com/FFmpeg/FFmpeg/tree/n9.0.2. The exact binary is the one `imageio-ffmpeg` 0.8.2 pins
for Windows x86_64.

Also bundled: PySide6/Qt (LGPLv3), edge-tts (LGPLv3), Pillow (HPND), imageio-ffmpeg (BSD-2-Clause),
and the IBM Plex Sans Arabic font (SIL OFL 1.1, `fonts/OFL.txt`). whisper.cpp (MIT) is downloaded by the
app at first run, not bundled.

Full attribution, versions and source links: [THIRD_PARTY_NOTICES.md](THIRD_PARTY_NOTICES.md).

## Stack

PySide6 UI, ffmpeg for rendering, ASS subtitles with the bundled IBM Plex Sans Arabic font, edge-tts for
speech, whisper.cpp (large-v3-turbo / small) for transcription.
