# PROVENANCE.md — 来源、许可与权利检查记录

## 继承关系

- 上游仓库：https://github.com/JuneYaooo/rea-video（作者 JuneYaooo）
- 继承方式：源码复制后建立独立 Git 历史，**不是 GitHub Fork**，本地工程不带上游 remote，不修改、不回推上游仓库。
- 上游版本：commit `c02a5b71758c57a59cab84f9803d0121a201591e`（2026-12-07，提交说明 "Let Claude Code read pictures and clips with REA_VLM_READER"）
- 继承日期：2026-12-08；继承规模：952 个文件、约 80.8 MB
- 本仓库自初始提交起独立演进；后续修改记录见 `CHANGELOG.md`。

## 许可证检查结论（2026-12-08 核查）

- 根目录 `LICENSE` 为完整 Apache License 2.0 正文，完好无缺；`NOTICE` 存在，内容为 "rea-video / Copyright 2026 JuneYaooo / Licensed under the Apache License, Version 2.0."。两者已原样保留。
- 全仓仅此一份 LICENSE 与一份 NOTICE，子目录无独立许可证文件；`pyproject.toml` 声明 `license = Apache-2.0`，与根许可证一致。
- 结论：上游自有源码部分可按 Apache-2.0 合法继承、修改与再发布，须保留 LICENSE、NOTICE 与原作者版权声明（已照办）。

## 依赖的许可差异

- `videomd`：外部依赖（https://github.com/videomd/videomd），未 vendored 进本仓库，运行时经包管理器安装，其许可独立于本仓库。
- `numpy`、`opencv-python-headless`、`Pillow`、`PyYAML`、`onnxruntime` 及可选依赖 `sherpa-onnx`、rapidocr 系列：均为 PyPI 标准开源依赖（BSD / Apache / MIT 系），不随仓复制。
- **模型权重（未核，风险项）**：模型不在仓库内，首次运行时自动下载——UVR MDX-Net（约 67 MB）、BandIt v2（约 149 MB）、SenseVoice（约 160 MB，经 sherpa-onnx 做 ASR）、说话人模型（约 35 MB）。这些权重的许可证独立于 Apache-2.0，**本轮未逐项核实**；将其用于商业分发前必须先完成许可核查并回写本文件。

## 素材权利风险项

- `docs/cases/` 下含 60 MB 以上的案例视频、GIF 与分镜图（如 `docs/cases/videos/qing_mv.mp4` 8.0 MB、`docs/cases/videos/unboxing.mp4` 6.6 MB、`docs/cases/demo.gif` 5.0 MB 等）。
- 上游仓库未单独声明这些第三方视频内容的原始版权归属。本仓库按 Apache-2.0 继承的是上游代码与文档，**不视为取得了案例视频原始内容的版权授权**；对外再分发或商用这些案例素材前需另行核权，风险在此登记。

## 安全扫描结果（2026-12-08）

对上游 952 个受版本控制文件做全仓扫描，口径如下，结果均为**零命中**：

- 私钥材料（`BEGIN … PRIVATE KEY`）
- 云厂商与 GitHub 令牌形状（`AKIA…`、`ghp_/gho_/github_pat_…`、`sk-…` 长串）
- `api_key / secret / password / token` 等键的真实赋值（带引号长值）
- `Authorization / Bearer` 带真实值的请求头
- 绝对私人路径（`/home/<user>`、`/Users/<user>`、`C:\Users\…`）
- 常见个人邮箱域名（gmail / qq / 163 / outlook / hotmail / foxmail）
- 受控的 `.env`、credential、secret 类文件：无；上游 `.gitignore` 已排除 `.env`，VLM 配置经 `--env-file` 外部读取。

剔除记录：无文件因敏感内容被剔除，继承内容与上游该 commit 的受控文件一一对应。

## 其他保留事项

- 上游自带 `AGENTS.md` 已被本项目的协作规范取代，原件保存在 `docs/upstream-agents-original.md`。
- `rea-video-upgrade` V0.1 增强工程不属于本次继承范围，见 `ROADMAP.md` 的待集成条目。


## V0.3 additive extension

New independently authored rea_upgrade/inverse.py and render_vector.py reuse existing V0.2 decoding, NumPy, OpenCV and optional SciPy least_squares (BSD-3-Clause); no dependency binaries bundled. OpenMotion docs and OneTake public concepts informed interface design only, no external code or restricted assets copied. See docs/motion-intelligence-inverse-v03.md for source links, limitations and evidence. Existing upstream LICENSE and NOTICE unchanged. No private research material added.


## V0.4 additive extension

Independently authored rea_upgrade/scene_graph.py and render_scene.py reuse installed OpenCV, NumPy and SciPy linear_sum_assignment, not third-party copied code. No new dependency or model weights. OpenMotion and OneTake informed general editable-project and continuity concepts only. See docs/motion-intelligence-scene-v04.md. No private research, external video, or restricted templates added. Existing upstream LICENSE and NOTICE unchanged.


## V0.5 additive extension

Independently authored rea_upgrade/spatial_layers.py and render_layers.py reuse installed OpenCV, NumPy, existing V0.4 simplifier and V0.2 evidence modules. No new dependency, copied external code, model weights, external media or private research assets. Public OpenMotion / OneTake concepts only. See docs/motion-intelligence-spatial-v05.md for exact references, methods, profile-specific calibration and limitations. Existing upstream LICENSE and NOTICE unchanged.


## V0.6 additive extension

Independently authored director, render_director, director_proof, demo_director and trial_protocol modules reuse existing evidence/metrics, installed OpenCV, NumPy, Pillow and FFmpeg runtime. Local Lato font required or locally licensed substitute; no fonts, binaries, media from third parties, private research pages, copied external templates, or model weights distributed. Public OpenMotion, OneTake, HyperFrames and Remotion docs provide method references only. See docs/motion-intelligence-director-v06.md. Existing upstream LICENSE and NOTICE unchanged.


## V0.7 additive extension

Original open_world, render_wave and reference_gallery modules reuse installed OpenCV, NumPy, SciPy, FFmpeg and existing MIE evidence/director code. Reference source: matplotlib/matplotlib commit 8aff9c314b5d3d1ff2cd3c47b0ab49bd7b1fc217, gallery simple_anim.py and rain.py (Nicolas P. Rougier), Matplotlib license and copyright retained in local research package; source blobs and render modifications recorded in docs/motion-intelligence-open-world-v07.md. No external source files, reference videos, fonts, model weights, dependency binaries or private research material added to this GitHub commit. Existing upstream LICENSE and NOTICE unchanged.


## Coverage Gate 0.1 draft branch

- New implementation: `rea_upgrade/coverage_gate.py`, `tests/test_coverage_gate.py`, and `docs/coverage-gate-0.1*.md` are original additions for this repository branch.
- The adapter targets the public V0.7 `motion-ir/evidence-0.2` schema and existing FFprobe runtime. It does not copy the private V0.7.3 overlay, whose `cue_witness`/`adaptive_witness` imports are not present on this branch.
- Runtime code uses Python standard-library modules and the existing FFmpeg/ffprobe executable; tests use synthetic JSON packet fixtures and mock source metadata. No new third-party package, media, font, model weight, private user footage, Notion export, credential, OneTake code/template, or external asset is included.
- Existing upstream `LICENSE` and `NOTICE` remain unchanged. The new files are original project additions under the repository's existing Apache-2.0 licensing posture.
- The local 12-test run does not validate actual FFmpeg probing, complete repository regression, V0.8 integration, model understanding, audio, mobile playback or aesthetics. See `docs/coverage-gate-0.1-results.md`.
