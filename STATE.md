# STATE.md — 当前状态与接管入口

> 本文件是本仓库状态的唯一事实来源，也是后续接管开发（ChatGPT / Muse / Dot / Codex）的入口。开工先读本文件、`PROVENANCE.md`、`AGENTS.md`；收工回写本文件与 `CHANGELOG.md`。

## 一句话状态

仓库已于 2026-12-08 初始化：rea-video 上游基线全量继承、独立建仓并推送至 GitHub 公开仓库；安装与案例运行基线见下方「验证基线」。

## 基线信息

- 本仓库：motion-intelligence（公开），本地路径 `~/workspace/motion-intelligence`
- 上游基线：JuneYaooo/rea-video @ `c02a5b71758c57a59cab84f9803d0121a201591e`（2026-12-07）
- 继承方式：源码复制 + 独立 Git 历史（非 Fork，无上游 remote）
- 许可证：Apache-2.0（根 LICENSE 与 NOTICE 原样保留）；权利检查与风险项见 `PROVENANCE.md`
- 安全扫描：2026-12-08 全仓扫描零命中，无剔除（口径见 `PROVENANCE.md`）

## 验证基线（2026-12-08 实测，本机 Python 3.12.3 + ffmpeg）

- 依赖安装：`pip install -e .` 成功（约 46 秒，rea-video 0.1.0，含 videomd 1.2.0、onnxruntime、opencv-python-headless 等）；可选 extras `[ocr,asr,dev]` 亦安装成功（约 27 秒，sherpa-onnx、rapidocr-onnxruntime、pytest）。注意 rapidocr 会拉入 opencv-python（GUI 版），已按上游口径卸载并强制重装 headless 版（cv2 4.14.0 验证通过）。
- `rea-video --help` 冒烟：通过，退出码 0，27 个子命令完整列出。
- 真实案例运行：`rea-video decompose --no-vlm` 跑 `docs/cases/videos/dual_role.mp4`（480×854、19.04 秒），退出码 0，总耗时 410.5 秒。检出 10 个镜头并全部给出确定性分类；总判定为混合制作（代码/模板渲染 59% + AI 生成视频 41%），整体置信度 0.567；产物含 breakdown.json、report.html / report.md、VIDEO.md 拆片包、storyboard.jpg（样例输出约 13 MB）。ASR 成功：SenseVoice 模型（约 239 MB）经代理下载完成并转写；OCR/剪辑包装层完成（字幕时间轴 13 句、贴纸 3 处）。
- 已知基线问题（均为模型下载经本机代理时读超时，管线已自动降级、不影响主流程退出码）：① 人声/配乐分离失败（UVR MDX-Net 约 67 MB 下载超时）；② 人脸检测 YuNet 模型下载超时，降级 Haar 或跳过；③ 说话人分离失败（说话人模型约 35 MB 下载超时）。后续在本机复跑前先预热 `~/.cache/rea-video/models` 可消除。
- 未开 VLM：本轮无 VLM 凭据，实拍/AI 区分只靠确定性取证，置信度有限；配好 VLM 后加 `--vlm` 重跑同一案例可得对照基线。
- 原版测试：上游公开仓库不带测试集（`tests/`、`eval/*` 为作者本地资产，仅 `eval/RESULTS.md` 入仓），无从运行——这是上游事实，非本仓库缺失。

## 下一步

1. 定位 rea-video-upgrade V0.1 增强工程（位置待主人确认），做差异盘点后作为下一次集成并入。
2. 逐项核实运行时自动下载模型的许可证（UVR MDX-Net、BandIt v2、SenseVoice、说话人模型），结果回写 `PROVENANCE.md`。
3. 按 `ROADMAP.md` 吸收方向逐项立项，从 OpenMotion 的可编辑工程能力开始评估。

## 阻塞项

- rea-video-upgrade V0.1 工程位置未确认（本机检索未找到），集成无法启动，等主人给出实际路径或名称。
- 模型许可证未核：不阻塞本地研究与运行，阻塞模型权重的再分发与商用打包。


## V0.3 development branch checkpoint (2026-12-08)

Supersedes the initialization-only status for this branch: V0.1 and V0.2 modules are present and their nine regression tests pass; V0.3 adds restricted chromatic rectangular object inversion and editable vector reconstruction. All 13 tests passed in the development runtime. See docs/motion-intelligence-inverse-v03.md and docs/motion-intelligence-v03-test-results.txt. No general tracking or model quality gain claimed. Browser rendering blocked; Python vector MP4 validated. Next: robust multi-object association, occlusion uncertainty and piecewise motion/scene graph. This branch has not been merged into main.


## V0.4 development branch checkpoint (2026-12-08)

Current development branch: mie/v0.4-scene, based on 6925a32104e304ebd50489e49d0d942fe82964d4. All 18 tests passed (13 inherited + 5 new). New modules perform bounded planar multi-object association, observation gap and handoff hypotheses, segmented editable keyframes, and source-independent vector rendering. Synthetic 96-frame comparison SSIM 0.989495 / edge F1 0.974815; 187 observations compressed to 27 geometry keyframes across four visible runs. See docs/motion-intelligence-scene-v04.md, docs/motion-intelligence-v04-summary.json and test log. No general occlusion reconstruction, causal proof, model A/B gain or continuous playback validation claimed. Next: camera/background separation, explicit uncertain layer relations and occlusion-aware reconstruction, hard negatives. Main unchanged.


