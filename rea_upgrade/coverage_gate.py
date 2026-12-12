"""Audit the declared observation scope of a motion-ir/evidence-0.2 packet.

This is a sampling/packet QA gate, not a semantic-completeness score. It uses
only the Python standard library plus the repository's existing ffprobe runtime.
"""
from __future__ import annotations

import argparse
import hashlib
import json
import math
import subprocess
from pathlib import Path
from typing import Any

SCHEMA = "motion-ir/evidence-0.2"
CLOCK_BASIS = "normalized video presentation grid"
TIME_TOLERANCE_S = 1e-5
DURATION_TOLERANCE_S = 1e-3


class CoverageGateError(ValueError):
    """Raised when the evidence packet is malformed or inconsistent."""


def probe_source(video: Path) -> dict[str, Any]:
    """Read authoritative video stream metadata through ffprobe."""
    command = [
        "ffprobe", "-v", "error", "-select_streams", "v:0",
        "-show_streams", "-show_format", "-of", "json", str(video),
    ]
    try:
        result = subprocess.run(command, capture_output=True, text=True, check=True)
    except (OSError, subprocess.CalledProcessError) as exc:
        raise CoverageGateError(f"ffprobe failed: {type(exc).__name__}") from exc
    try:
        payload = json.loads(result.stdout)
        stream = payload["streams"][0]
        duration = float(stream.get("duration") or payload["format"].get("duration") or 0)
        rotation = next(
            (int(item.get("rotation", 0)) for item in stream.get("side_data_list", []) if "rotation" in item),
            0,
        )
        width, height = int(stream["width"]), int(stream["height"])
    except (KeyError, IndexError, TypeError, ValueError, json.JSONDecodeError) as exc:
        raise CoverageGateError("ffprobe returned incomplete video metadata") from exc
    if not math.isfinite(duration) or duration <= 0 or width <= 0 or height <= 0:
        raise CoverageGateError("source duration or dimensions are invalid")
    if rotation % 180:
        width, height = height, width
    return {"duration": duration, "width": width, "height": height, "rotation": rotation}


def _sha256(path: Path) -> str:
    digest = hashlib.sha256()
    with path.open("rb") as handle:
        for chunk in iter(lambda: handle.read(1024 * 1024), b""):
            digest.update(chunk)
    return digest.hexdigest()


def _safe_asset_path(root: Path, relative: str) -> Path:
    if not isinstance(relative, str) or not relative:
        raise CoverageGateError("asset path is missing")
    rel = Path(relative)
    if rel.is_absolute() or ".." in rel.parts:
        raise CoverageGateError("asset path must stay inside the evidence packet")
    resolved_root = root.resolve()
    resolved = (root / rel).resolve()
    if resolved != resolved_root and resolved_root not in resolved.parents:
        raise CoverageGateError("asset path escapes the evidence packet")
    return resolved


