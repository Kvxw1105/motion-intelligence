# Coverage Gate 0.1 — verification record

- Base: public `mie/v0.7-open-world` at `76faaab71ee859909b0f4cccdaaebed1d2c2fddc`.
- Adaptation: independent module for the public `motion-ir/evidence-0.2` schema; no private `cue_witness.py` or `adaptive_witness.py` imports.
- Tests: `python -m pytest -q tests/test_coverage_gate.py`.
- Test scope: synthetic JSON evidence packets, mocked ffprobe metadata, attachment SHA-256 tampering, path traversal, truncated requests, bad observation clocks, inconsistent producer completion flags and source metadata mismatch.
- Not tested here: full V0.7 suite (the public branch contains no tracked tests directory), actual FFmpeg/ffprobe media integration, Gemini V0.8 schema integration, model calls, semantic recall, audio QA, mobile playback or aesthetic quality.

This PR is a draft integration candidate. Do not merge or describe it as production-ready until actual media integration and the target branch's regression suite have been run.
