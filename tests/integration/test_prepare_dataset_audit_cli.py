import json
from pathlib import Path

from plate_vision.data.cli import main, parse_args, run_prepare_dataset


def test_prepare_dataset_writes_audit_report(tmp_path: Path) -> None:
    output_dir = tmp_path / "prepared_audit"
    exit_code = main(
        [
            "--output-dir",
            str(output_dir),
            "--country-code",
            "TR",
            "--synthetic-count",
            "12",
            "--seed",
            "7",
            "--write-audit-report",
        ]
    )
    assert exit_code == 0

    audit_path = output_dir / "dataset_audit_report.json"
    summary_path = output_dir / "dataset_summary.json"
    assert audit_path.exists()
    assert summary_path.exists()

    summary = json.loads(summary_path.read_text(encoding="utf-8"))
    report = json.loads(audit_path.read_text(encoding="utf-8"))
    assert summary["audit_report_path"] == str(audit_path)
    assert summary["audit_passed"] is True
    assert report["passed"] is True
    assert report["total_records"] == 12
    assert report["cross_split_leakage_sha256_count"] == 0
    assert report["duplicate_sha256_count"] == 0
    assert report["out_of_bounds_bbox_count"] == 0
    assert sum(report["split_counts"].values()) == 12


def test_prepare_dataset_skips_audit_report_without_flag(tmp_path: Path) -> None:
    output_dir = tmp_path / "prepared_no_audit"
    args = parse_args(
        [
            "--output-dir",
            str(output_dir),
            "--synthetic-count",
            "10",
            "--seed",
            "5",
        ]
    )
    summary = run_prepare_dataset(args)
    assert "audit_report_path" not in summary
    assert not (output_dir / "dataset_audit_report.json").exists()