def evaluate_coverage(
    source_duration_s: float,
    sample_hz: float,
    coverage: dict[str, Any],
    observations: list[dict[str, Any]],
    assets: list[dict[str, Any]],
    max_gap_s: float | None = None,
) -> dict[str, Any]:
    """Check source extent, normalized observation clock and attachment gaps.

    A full grid means the declared normalized sampling grid reaches the source
    duration (with the producer's documented one-tick decode tolerance). It does
    not mean every native frame was inspected or every semantic event was seen.
    """
    if not math.isfinite(source_duration_s) or source_duration_s <= 0:
        raise CoverageGateError("source duration must be finite and positive")
    if not math.isfinite(sample_hz) or sample_hz <= 0:
        raise CoverageGateError("sample rate must be finite and positive")
    if max_gap_s is not None and (not math.isfinite(max_gap_s) or max_gap_s <= 0):
        raise CoverageGateError("max_gap_s must be finite and positive")

    try:
        requested_s = float(coverage["requested_s"])
        samples = coverage["samples"]
        expected = coverage["expected"]
        declared_complete = coverage["complete"]
    except (KeyError, TypeError, ValueError) as exc:
        raise CoverageGateError("coverage declaration is incomplete") from exc
    if not math.isfinite(requested_s) or not 0 < requested_s <= source_duration_s + DURATION_TOLERANCE_S:
        raise CoverageGateError("requested observation extent is outside the source")
    expected_calculated = math.ceil(requested_s * sample_hz - 1e-9)
    if type(samples) is not int or type(expected) is not int:
        raise CoverageGateError("sample counts must be integers")
    if expected != expected_calculated or not 1 <= samples <= expected:
        raise CoverageGateError("declared sample counts do not match the normalized grid")
    if not isinstance(observations, list) or len(observations) != samples:
        raise CoverageGateError("observation row count does not match coverage.samples")

    for index, row in enumerate(observations):
        try:
            frame_id, timestamp = row["id"], float(row["t"])
        except (KeyError, TypeError, ValueError) as exc:
            raise CoverageGateError(f"observation row {index} is incomplete") from exc
        if not math.isfinite(timestamp) or frame_id != f"f{index:05d}" or abs(timestamp - index / sample_hz) > TIME_TOLERANCE_S:
            raise CoverageGateError(f"observation row {index} has an inconsistent ID or timestamp")

    truncated = requested_s < source_duration_s - DURATION_TOLERANCE_S
    shortfall = expected - samples
    full_grid = not truncated and shortfall <= 1
    if type(declared_complete) is not bool or declared_complete != full_grid:
        raise CoverageGateError("producer coverage.complete disagrees with independent scope calculation")

    if not isinstance(assets, list) or not assets:
        raise CoverageGateError("at least one model attachment is required")
    attachment_times: list[float] = []
    seen_ids: set[str] = set()
    for asset in assets:
        try:
            asset_id, timestamp = asset["id"], float(asset["t"])
        except (KeyError, TypeError, ValueError) as exc:
            raise CoverageGateError("attachment metadata is incomplete") from exc
        if not math.isfinite(timestamp) or not 0 <= timestamp < source_duration_s:
            raise CoverageGateError("attachment timestamp is outside the source")
        grid_index = round(timestamp * sample_hz)
        if (
            abs(timestamp - grid_index / sample_hz) > TIME_TOLERANCE_S
            or not 0 <= grid_index < samples
            or asset_id != f"f{grid_index:05d}"
        ):
            raise CoverageGateError("attachment ID or timestamp does not match the observation grid")
        if asset_id in seen_ids:
            raise CoverageGateError("duplicate attachment ID")
        seen_ids.add(asset_id)
        attachment_times.append(timestamp)

    attachment_times.sort()
    boundaries = [0.0, *attachment_times, source_duration_s]
    gaps = [
        {"start_s": start, "end_s": end, "duration_s": end - start}
        for start, end in zip(boundaries, boundaries[1:])
        if end > start
    ]
    gaps.sort(key=lambda gap: (-gap["duration_s"], gap["start_s"]))
    maximum_gap = gaps[0]["duration_s"] if gaps else 0.0
    policy_pass = None if max_gap_s is None else maximum_gap <= max_gap_s + TIME_TOLERANCE_S
    estimated_grid_extent = min(requested_s, samples / sample_hz)
    if not full_grid or policy_pass is False:
        gate = "FAIL"
    elif policy_pass is None:
        gate = "NOT_EVALUATED"
    else:
        gate = "PASS_SAMPLING_POLICY_ONLY"

    return {
        "schema": "motionfoundry.coverage-gate/0.1",
        "grid": {
            "status": "FULL_GRID" if full_grid else "PARTIAL_GRID",
            "source_duration_s": source_duration_s,
            "requested_s": requested_s,
            "sample_hz": sample_hz,
            "sample_count": samples,
            "expected_count": expected,
            "shortfall_count": shortfall,
            "last_sample_t": observations[-1]["t"],
            "grid_extent_estimate_s": estimated_grid_extent,
            "unmeasured_tail_estimate_s": max(0.0, source_duration_s - estimated_grid_extent),
            "truncated_by_request": truncated,
        },
        "attachments": {
            "count": len(attachment_times),
            "first_t": attachment_times[0],
            "last_t": attachment_times[-1],
            "max_gap_s": maximum_gap,
            "gaps": gaps,
            "policy_max_gap_s": max_gap_s,
            "policy_pass": policy_pass,
        },
        "full_overview_gate": gate,
        "limits": [
            "Normalized grid coverage is not native-frame coverage; sparse images cannot prove absence of events between sampled times.",
            "The maximum-gap policy is caller supplied and task specific, not a semantic completeness guarantee.",
            "This gate validates packet metadata and attachment bytes; it does not evaluate model understanding or visual quality.",
        ],
    }


