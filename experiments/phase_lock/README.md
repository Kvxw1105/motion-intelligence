# Night Pollination / 夜授粉 · A falsifiable motion contract

A moth moves continuously; a calendula indexes its ruby by a quarter turn only when the moth passes. A four-fold shape looks **identical** before and after this turn. Sampling can lose the event, and turning a plausible model into a film can lose its timing again.

This standalone research adapter separates three decisions: **predict a motion law, try to disprove it, and verify the new render in pixels.** A proposal may be wrong even if its evidence packet is complete. The existing MIE decoder, evidence schemas and earlier stages are unchanged. No provider, API key, pretrained model, browser, font or media download is required to render.

## Run from this directory

Python 3.12, NumPy, OpenCV, SciPy, Pillow, and local FFmpeg with libx264/AAC. The tested versions and hashes are in [results.json](results.json). Use a fresh output directory; the commands write designated outputs there.

```sh
python -m unittest discover -s . -p test_phase_lock.py -v
python close_loop.py score.json output
python feedback.py output/Night-Pollination.mp4 score.json
```

This renders an intentionally late version, infers a patch from the decoded version, renders again, writes **output/Night-Pollination.mp4** and records before/after hashes, timing and audio checks in **output/repair.json**. Desktop test: 960×1280, 360 frames at 30 fps, 12 s, 48 kHz stereo. FFmpeg builds may differ byte-for-byte. Change the four beat lengths in [score.json](score.json) to edit pacing, or the pigment, shape and lighting functions in [garden.py](garden.py). Very short periods or material changes may invalidate the calibrated proof. Do not silence a rejection.

### Reproduce the reference experiment separately

**Optional.** Download the two original files from [rights.json](rights.json) locally, saving them as `source.webm` and `feather.gif`. Follow the source-specific terms. No source images are included here. Hash checks run before any decoding. The film uses no source pixels, layers, outlines or audio samples.

```sh
python observe.py source.webm feather.gif measured
python close_loop.py measured/score.json my-render
```

