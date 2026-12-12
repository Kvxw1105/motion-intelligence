import hashlib
import json
import math
from pathlib import Path

import pytest

from rea_upgrade import coverage_gate as gate


def make_packet(tmp_path: Path, *, duration=10.0, requested=10.0, hz=2.0, attachment_indices=(0, 6, 12, 19)):
    root = tmp_path / "packet"
    (root / "frames").mkdir(parents=True)
    expected = math.ceil(requested * hz - 1e-9)
    samples = expected
    observations = [{"id": f"f{i:05d}", "t": round(i / hz, 6)} for i in range(samples)]
    assets = []
    for i in attachment_indices:
        if i >= samples:
            continue
        rel = f"frames/f{i:05d}.jpg"
        data = f"frame-{i}".encode()
        (root / rel).write_bytes(data)
        assets.append({"id": f"f{i:05d}", "t": round(i / hz, 6), "path": rel, "sha256": hashlib.sha256(data).hexdigest(), "reasons": ["coverage"]})
    evidence = {
        "schema": gate.SCHEMA,
        "source": {"name": "fixture.mp4", "duration": duration, "width": 96, "height": 96, "rotation": 0},
        "clock": {"unit": "seconds", "basis": gate.CLOCK_BASIS, "hz": hz},
        "coverage": {"requested_s": requested, "samples": samples, "expected": expected, "complete": requested >= duration - gate.DURATION_TOLERANCE_S and samples >= expected - 1},
        "observations": observations,
        "assets": assets,
    }
    (root / "motion-ir.json").write_text(json.dumps(evidence), encoding="utf-8")
    return root, evidence


def fake_probe(_video):
    return {"duration": 10.0, "width": 96, "height": 96, "rotation": 0}


def test_complete_grid_passes_only_explicit_sampling_policy(monkeypatch, tmp_path):
    root, _ = make_packet(tmp_path)
    monkeypatch.setattr(gate, "probe_source", fake_probe)
    report = gate.audit("fake.mp4", root, max_gap_s=3.6)
    assert report["packet_integrity"] == "ATTACHMENT_HASHES_VERIFIED"
    assert report["full_overview_gate"] == "PASS_SAMPLING_POLICY_ONLY"
    assert report["grid"]["status"] == "FULL_GRID"
    assert report["attachments"]["max_gap_s"] == pytest.approx(3.5)


def test_no_gap_policy_does_not_claim_pass(monkeypatch, tmp_path):
    root, _ = make_packet(tmp_path)
    monkeypatch.setattr(gate, "probe_source", fake_probe)
    assert gate.audit("fake.mp4", root)["full_overview_gate"] == "NOT_EVALUATED"


def test_truncated_request_fails_even_when_packet_is_self_consistent(monkeypatch, tmp_path):
    root, _ = make_packet(tmp_path, requested=8.0, attachment_indices=(0, 5, 10, 15))
    monkeypatch.setattr(gate, "probe_source", fake_probe)
    report = gate.audit("fake.mp4", root, max_gap_s=3.0)
    assert report["full_overview_gate"] == "FAIL"
    assert report["grid"]["truncated_by_request"] is True
    assert report["grid"]["unmeasured_tail_estimate_s"] == pytest.approx(2.0)


def test_missing_observation_row_fails(monkeypatch, tmp_path):
    root, evidence = make_packet(tmp_path)
    evidence["observations"].pop()
    (root / "motion-ir.json").write_text(json.dumps(evidence), encoding="utf-8")
    monkeypatch.setattr(gate, "probe_source", fake_probe)
    with pytest.raises(gate.CoverageGateError, match="observation row count"):
        gate.audit("fake.mp4", root, max_gap_s=3.6)


def test_wrong_observation_clock_fails(monkeypatch, tmp_path):
    root, evidence = make_packet(tmp_path)
    evidence["observations"][4]["t"] = 2.25
    (root / "motion-ir.json").write_text(json.dumps(evidence), encoding="utf-8")
    monkeypatch.setattr(gate, "probe_source", fake_probe)
    with pytest.raises(gate.CoverageGateError, match="inconsistent ID or timestamp"):
        gate.audit("fake.mp4", root, max_gap_s=3.6)


def test_attachment_hash_tampering_fails(monkeypatch, tmp_path):
    root, _ = make_packet(tmp_path)
    (root / "frames/f00000.jpg").write_bytes(b"tampered")
    monkeypatch.setattr(gate, "probe_source", fake_probe)
    with pytest.raises(gate.CoverageGateError, match="SHA-256 mismatch"):
        gate.audit("fake.mp4", root, max_gap_s=3.6)


def test_path_traversal_fails(monkeypatch, tmp_path):
    root, evidence = make_packet(tmp_path)
    evidence["assets"][0]["path"] = "../outside.jpg"
    (root / "motion-ir.json").write_text(json.dumps(evidence), encoding="utf-8")
    monkeypatch.setattr(gate, "probe_source", fake_probe)
    with pytest.raises(gate.CoverageGateError, match="must stay inside"):
        gate.audit("fake.mp4", root, max_gap_s=3.6)


def test_attachment_clock_mismatch_fails(monkeypatch, tmp_path):
    root, evidence = make_packet(tmp_path)
    evidence["assets"][0]["t"] = 0.25
    (root / "motion-ir.json").write_text(json.dumps(evidence), encoding="utf-8")
    monkeypatch.setattr(gate, "probe_source", fake_probe)
    with pytest.raises(gate.CoverageGateError, match="does not match the observation grid"):
        gate.audit("fake.mp4", root, max_gap_s=3.6)


def test_declared_complete_flag_cannot_override_truncation(monkeypatch, tmp_path):
    root, evidence = make_packet(tmp_path, requested=8.0, attachment_indices=(0, 5, 10, 15))
    evidence["coverage"]["complete"] = True
    (root / "motion-ir.json").write_text(json.dumps(evidence), encoding="utf-8")
    monkeypatch.setattr(gate, "probe_source", fake_probe)
    with pytest.raises(gate.CoverageGateError, match="disagrees with independent scope"):
        gate.audit("fake.mp4", root, max_gap_s=3.0)


def test_source_duration_mismatch_fails(monkeypatch, tmp_path):
    root, _ = make_packet(tmp_path)
    monkeypatch.setattr(gate, "probe_source", lambda _p: {"duration": 11.0, "width": 96, "height": 96, "rotation": 0})
    with pytest.raises(gate.CoverageGateError, match="source duration does not match"):
        gate.audit("fake.mp4", root, max_gap_s=3.6)


def test_gap_policy_failure_is_not_semantic_failure(monkeypatch, tmp_path):
    root, _ = make_packet(tmp_path)
    monkeypatch.setattr(gate, "probe_source", fake_probe)
    report = gate.audit("fake.mp4", root, max_gap_s=2.0)
    assert report["full_overview_gate"] == "FAIL"
    assert report["attachments"]["policy_pass"] is False


def test_missing_asset_is_rejected(monkeypatch, tmp_path):
    root, _ = make_packet(tmp_path)
    (root / "frames/f00000.jpg").unlink()
    monkeypatch.setattr(gate, "probe_source", fake_probe)
    with pytest.raises(gate.CoverageGateError, match="attachment file is missing"):
        gate.audit("fake.mp4", root, max_gap_s=3.6)