def audit(video: str | Path, packet_dir: str | Path, max_gap_s: float | None = None) -> dict[str, Any]:
    video_path, root = Path(video), Path(packet_dir)
    ir_path = root / "motion-ir.json"
    if not ir_path.is_file():
        raise CoverageGateError("motion-ir.json is missing from the evidence packet")
    try:
        evidence = json.loads(ir_path.read_text(encoding="utf-8"))
    except (OSError, json.JSONDecodeError) as exc:
        raise CoverageGateError("motion-ir.json cannot be read") from exc
    if not isinstance(evidence, dict) or evidence.get("schema") != SCHEMA:
        schema = evidence.get("schema") if isinstance(evidence, dict) else None
        raise CoverageGateError(f"unsupported evidence schema: {schema!r}")
    try:
        source = evidence["source"]
        clock = evidence["clock"]
        coverage = evidence["coverage"]
        observations = evidence["observations"]
        assets = evidence["assets"]
        hz = float(clock["hz"])
    except (KeyError, TypeError, ValueError) as exc:
        raise CoverageGateError("evidence packet is missing required fields") from exc
    if not all(isinstance(value, dict) for value in (source, clock, coverage)) or not isinstance(observations, list) or not isinstance(assets, list):
        raise CoverageGateError("evidence packet fields have invalid container types")
    if clock.get("unit") != "seconds" or clock.get("basis") != CLOCK_BASIS:
        raise CoverageGateError("unsupported evidence clock")

    actual = probe_source(video_path)
    for key in ("width", "height", "rotation"):
        if source.get(key) != actual[key]:
            raise CoverageGateError(f"source metadata mismatch: {key}")
    try:
        declared_duration = float(source["duration"])
    except (KeyError, TypeError, ValueError) as exc:
        raise CoverageGateError("source duration is missing") from exc
    if not math.isfinite(declared_duration) or abs(declared_duration - actual["duration"]) > DURATION_TOLERANCE_S:
        raise CoverageGateError("source duration does not match ffprobe")

    result = evaluate_coverage(actual["duration"], hz, coverage, observations, assets, max_gap_s)
    verified_assets = []
    for asset in assets:
        path = _safe_asset_path(root, asset.get("path"))
        if not path.is_file():
            raise CoverageGateError(f"attachment file is missing: {asset.get('id')}")
        expected_hash = asset.get("sha256")
        if not isinstance(expected_hash, str) or _sha256(path) != expected_hash:
            raise CoverageGateError(f"attachment SHA-256 mismatch: {asset.get('id')}")
        verified_assets.append(asset["id"])
    return {
        "packet_integrity": "ATTACHMENT_HASHES_VERIFIED",
        "verified_asset_ids": verified_assets,
        "source_metadata": actual,
        **result,
    }


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("video", help="source video file")
    parser.add_argument("packet", help="directory containing motion-ir.json and frames/")
    parser.add_argument("--max-gap-s", type=float, help="task-specific maximum blind interval")
    parser.add_argument("--out", type=Path, help="optional JSON report path")
    parser.add_argument("--require-overview", action="store_true", help="exit 2 unless full grid and gap policy pass")
    args = parser.parse_args(argv)
    if args.require_overview and args.max_gap_s is None:
        parser.error("--require-overview requires an explicit --max-gap-s")
    try:
        report = audit(args.video, args.packet, args.max_gap_s)
    except CoverageGateError as exc:
        parser.exit(2, f"coverage gate: FAIL: {exc}\n")
    serialized = json.dumps(report, ensure_ascii=False, indent=2, allow_nan=False)
    if args.out:
        args.out.write_text(serialized + "\n", encoding="utf-8")
    print(serialized)
    if args.require_overview and report["full_overview_gate"] != "PASS_SAMPLING_POLICY_ONLY":
        return 2
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