`measured/comparison.json` includes every offset, queried set, common held-out indices, error, dense line reference, post-hoc controls and brightness measurements. The measured recipe matches the included score in the recorded runtime. The source files are linked in the rights manifest: [Sebastian Hirnschall, planex2d](https://commons.wikimedia.org/wiki/File:Geneva_drive_mechanism_animation.webm), CC BY-SA 4.0; [Eadweard Muybridge, 1887](https://commons.wikimedia.org/wiki/File:Cockatoo-Muybrige.gif), marked public domain on Commons.

## Why this is not blind discovery

A researcher saw the descriptive metadata and six pilot images (zero-based 0,10,20,30,40,50), identified the mechanism and calibrated the two centres, annulus and pigment bands. The pilot frames may recur in a numeric holdout: **only the measured scalar poses are withheld from that inference arm**, not their appearances from the researcher. The 21-frame bird contact sheet was seen too. The source title discloses a quarter turn. The policy below is a deterministic replay after that inspection, not eighteen model calls or a native-video model benchmark. The novel question here is whether **the observation supports or contradicts** the law and whether **the new film obeys** it.

* Input: one 5.76 s VP9 loop, 1280×852, 72 full frames. The public MIE V0.7 `open_world.discover` at 12.5 Hz returns `unknown/not_a_single_supported_chromatic_curve`. This is appropriate restraint for its traveling-wave specialist, not a failure against a task that module was designed to solve.
* First observe four positions 18 frames apart, sweeping all 18 starting offsets. Assume one uniform counter-clockwise pin revolution. Estimate the pin/shaft radius ratio and closest approach. Three arms add four positions: fixed midpoints; a fixed alternating 4/14-frame stagger; or ±2 and ±5 frames around predicted closest approach, deduplicated. Each sees eight full rasters for the inference replay. All 72 frames are decoded for evaluation; **no decoding cost reduction is claimed**.
* Same pose measurement for all three: blue-mask fourth harmonic on the right half of a calibrated annulus, modulo 90°. Same circular nearest-branch unwrap and PCHIP, with no forced turn. Each offset is scored on frames unobserved by **all three** arms. The evaluation-only reference fits long slot edges in dense grayscale frames (Canny/Hough), then lifts the sequence continuously. This is a different estimator, not a labeled ground-truth trajectory. Deviations use unwrapped degrees relative to the predicted and reference loop starts, not modulo errors.
* The 18 offsets are **not independent clips**. Nine uniform grids occur twice. Mean error is the unweighted average of the per-offset common-holdout MAEs. The success count requires the recovered signed step to be within 1° of +90°.

| Predictor | Observations | Correct step | Mean absolute error |
|---|---:|---:|---:|
| Fixed uniform | 4+4 | 0/18 | 45.5082° |
| Fixed stagger | 4+4 | 4/18 | 35.4168° |
| Contact-centred | 4+4 | 18/18 | 0.3663° |
| Ideal pin/slot law | 4 | 18/18 | 0.0309° |

**The strongest counterexample is the four-frame law.** It wins on this rigid mechanism because its prior is correct. Its turn is largely implied by the prior. A post-hoc strong fixed control resolving the branch with known positive step and contact duration also reaches **0.9910°**. The spectacular uniform failure is not a universal advantage of active sampling. It is an aliasing failure of a specific prior-free angle lift. Use geometry when warranted; spend extra observations on *falsification*.

Post-hoc diagnostic: deliberately freeze, reverse or delay the **measured angle stream** by three frames while leaving the driver unchanged. Evaluate the maximum circular discrepancy of the geometry forecast at the eight contact-policy probes. A 2° gate rejects each corruption at 18/18 offsets and the original at 0/18. This is injected measurement corruption, not three new videos; there is no broad fault-coverage claim.

## Transferring the relation, not the drawing

The recipe takes the fitted gate half-span (0.1250112 turns from the first four pin observations), checks the subsequent contact probes before accepting it, and normalizes the small terminal residual to a clean quarter-turn. It also takes a normalized vertical brightness envelope from 21 frames of historical bird photography. This is a wing-lift proxy, not a tracked skeleton. Six photographic sequence cycles animate original veined wings. Flight path, 102/88/68/102-frame tempo, folding, botanical plates and stereo score are independently art-directed. The frame renderer does not load source media. This experiment does **not** automatically generate arbitrary artwork from a video.

The proof independently segments the cyan thorax and ruby in **every decoded output frame**. The thorax's observed elliptic position, not an authored list of beat times, predicts the ruby's gate response. Both are visible elements, not a hidden watermark. The detector has no renderer import or delay input. It rejects absent/ambiguous pigment, tracks outside calibrated support, wrong winding, local slip and inconsistent pass estimates. Its only automatic edit is a single global follower delay. This is a narrow contract for this composition, not a general-purpose visual critic.

* Inject +7 frames into only the flower. Detect +7 on all four passes, subtract it, rerender and decode again. Peak/mean angular residual **68.0611°/7.0460° → 0.2563°/0.0759°**, four recovered lags zero. This is controlled fault injection, not an accidental defect.
* A **real** post-retime failure at frame 311: an unfolded wing covered the ruby, shifting its measured radius by 5.545%, above the unchanged 5% bound. An agent revised wing folding on every approach. This edit was not automatic. Another real seam in the nonintegral floral gear ratios was fixed with periodic offsets. An exact seek test then caught a noninteger wing loop in an earlier passing delay-only cut. Final raw `render(0)` and `render(360)` match pixel-for-pixel. Decoded frames 359 and 0 are different moments with a 2.0925/255 lower-crop mean absolute delta; neither a lossless MP4 nor gap-free device playback is claimed.
* Four independently detected 3.77–4.17 kHz impact peaks in decoded AAC lag the nearest observed contact centre by 3.33–5 ms. This is a 5 ms window check, not perceptual sync or listening validation. Both container streams report 12 s; the raw decoder yields 12.01067 s with AAC padding.

## Next falsifier

A holdout with an unfamiliar drive, changing angular velocity or a disengaging follower should be evaluated **without recentering or retuning on its labels**. If the law is contradicted, the correct action is abstention or requesting different evidence, not forcing a smoother animation. Keep the existing broad evidence layer; do not replace it with this calibrated adapter.
