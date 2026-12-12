# CHANGELOG.md

## 2026-12-12 — Coverage Gate 0.1 (draft integration candidate)

- Add a public-branch adapter for the existing `motion-ir/evidence-0.2` packet contract; it is not a copy of the private V0.7.3 overlay, which depends on legacy cue-witness modules absent from this branch.
- Independently compare FFprobe source duration/dimensions/rotation with the evidence packet; validate requested extent, normalized sample grid, observation row count and timestamps, attachment IDs/timestamps, packet-local paths and attachment SHA-256 values.
- Report head/inter-frame/tail attachment blind intervals. A caller-supplied gap threshold is required for `PASS_SAMPLING_POLICY_ONLY`; partial requests fail the full-source scope gate. No semantic-completeness or model-uplift claim.
- Add 12 synthetic packet tests; local result: `12 passed in 0.06s`. Tests mock source metadata and do not claim actual FFmpeg media integration.
- Include `rea_upgrade*` in setuptools package discovery so the new module is included in installed distributions.
- No external code, private footage, credentials, model weights or restricted OneTake assets added. No upstream files or LICENSE/NOTICE changed.

## 2026-12-08 — 安装与运行基线验证

- 本机 venv 完成基础依赖与 `[ocr,asr,dev]` extras 安装（opencv 按上游口径回滚为 headless 版），`rea-video --help` 冒烟通过。
- 案例基线：`dual_role.mp4`（19.04 秒）完整拆解跑通，耗时 410.5 秒、退出码 0，10 镜头全部分类，总判定与置信度、ASR/OCR 结果及三处模型下载超时的降级记录已写入 `STATE.md`「验证基线」。

## 2026-12-08 — 仓库初始化，继承基线建立

- 以 JuneYaooo/rea-video @ `c02a5b71758c57a59cab84f9803d0121a201591e` 为基线，全量继承其受版本控制的 952 个文件（约 80.8 MB），建立独立 Git 历史的公开仓库 motion-intelligence（非 Fork）。
- 原样保留上游 `LICENSE`（Apache-2.0）与 `NOTICE`（Copyright 2026 JuneYaooo）。
- 新增工程文件：`AGENTS.md`（协作规范）、`PROVENANCE.md`（继承关系、许可证检查、安全扫描与风险登记）、`ROADMAP.md`（长期定位与吸收方向）、`STATE.md`（状态与接管入口）、本文件。
- 上游自带 `AGENTS.md` 原件保存在 `docs/upstream-agents-original.md`。
- 安全扫描：全仓敏感模式扫描零命中，无文件剔除（口径与结果见 `PROVENANCE.md`）。


## V0.3 development (2026-12-08)

- Add bounded object trajectory measurement, candidate curve fitting with disjoint selection/test, ambiguity indicators and editable absolute-time vector rendering.
- Link V0.2 evidence IR by hash; add four new tests and record all 13 passing tests plus full 72-frame spatial comparison.
- Add explicit SciPy optional dependency; no external model calls or third-party assets added.


## V0.4 development (2026-12-08)

- Add contour geometry and global assignment for multiple distinct planar objects, reject ambiguous merges and shape changes.
- Record frame-linked handoff candidates, horizontal order changes and observation gaps; link existing V0.2 evidence by hash.
- Compile per-visible-run editable geometric keyframes with withheld interpolation samples and deterministic source-independent renderer.
- Add five regression tests and document 18 passing tests, 96-frame comparison, and limitations.


## V0.5 development (2026-12-08)

- Add OpenCV forward/backward LK and RANSAC similarity registration, adjacent transforms, residual layer trajectories, occlusion ownership candidates and unknown-gap rejection.
- Reconstruct neutral circular texture and hue disks as editable vector layers, with evidence linkage and deterministic rendering independent of source footage.
- Add five tests, retain 18 prior tests, record two 72-frame synthetic comparisons and limits.


## V0.6 development (2026-12-08)

- Add evidence-to-Director IR bridge with annotated semantic jobs, measured cue anchors, explicit uncertainty and optional upstream report adapter.
- Add four original linked UI motion recipes, editable theme and data path, deterministic frame renderer and synthetic cues.
- Add decoded hold proof, layout checks, plan/video hashes and stale-proof guard; generate A/B/C evaluation protocol without provider calls.
- Retain 23 previous tests, add 7, record real 30-test run and controlled reference/rebuild/remix metrics and limitations.


## V0.7 development (2026-12-08)

- Add bounded pixel-driven traveling-wave discovery and explicit unknown rejection, disjoint temporal/column holdouts and frozen-phase baseline.
- Add source-independent wave rendering, theme transfer, foreground-only comparison, verified local external-reference gallery wrapper.
- Add exact-source report binding and text/image/video model packets; reports remain unverified context, no dispatch.
- Retain 30 tests, add eight; record actual 38-test run, external sample results, failed first render and rerun timeout, and fidelity limitations.
