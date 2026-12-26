# Licences of what ss2vid uses

Checked on 2026-12-25 from the installed packages. This is a summary, not legal advice.

| Part | Installed | Licence |
|---|---|---|
| Pillow, numpy, ruamel.yaml | always | permissive (MIT-CMU, BSD-3-Clause and others, MIT) |
| imageio-ffmpeg | always | BSD-2-Clause |
| FFmpeg program inside imageio-ffmpeg 0.8.2 | always | **GPL-3.0 or later** (as reported by `ffmpeg -L`). Runs as a separate program. |
| kokoro-onnx | `kokoro` extra | MIT |
| Kokoro model and voices | separate download | Apache-2.0 |
| onnxruntime, protobuf, flatbuffers, joblib and other helpers | `kokoro` extra | permissive |
| phonemizer | `kokoro` extra | **GPL-3.0 or later** |
| espeak-ng, inside espeakng-loader | `kokoro` extra | **GPL-3.0** |

kokoro-onnx requires phonemizer and espeak-ng, and loads them into the same Python process. This matters when
distributing an application that bundles ss2vid together with the `kokoro` extra: the bundle would need to meet the
GPL's terms. ss2vid contains no code from either. The videos themselves are not covered by these licences.
