# Third-party notices — Nabd Shorts

Nabd Shorts is a Python/PySide6 app that calls `ffmpeg` as a separate process. The Windows build
(`NabdShorts.exe`) bundles the components below. Their licenses are reproduced or linked here.

| Component | Version | License | Where it comes from |
| --- | --- | --- | --- |
| FFmpeg (static Windows build) | 9.0.2, gyan.dev "essentials" build | **GPLv3** | https://www.gyan.dev/ffmpeg/builds/ — binary pinned by `imageio-ffmpeg` (`tools/ffmpeg-sources.json`), sha256 `3256173f3f8bffd7df12227c68adf68025edb1832273a9530688a7bb1ed8edec` |
| imageio-ffmpeg (ships the FFmpeg binary above) | 0.8.2 | BSD-2-Clause | https://github.com/imageio/imageio-ffmpeg |
| PySide6 / Qt for Python | 6.12 | LGPLv3 (or GPLv2/GPLv3, or commercial) | https://www.qt.io/qt-for-python |
| edge-tts | 7.4 | LGPLv3 (its `srt.py` is MIT) | https://github.com/rany2/edge-tts |
| Pillow | 12.x | HPND (PIL license) | https://python-pillow.org |
| IBM Plex Sans Arabic | 1.101 | SIL Open Font License 1.1 | `fonts/OFL.txt`, https://github.com/google/fonts/tree/main/ofl/ibmplexsansarabic |

Downloaded by the app at first run (not bundled in the exe):

| Component | Version | License | Source |
| --- | --- | --- | --- |
| whisper.cpp (`whisper-cli.exe` + DLLs) | build b5907 | MIT | https://github.com/ggml-org/whisper.cpp |
| Whisper model weights (ggml) | `small-q5_1` or `large-v3-turbo-q5_0` | MIT (OpenAI Whisper weights) | https://huggingface.co/ggerganov/whisper.cpp |

## FFmpeg

The bundled FFmpeg is an unmodified, statically linked **GPLv3** build made by Gyan Doshi
(https://www.gyan.dev/ffmpeg/builds/), which states that all of its builds are licensed as GPLv3.
Its configuration enables `--enable-gpl --enable-version3` together with `libx264`, `libx265`,
`libass`, `libfreetype`, `libharfbuzz` and `libfribidi`. The exact file shipped is the one
`imageio-ffmpeg` 0.8.2 pins for Windows x86_64 (same sha256 as above).

- FFmpeg source for release 9.0.2: https://github.com/FFmpeg/FFmpeg/tree/n9.0.2 ·
  tarball: https://ffmpeg.org/releases/ffmpeg-9.0.2.tar.xz
- License text: https://www.gnu.org/licenses/gpl-3.0.txt
- FFmpeg project: https://ffmpeg.org

Nabd Shorts invokes `ffmpeg` as a separate process through the `imageio-ffmpeg` wrapper and does not
modify it.

## LGPL components (PySide6, edge-tts)

PySide6 and edge-tts are used under LGPLv3. The complete source of Nabd Shorts is in this repository,
including the build workflow (`.github/workflows/build.yml`), so the app can be rebuilt against
modified versions of those libraries. Their source is available at the links above.

## Font

IBM Plex Sans Arabic is bundled under the SIL Open Font License 1.1; the license text is in
`fonts/OFL.txt`. It is embedded in the exe and also written next to the caption file at render time
so libass can shape Arabic text.
