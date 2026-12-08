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

## 验证基线

- 依赖安装：待本轮验证后补录
- `rea-video --help` 冒烟：待本轮验证后补录
- 真实案例运行：待本轮验证后补录
- 原版测试：上游公开仓库不带测试集（`tests/`、`eval/*` 为作者本地资产，仅 `eval/RESULTS.md` 入仓），无从运行——这是上游事实，非本仓库缺失。

## 下一步

1. 定位 rea-video-upgrade V0.1 增强工程（位置待主人确认），做差异盘点后作为下一次集成并入。
2. 逐项核实运行时自动下载模型的许可证（UVR MDX-Net、BandIt v2、SenseVoice、说话人模型），结果回写 `PROVENANCE.md`。
3. 按 `ROADMAP.md` 吸收方向逐项立项，从 OpenMotion 的可编辑工程能力开始评估。

## 阻塞项

- rea-video-upgrade V0.1 工程位置未确认（本机检索未找到），集成无法启动，等主人给出实际路径或名称。
- 模型许可证未核：不阻塞本地研究与运行，阻塞模型权重的再分发与商用打包。
