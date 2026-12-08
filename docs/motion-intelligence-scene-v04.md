# Motion Intelligence Engine V0.4 - Bounded dynamic scene graph

Base: `6925a32104e304ebd50489e49d0d942fe82964d4` (mie/v0.3-inverse). Additive extension. No upstream files changed. Uses existing OpenCV / NumPy and optional SciPy from requirements-inverse.txt (no new dependency or model weights).

## Run

From a checkout of the development branch, install the existing dependencies and `pip install -r requirements-inverse.txt pytest`, then:

```sh
python -m pytest -q mie_tests
python -m rea_upgrade.scene_graph reference.mp4 --out scene-project --with-evidence
python -m rea_upgrade.render_scene scene-project rebuilt.mp4
```

For the standalone archive, `tests` replaces `mie_tests`. Reproduce the synthetic fixture with `PYTHONPATH=.:tests python -c "from test_scene_graph import fixture; fixture('reference.mp4')"`. On the repository checkout use `mie_tests` instead of `tests`. Commands use POSIX environment syntax.

The detector uses background contrast, contour area, minimum-area rectangles and enclosing circles. Global assignment uses scipy.optimize.linear_sum_assignment with velocity, chromatic distance, size and shape costs, explicit margin abstention and conservative merge rejection. The compiler splits visible runs, fits piecewise linear geometric keyframes from training observations only, and reports holdout interpolation error on withheld samples. It does not infer hidden poses. `motion-ir.json` retains measured observations, source hash, frame evidence, association costs and relationships; optional V0.2 evidence is independently computed and linked by hash. `scene.json` is an editable vector parameter program, not a source-video player. Python renderer uses only scene.json, supports absolute-time deterministic frames and circles/rectangles; no image textures from reference.

## Actual test

18 passed: 13 inherited, five new. Synthetic reference: 320x180, 24fps, 96 frames. Three tracks, 187 observations, 27 vector keyframes across four visible runs, 35 held-out observations. Full decoded frame comparison: SSIM 0.989495, edge F1 0.974815. Handoff at frame 48 (2.0s), center gap 0.707px; horizontal order change at frame 44; observation gap frames 33-37. A short gap is not necessarily occlusion; identity beyond it is a hypothesis. A shape change is not proof of a morph. Exact overlap and shape changes trigger review instead of automatic compilation. Source deletion and parameter editing tested. See summary.json and test log. Visual sampling covers both sides of visibility and handoff boundaries. Remaining differences primarily near edges, not eliminated. No continuous playback, audio review, external-model A/B, browser execution or real-world benchmark claimed. Results do not generalize to other clips.

## Sources / reuse decision

Existing rea-video `rea_video/motion.py` uses regional event grouping and activity-derived easing; keep it unchanged. V0.3 uses color IDs; the new module instead wraps existing OpenCV geometry and SciPy assignment rather than building their algorithms. New scene IR / abstention / editable representation are independent project-specific glue. References: https://github.com/JuneYaooo/rea-video/blob/c02a5b71758c57a59cab84f9803d0121a201591e/rea_video/motion.py ; https://github.com/nexu-io/openmotion/blob/main/docs/motion-md.md ; https://github.com/feitangyuan/onetake (noncommercial license; general continuity concept only, no source or assets copied). OpenCV / NumPy / SciPy installed dependencies, not redistributed. Upstream Apache-2.0 LICENSE/NOTICE preserved in repository and standalone archive. No private research material included.

## Limitations and next step

Static background and separated planar uniform-color shapes only. Contour merging, moving backgrounds, occlusion, textures and arbitrary topology changes remain unresolved. Association score is not calibrated probability. Visual handoff / order swap is not causal proof. Exact source easing cannot be recovered from these keyframes. The renderer has no hidden-layer compositing, perspective or camera transform. Prioritize foreground/background and shared-camera estimation with explicit occlusion/depth uncertainty and an independently authored multi-layer animation reconstruction fixture, then validate against both baseline and hard negative clips. Do not silently treat inferred layers as observed facts.
