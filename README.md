# Nabd Shorts — نبض شورتس

A Windows app that turns a long video, or a typed script, into a ready vertical Short (1080×1920) with
Arabic captions burned in.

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

## What needs the internet

- **Voice-over** uses Microsoft's speech service (edge-tts): internet required.
- **First run only**: downloading the transcription engine (~9 MB) and a speech model (190 MB "fast" or
  574 MB "accurate"), into a folder you choose. After that, transcription and rendering run offline.

## Models

- The app defaults the model folder to the first non-`C:` drive with free space, and it can be changed in
  Settings — the models never have to live on a full system drive.
- `fast` = ggml-small-q5_1 (190 MB), `accurate` = ggml-large-v3-turbo-q5_0 (574 MB, better on Egyptian
  dialect).

## Stack

PySide6 UI, ffmpeg for rendering, ASS subtitles with the bundled IBM Plex Sans Arabic font, edge-tts for
speech, whisper.cpp (large-v3-turbo / small) for transcription. Font licensed under the SIL Open Font
License (`fonts/OFL.txt`).
