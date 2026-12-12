# Coverage Gate 0.1 — observation scope and clock integrity

Status: draft integration candidate for `motion-visual-qa`. This module is adapted to the public `mie/v0.7-open-world` evidence schema (`motion-ir/evidence-0.2`). It is not a semantic-completeness score and does not claim model-quality uplift.

## Why

A self-consistent evidence packet can still describe only a prefix of its source video. The V0.7 evidence producer records `source.duration`, `clock.hz`, `coverage.requested_s/samples/expected/complete`, every normalized-grid observation, and a smaller `assets` list of model attachments. These are separate facts and must not be conflated.

## Contract

`rea_upgrade.coverage_gate.audit(video, packet_dir, max_gap_s=None)` independently reads source metadata with `ffprobe`, loads `motion-ir.json`, validates schema and clock, compares source duration/dimensions/rotation, checks observation count and timestamps against the declared normalized grid, checks attachment IDs/timestamps, constrains attachment paths to the packet directory, and verifies each attached file's SHA-256. It reports blind intervals including the head and tail.

The gap threshold is caller supplied and task specific. Without it, the gate returns `NOT_EVALUATED`; with a full source grid and passing policy it returns `PASS_SAMPLING_POLICY_ONLY`. It returns `FAIL` for a partial source request or a failed gap policy. `--require-overview` requires an explicit `--max-gap-s` and exits 2 on failure.

## Important limits

- `FULL_GRID` means the declared normalized sampling grid reaches the source duration, with the producer's one-tick decode tolerance. It does not mean every native frame was inspected.
- Sparse attachments cannot prove there was no event between two sampled frames.
- A passing caller gap policy is not proof of semantic completeness.
- This checks packet metadata and attachment bytes. It does not call a model, infer meaning, compare renders, or validate audio.
- A targeted local probe should be labelled partial and must not be presented as a whole-video overview.

## Reproduction

```bash
python -m pytest -q tests/test_coverage_gate.py
python -m rea_upgrade.coverage_gate /path/to/source.mp4 /path/to/evidence-packet --max-gap-s 2.0 --require-overview
```

Tests use synthetic packet fixtures and monkeypatched source metadata; they do not require downloading media or model weights. Runtime audit requires the repository's existing FFmpeg/ffprobe runtime.

## Provenance

The implementation and tests are original additions for this repository branch. They use Python standard-library modules and the repository's existing V0.7 `motion-ir/evidence-0.2` contract. No third-party code, video, font, model weight, private user footage, Notion export, OneTake code/template, credential, or private experiment packet is included. Existing upstream Apache-2.0 `LICENSE` and `NOTICE` remain unchanged. This is a narrow public adapter; it is not a byte-for-byte copy of the private V0.7.3 overlay, which depends on private legacy cue-witness modules absent from the public V0.7 branch.

## Next integration checkpoint

Before integrating into Gemini/Antigravity V0.8, read its actual active-probe schema and map source duration, requested scope, observation clock, attachment clock, and partial/full request status. Do not extend the old V0.7.3 heuristic sampling thresholds. Full V0.7 and V0.8 integration, model A/B, full-render QA, and mobile/audio review remain unverified.
