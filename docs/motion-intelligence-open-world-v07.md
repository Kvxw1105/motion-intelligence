# MIE V0.7: Open-world mechanism discovery (bounded prototype)

Base: `Kvxw1105/motion-intelligence` / `mie/v0.6-director` / `03d094f41b79e93fc583f5f6ecad6beb79a64c16`.

## Deliverables

- `rea_upgrade/open_world.py`: actual pixel-driven single-valued chromatic traveling-wave candidate, train/holdout fitting, static/multicurve/unsupported rejection; V0.2 evidence build, source-bound links to V0.3-V0.6 and rea-video reports, text/images/video model packets (no dispatch).
- `rea_upgrade/render_wave.py`: deterministic absolute-time parameter renderer; neutral plot and new editorial Signal Field theme. No source frames/assets in output. The plot is deliberately missing numeric axis labels; source text was not recognized.
- `rea_upgrade/reference_gallery.py`: explicit local reference reproduction using pinned, Git-blob-verified external files; no network call. Matplotlib is needed only to reproduce external references, not to fit or render the recipe.
- `tests/test_open_world.py`: eight new tests; all 30 inherited tests preserved byte-for-byte and run. Final run: 38 passed in 30.66s. A prior full rerun timed out after 31 tests; single-threaded numerical settings solved the local rerun issue. No paid service or model call.

## Independent reference source and rights

Matplotlib repository commit `8aff9c314b5d3d1ff2cd3c47b0ab49bd7b1fc217`:

- https://github.com/matplotlib/matplotlib/blob/8aff9c314b5d3d1ff2cd3c47b0ab49bd7b1fc217/galleries/examples/animation/simple_anim.py (blob `d253bf8e1c58f5f40a2d2b5dd38cb871a5325393`). First animated line plot only; omit the later contour example.
- https://github.com/matplotlib/matplotlib/blob/8aff9c314b5d3d1ff2cd3c47b0ab49bd7b1fc217/galleries/examples/animation/rain.py (blob `a87eace6fe07a50116c761c8876e7f65e93d20c7`), Nicolas P. Rougier.
- https://github.com/matplotlib/matplotlib/blob/8aff9c314b5d3d1ff2cd3c47b0ab49bd7b1fc217/LICENSE/LICENSE (blob `ec51537db27dd4d9c9ed3cd39fd96485f3cfddea`). Copyright (c) 2012- Matplotlib Development Team; All Rights Reserved. License permits analysis, test, derivative use and distribution with notice/license retention and modification summary. Reference generation wrapper runs only the pinned source; suppresses interactive display, selects first line plot, exports both at 25fps and 80dpi rather than original display intervals; otherwise keeps the upstream mechanism. No third-party source code is included in this extension or published to the project repository. Reference MP4s are distributed only in the local experimental package with the exact upstream license and attribution, not in the GitHub commit. Runtime dependency Matplotlib 3.10.8, OpenCV 4.13.0, SciPy 1.17.0, NumPy/FFmpeg; no dependency binaries included.

The two clips were rendered from external authored examples, not obtained as pre-existing videos; both are from the same project, so not proof of broad author diversity. They were read before implementation by the engineer, so this is NOT a blinded mechanism discovery experiment. The inference program itself received only video pixels, not generator source/parameters or manually labeled semantic intents. The pinned sources were verified against Git blob hashes. Reproducing the two references a second time gave identical MP4 SHA-256 in this runtime. Their original animation display intervals were 20ms and 10ms, respectively; the export deliberately uses 25fps for both (slower playback). No sound.

## Measurements and failure evidence

| Item | Result |
|---|---|
| traveling-wave clip | 50 frames, 512x384, 25fps, 2s |
| rain clip | 100 frames, 560x560, 25fps, 4s |
| wave status | candidate, not original-code recovery |
| rain status | unknown: not_a_single_supported_chromatic_curve |
| wave angular spatial frequency | 6.283880 rad/domain |
| wave temporal phase rate | 0.499980 rad/s in encoded video |
| amplitude | 134.334159 px |
| training points | 3025 on even frames, stride-three columns |
| holdout points | 3025 on 25 odd frames, different column offset |
| holdout curve RMSE | 0.640880 px |
| frozen phase baseline RMSE | 53.579185 px |
| decoded reconstructed foreground IoU | 0.472735 |
| decoded symmetric foreground distance | 0.316576 px across 50 frames |

The first render used a median foreground color and 1px line, so encoding weakened chroma and comparison correctly stopped with `ValueError: missing foreground`. Revised color uses top-decile chroma pixels, and rendering uses 2px lines. Final foreground comparison is not an overall fidelity pass: line width and color differ, axis numeric labels absent, IoU remains below 0.5. The new themed rendering is a deliberately different design, not judged for reference-pixel fidelity. Five time points inspected in the real three-column decoded frame strip. Playback/audio perception/mobile readability not validated. Renderer and reference were each reproduced byte-identically in the same environment, not a cross-machine reproducibility claim. Holdout is interleaved in the same clip, not an unseen-clip benchmark. Rejection of rain says only that this candidate model is unsuitable; it does not identify particles, nor recover their source.

## Fusion and future work

V0.2 evidence runs on each external clip; V0.6 report normalizer and model-packet pattern are reused. For sources <=64 MiB, rea-video `source.sha256_head` can be compared to full-file SHA-256; V0.3-V0.5 stage files must match source hash and V0.6 must match the exact evidence digest. Linked reports are context, not automatic execution permissions. Source-bound linking exercised with fixture reports, not real full rea-video output on these clips. Full rea-video and videomd were absent in runtime, and direct GitHub network/DNS failed. No actual upstream decompose, spatial reconstruction on external clips, broad mechanism discovery, OCR, VLM, or provider comparison completed. Earlier 30 tests run again; not a claim of general capability gain. Existing Notion/OneTake/OpenMotion/HyperFrames/Remotion research informs direction from prior phases, but no new deep source audit or private knowledge transfer to public repo in this round.

## Reproduce

From repository root, with prior requirements, SciPy and FFmpeg installed:

```
python -m pytest -q mie_tests
# Local ZIP uses tests/ instead of mie_tests/.
python -m rea_upgrade.reference_gallery <directory-containing-two-verified-source-files> --out reference-gallery
python -m rea_upgrade.open_world reference-gallery/simple_anim.mp4 --out wave-run
python -m rea_upgrade.open_world reference-gallery/rain.mp4 --out rain-run
python -m rea_upgrade.render_wave wave-run/discovery.json --out rebuilt.mp4
python -m rea_upgrade.render_wave wave-run/discovery.json --out remix.mp4 --theme signal
```

Use Matplotlib 3.10.8 only for the gallery, fetch the two pinned source files from the links above and verify their license before executing them. CLI refuses unknown mechanisms; source files never needed for reconstruction. Next: make real heterogeneous benchmark/semantic intake usable and implement a measured second non-wave mechanism, e.g. particle births/expansion/fade; hold out an external example from a different author/project. Compare actual model arms only when independently callable under equal budgets. Stop optimizing wave pixel metrics alone.
