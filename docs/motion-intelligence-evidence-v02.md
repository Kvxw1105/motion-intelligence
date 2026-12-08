# Motion Intelligence evidence 0.2

Run locally from the repository root (Python 3.10+, NumPy, OpenCV, FFmpeg/ffprobe):

```sh
python -m rea_upgrade.evidence input.mp4 --out evidence-out --hz 20 --budget 12 --width 240
python -m unittest discover -s mie_tests -v
```

For this standalone archive use `-s tests` instead. Output folder must not exist. The JSON IR is an evidence envelope: dense fixed-rate presentation-time observations, coarse quantized RGB palette, luma, edge density, frame-change and optical-flow proxies, onset candidates with stream-start offsets, bounded representative frames and checksums, and temporal co-occurrence. Selection reserves coverage frames and spends remaining slots on prominent events. Text/image/video manifests indicate attachments needed, but do not perform model calls or uploads. The image manifest attaches selected frames; video manifest requires the caller to supply the original local video separately. Unknowns and inference array are explicit. The JSON is not an editor project or recovered original source.

V0.1 comparison/calibration remains intact; metrics.frames gains an optional first-frame timestamp normalization switch, default unchanged. No new external dependencies or model downloads. Original fixture uses simple colored shapes and two synthesized sound pulses; no third-party footage, user data or copyrighted music.

Validation: 5 original tests plus 4 evidence tests (actual MP4 encode/decode, sound alignment with .4s stream offset, silent and capped analysis, budget and endpoint invariants, frame checksums and three manifests). Synthetic test detects onsets at 1.146 and 2.596s for expected 1.15 and 2.60s; visual changes at 1.15 and 1.30s. Equal budget 8 picks include both changes and a frame near second onset; uniform picks include 1.15 but miss the exact return and second onset neighborhood. This is one fixture, not proof of general superiority. Onset timestamps are windowed estimates, visual-audio co-occurrence does not establish causality. Global pixel measures do not establish shots, scene graph, typography or original code. Only fixed-rate resampled input measured, no VLM/ASR/OCR or arbitrary VFR/codec validation in this increment. Long video analysis is bounded to 120s; partial is explicit. No model output quality or upstream integration was evaluated in this container.

## Sources and decisions

- Existing Apache-2.0 rea-video baseline c02a5b71758c57a59cab84f9803d0121a201591e, own repository baseline f759ec9793126aa8a3c3256e8dd5a326cefdfa1b. Read media.py (ffprobe, iter_frames, extract_audio), audio.py (onset_envelope, analyze_audio), pipeline.py (whole_sheets, key_sheets, decompose); no copied external code beyond existing licensed V0.1 excerpt. Full upstream cannot be cloned in this container. This additive standalone bridge reuses V0.1 frame sampling to avoid new dependencies and permit tested delivery; integration with richer upstream audio/shot/VLM pipeline remains next work.
- OpenMotion https://github.com/nexu-io/openmotion README blob 8d2d3b7ee1028a6f4bb364ea6247a835fc0f19fc: BYOA and Motion.md guide portable inputs and editable outputs. README-level review only; no code or assets adopted.
- OneTake https://github.com/feitangyuan/onetake README blob b558d3801788bc06333a00d14e21bff10b24206b: temporal continuity and sound-led evaluation. Noncommercial license; no code, templates, media, or private research copied. Independent implementation only.
- Public delivery excludes upstream sample videos, private notes, tokens and absolute machine paths. Root upstream LICENSE and NOTICE must remain unchanged.
