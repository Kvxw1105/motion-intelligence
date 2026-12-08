# Motion Intelligence Engine V0.5: bounded spatial layers

Base: 0d2a62f46bb014555a45f0fca7a47021cf8634f1 (mie/v0.4-scene). Additive extension. All 18 inherited tests and five new tests passed. No new dependency or model weights.

## Run

Use existing OpenCV/NumPy, ffmpeg and optional SciPy, pytest. From repository checkout:

```sh
python -m pytest -q mie_tests
python -m rea_upgrade.spatial_layers reference.mp4 --out layers-project --with-evidence
python -m rea_upgrade.render_layers layers-project --out rebuilt.mp4
```

Standalone archive uses `tests` rather than `mie_tests`. Fixture: `PYTHONPATH=.:tests python -c "from test_spatial_layers import fixture; fixture('reference.mp4', seed=23)"`. Seed 91 changes point positions and camera parameters. The synthetic truth is only used for evaluation, never passed to analyzer. `motion-ir.json` records source hash, adjacent and composed transforms, feature count, inlier fraction, spread and residual, per-frame geometry, observed and inferred intervals, overlap ownership evidence, layer order hypotheses and limitations. Optional V0.2 evidence links by SHA-256. `layers.json` contains editable geometry, background marks, camera matrix keys and local motion keys, no raster plate or source frames. Python renderer uses these parameters alone. No hidden areas are claimed observed.

## Implementation and evidence

Reuse OpenCV goodFeaturesToTrack, pyramidal Lucas-Kanade flow with backward consistency, estimateAffinePartial2D RANSAC, contour geometry and existing V0.4 piecewise simplification. Initial direct reference registration failed on repetitive texture after large displacement; adjacent composition removed this failure in the tested clips, but can drift. Stops after any registration gap. This is a 2-D similarity transform relative to the first frame, not a camera pose. Neutral background marks are estimated across frames and rebuilt as circular geometry; saturated disks are tracked via distinct hue, then transformed to background coordinates. Small profile-specific radius corrections (0.65 px marks, 1.3 px disks) address thresholded anti-aliased/compressed contours; selected on seed 23 before the second seed. Inferred center interpolation is allowed only over a bounded interval with overlap ownership support. Occlusion order is a candidate conditional on disk geometry, not proof of 3-D depth. Layer residuals include simulated differential shift and independent motion; cannot determine parallax versus local animation from this alone. Unsupported shapes, multiple same-hue objects and unmodeled textures are outside the demonstrated profile; may not all be detected. No general perspective, material, depth or camera recovery. Adjacent feature inliers are not calibrated confidence. The two clips share the fixture family; the second parameter set is not an external video or a blind human test.

## Actual results

23 tests passed. 144 full-resolution decoded pairs over two 72-frame clips. Seed 23: mean SSIM 0.960594, edge F1 0.999194, camera translation component RMSE 0.308320px, maximum absolute component error 0.785314px, rotation MAE 0.049694deg; 110 recovered neutral marks, 2 camera keys, 16 local keys, 25 frames of overlap ownership support. The rear disk has 21 inferred geometry frames (31-51), center error 0.693px against synthetic truth. Seed 91: SSIM 0.964167, edge F1 0.999126, translation component RMSE 0.424915px, max 0.946896px, rotation MAE 0.059815deg, 22 inferred geometry frames with 0.983063px center error. Edge F1 uses one-pixel tolerance, not percentage of source recovered. Both original clips, rendered clips, sampled visual comparisons, IR and evaluation truth are in the standalone archive. Initial radius estimate gave 0.877511 SSIM on seed 23 before correction. Actual sample review shows similar overlap and motion geometry, residual rings around texture and colored disks, and missing/approximate background marks. No continuous playback/audio/browser/model benchmark claimed. Negative tests: blank background, unrelated texture, refuses export when no texture. Source deletion and editability tested. Full numbers in summary JSON.

## Reuse and rights

Upstream rea-video camera.py at inherited commit uses model-assisted slowed clip semantic path analysis; this deterministic local measurement complements rather than replaces it. OpenMotion editable implementation/evidence separation and OneTake continuity concepts from previously reviewed public docs inform interface only. No OneTake code or assets (noncommercial license), no OpenMotion code or assets copied. OpenCV, NumPy and SciPy are existing installed dependencies; no binaries bundled. New IR and compiler logic are independent project-specific glue. Source references: https://github.com/JuneYaooo/rea-video/blob/c02a5b71758c57a59cab84f9803d0121a201591e/rea_video/camera.py ; https://legacy-docs.opencv.org/4.x/dc/d6b/group__video__track.html ; https://docs.opencv.org/4.x/d9/d0c/group__calib3d.html ; https://github.com/nexu-io/openmotion/blob/main/docs/motion-md.md ; https://github.com/feitangyuan/onetake . Existing upstream LICENSE/NOTICE untouched. Synthetic fixtures authored here; no private research assets included.

## Next

Stop optimizing only synthetic geometric fixtures. Build an evidence-to-director bridge that combines upstream semantic/typographic/layer extraction and MIE measurement IR, with a retrieval-aware portable creative package, explicit uncertainty/asset replacement contracts, and independent authored real-style motion samples. Validate actual model-free compiler and human-visible output first; a model A/B requires actual model execution and controlled budgets. Do not claim universal model enhancement yet.