## V0.5 development branch checkpoint (2026-12-08)

Current development branch: mie/v0.5-spatial, based on 0d2a62f46bb014555a45f0fca7a47021cf8634f1. All 23 tests passed (18 inherited + 5 new). Bounded 2-D similarity registration, local layer motion, overlap ownership hypotheses, vector reconstruction of neutral disk texture and colored disks. Two 72-frame synthetic clips, SSIM 0.960594 / 0.964167; translation component RMSE 0.308320 / 0.424915 px. No general 3-D recovery, physical camera calibration, general segmentation, material recovery, external benchmark or model uplift claimed. Adjacent registration may drift. Next: evidence-to-director bridge and portable creative packages; diversify beyond geometric fixtures, integrate upstream semantic evidence and validate authored realistic motion samples. Main unchanged. See docs/motion-intelligence-spatial-v05.md and summary/test log.


## V0.6 development branch checkpoint (2026-12-08)

Current development branch: mie/v0.6-director, based on 5faf1f1c6a2a950d9a9375a9fbc9a5571dfbffa3. All 30 tests passed (23 inherited + 7 new). Director IR bridge from measured V0.2 evidence and authored semantic annotations; optional upstream breakdown adapter, four linked UI recipes, deterministic rendering, measured layout/hold proof, stale-proof check and hashed A/B/C evaluation manifests. Three 10-second 960x540 24fps MP4s actually rendered locally. Controlled shared-vocabulary reference/rebuild comparison: 120 sampled frame pairs, SSIM 0.991869 / edge F1 0.968742, flow error 29.12935 px/s, synthetic cue MAE 0.006s; both reconstructed and themed outputs pass numeric hold proofs. Not blind reconstruction, not general semantic inference, no live upstream decompose run or external model calls, no verified model uplift or human aesthetic/listening verdict. Next: heterogeneous reference benchmark and source-independent semantic integration. See docs/motion-intelligence-director-v06.md. Main unchanged.


## V0.7 development branch checkpoint (2026-12-08)

Current development branch: mie/v0.7-open-world, based on 03d094f41b79e93fc583f5f6ecad6beb79a64c16. All 38 tests passed (30 inherited + 8 new). External reference examples from pinned Matplotlib source were verified and locally rendered: traveling wave and rain. Pixel-driven wave candidate yielded held-out centerline RMSE 0.640880 px (frozen-phase baseline 53.579185 px), foreground IoU 0.472735, symmetric distance 0.316576 px over 50 decoded frames. Motion mechanism recovered, full appearance fidelity not passed; rain rejected as unknown. Source-bound context links and three model packet profiles implemented; actual rea-video decompose, OCR/VLM and provider trials not executed. Same-project examples, not blind or broad heterogeneous benchmark. No third-party source or media published in this commit. Next: independent second-project benchmark, actual semantic intake, particle lifecycle mechanism with hard negatives and portable model trial. Main unchanged. See docs/motion-intelligence-open-world-v07.md and summary/test log.


## 2026-12-12 — Coverage Gate 0.1 draft integration candidate

- Development branch: `mie/coverage-gate-0.1`, based on public `mie/v0.7-open-world` at `76faaab71ee859909b0f4cccdaaebed1d2c2fddc`. The branch is isolated from `main` and the Gemini/Antigravity V0.8 local worktree.
- Add an independently authored adapter for the public `motion-ir/evidence-0.2` packet. The private V0.7.3 overlay was not copied byte-for-byte because its legacy cue-witness modules are absent from this public branch.
- Checks source metadata against FFprobe, requested extent, sample counts, normalized observation timestamps, attachment IDs/timestamps, packet-local file paths and attachment SHA-256. Reports head/inter-frame/tail gaps and requires a caller-supplied gap policy before returning `PASS_SAMPLING_POLICY_ONLY`.
- Local tests: `python -m pytest -q tests/test_coverage_gate.py` → **12 passed in 0.06s**. Synthetic evidence fixtures; ffprobe metadata mocked. Actual media integration and full project regression remain unverified.
- `pyproject.toml` package discovery now includes `rea_upgrade*`.
- No private media, personal information, credentials, model weights, external assets or restricted OneTake code/templates included. Root LICENSE/NOTICE unchanged.
- This is an isolated public draft branch / Draft PR candidate only. Do not merge until real ffprobe/media integration, packaging smoke, and target-branch regression are run. V0.8 active-probe integration is pending access to its actual source/schema.

- Draft review: [PR #1 — Coverage Gate 0.1](https://github.com/Kvxw1105/motion-intelligence/pull/1), targeting `mie/v0.7-open-world`; open, draft, not merged. Branch head at PR creation: `204b4e5ff80e3ee10d307445b9d9618f0980a6c1`.
