# Motion Intelligence Engine V0.6 - Director bridge

Base: `5faf1f1c6a2a950d9a9375a9fbc9a5571dfbffa3` (`mie/v0.5-spatial`). Development branch only. All earlier source/test files were checked byte-for-byte against the V0.2-V0.5 transfer manifests before running regressions. This distribution is an extension package, not the full upstream checkout.

## What actually runs

- `rea_upgrade.director`: compile V0.2 measured evidence + author-annotated semantic jobs + optional rea-video breakdown into Director IR 0.6. Preserve upstream reported shot text/layers/motion/VLM/camera path and global speech/audio fields as unverified reports. Match three authored timing hints to measured audio onsets, fall back to visual changes or an explicitly unconfirmed hint. Link evidence frame IDs and hashes. Reject incomplete coverage, unsupported sequence and invalid layouts. It does NOT automatically discover narrative meaning from pixels.
- `render_director`: original deterministic, time-addressable Pillow implementation of four linked recipes (signal seed, panel expansion, path tracing, endpoint focus). Editable theme, series, beat timing. Shared primitive vocabulary, no pixels or media from reference are consumed by renderer. Fonts are local runtime dependencies, not distributed. FFmpeg muxes original synthetic cues; no third-party media or model calls.
- `director_proof`: measure decoded video holds and bind proof to plan and video SHA-256. Stale proof invalidates after either changes. Numeric checks are not human perception, actual device review or aesthetic judgment.
- `trial_protocol`: verified common attachment hashes, A/B/C context arms, explicit budget caps and blind review protocol. Not dispatched; no model uplift claim. Text-only mode requires a neutral transcript before execution.

## Source inspection and decisions

Inspected upstream at pinned base: `rea_video/pipeline.py` (blob 869a6ade4d8caad74a3c8b922034821aac45754e: shot fields and top-level breakdown construction), `layers.py`, `audio.py`, `camera.py`, V0.2 `evidence.py`. The adapter targets actual published field names; no end-to-end upstream inference was executed in this environment. Upstream licenses retained. Reuse existing evidence, metrics, NumPy, OpenCV and Pillow (HPND family); FFmpeg executable and local font are runtime requirements, not vendored. Core director mapping and recipes are independently authored project-specific glue/creative implementation. Public method references: https://github.com/nexu-io/openmotion/blob/main/docs/motion-md.md (portable editable context + proof); https://github.com/feitangyuan/onetake (continuity/absolute time, noncommercial project, no copied code/assets); https://github.com/heygen-com/hyperframes/blob/main/docs/concepts/determinism.mdx (seek contract); https://www.remotion.dev/docs/interpolate (frame-derived interpolation). Read existing private motion research and related skills internally; no private content or links copied to public repository. HyperFrames and Remotion not installed or invoked. No additional paid API or package install.

## Reproduce

Python with numpy, OpenCV, SciPy, Pillow, ffmpeg/ffprobe; install dependencies only if missing. Default fonts are local Lato Regular/Bold on Linux; set MIE_FONT / MIE_FONT_BOLD to locally licensed TrueType fonts if unavailable. Exact output can vary by fonts/encoder/runtime. In full repo use `python -m pytest -q mie_tests`; in extension ZIP use `python -m pytest -q tests`.

```
python -m rea_upgrade.demo_director --out demo/new-v06
python -m rea_upgrade.trial_protocol demo/new-v06 --out demo/new-v06/trial-protocol.json
python -m rea_upgrade.render_director demo/new-v06/remix.json -o demo/new-v06/edited.mp4
python -m rea_upgrade.director_proof demo/new-v06/remix.json demo/new-v06/edited.mp4 --out demo/new-v06/edited-proof.json
```

## Controlled experiment and limitations

10 s / 960x540 / 24 fps fictional FIELDNOTE concept (illustrative data). Reference uses the same original low-level drawing vocabulary as renderer, with independently authored timing. Compiler receives video-derived evidence, author-annotated approximate semantic timings and theme values; not reference generator timing truth. This tests constrained recipe compilation, not blind visual reconstruction. Recreate and TIDE theme adaptation each actually rendered to MP4. Reference/replica 120 matched decoded samples at 12 Hz, SSIM 0.9918685, edge F1 0.9687424, motion flow error 29.12935 px/s at 480px analysis width, sparse active fraction 0.01659. Large stable background makes SSIM optimistic. Audio cue truth 2.08/4.71/7.38 s, measured 2.086/4.716/7.386 s, mean abs error 0.006s on synthesized cues. Both decoded outputs pass all four hold tests, duration, geometry and coverage. The new theme changes text, palette and all seven chart values. No source-independent external fixture, user study, model A/B, actual phone viewing, continuous playback or listening evaluation. Three model packet types are manifests, not API adapters. No general camera/typography/material reconstruction. Existing V0.3-V0.5 geometry modules retained but not automatically fused into this first narrow director profile.

Failures: initial tagline exceeded an arbitrary character gate; fixed by allowing a longer supported limit and measuring actual text width with the rendering font. Initial focus label briefly extended past the card; constrained label anchor and re-rendered all outputs. Both fixed before final artifacts. Motion timing remains imperfect (different reveal rates), despite similar layout. Four recipes compose one supported sequence only; semantic inputs are annotations, not VLM inference. No proof of source identity or causality. Next: actual heterogeneous real-video breakdown integration with normalized semantic evidence and source-independent challenge set; measure coverage and failure, not further fitting this sample.
