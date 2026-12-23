from __future__ import annotations

import pandas as pd
import pytest
from typer.testing import CliRunner

from climate_media.cli import app

runner = CliRunner()


def test_import_writes_outputs(synth_csv, tmp_path):
    out = tmp_path / "out"
    result = runner.invoke(app, ["import", synth_csv, "--output", str(out)])
    assert result.exit_code == 0, result.output
    assert (out / "articles_normalized.csv").exists()
    assert (out / "articles_quality_report.json").exists()
    assert (out / "articles_validation_report.json").exists()


def test_import_strict_fails_on_errors(synth_csv, tmp_path):
    out = tmp_path / "out"
    result = runner.invoke(app, ["import", synth_csv, "--output", str(out), "--strict"])
    assert result.exit_code == 1


def test_validate_strict_fails_on_errors(synth_csv):
    result = runner.invoke(app, ["validate", synth_csv, "--strict"])
    assert result.exit_code == 1
    assert "duplicate_id" in result.output


def test_validate_clean_passes(tmp_path):
    path = tmp_path / "clean.csv"
    pd.DataFrame({"doc_id": ["C1"], "body": ["text"]}).to_csv(path, index=False)
    result = runner.invoke(app, ["validate", str(path), "--strict"])
    assert result.exit_code == 0, result.output


def test_export_csv(synth_csv, tmp_path):
    out = tmp_path / "normalized.csv"
    result = runner.invoke(app, ["export", synth_csv, str(out)])
    assert result.exit_code == 0, result.output
    assert out.exists()

    df = pd.read_csv(out, dtype=str, keep_default_na=False)
    assert "std_article_id" in df.columns
    assert "extra_notes" in df.columns
