"""Command-line interface for Phase 1 data processing."""

from __future__ import annotations

from datetime import date
from pathlib import Path
from typing import Optional

import typer
from dotenv import load_dotenv

from .config import FieldMapping
from .export import write_dataset
from .include_id import DEFAULT_INCLUDE_ID_MAPPING
from .models import Article, IssueSeverity, QualitySummary, ValidationReport
from .pipeline import process
from .prompting import PromptBuilder, load_prompt_version, save_prompt_artifact

load_dotenv()

DEFAULT_CODEBOOK = "codebook/codebook_v0.4_pilot.md"
DEFAULT_PROMPTS_DIR = "prompts"

app = typer.Typer(
    name="climate-media",
    help=(
        "Comparative Media Coverage of Climate-Related Extreme Weather Events "
        "— Phase 1 data processing + Phase 2A prompt building."
    ),
    no_args_is_help=True,
)


def _load_mapping(config_path: Optional[str]) -> FieldMapping:
    if config_path:
        return FieldMapping.from_yaml(config_path)
    return FieldMapping()


def _parse_date(value: str) -> date:
    try:
        return date.fromisoformat(value)
    except ValueError as exc:
        raise typer.BadParameter(
            f"Invalid date {value!r}; expected YYYY-MM-DD."
        ) from exc


def _print_validation(report: ValidationReport) -> None:
    typer.echo(f"Validated {report.total} article(s).")
    if not report.issues:
        typer.echo("No validation issues found.")
        return
    for issue in report.issues:
        tag = "ERROR" if issue.severity is IssueSeverity.ERROR else "WARNING"
        typer.echo(f"[{tag}] {issue.issue_type.value}: {issue.message} (count={issue.count})")
        if issue.affected_ids:
            typer.echo(f"    affected ids: {issue.affected_ids}")
        if issue.affected_rows:
            typer.echo(f"    affected rows (0-based): {issue.affected_rows}")


def _print_summary(summary: QualitySummary) -> None:
    typer.echo(f"Quality summary (source: {summary.source_file}):")
    typer.echo(f"  rows: {summary.n_rows}")
    typer.echo(f"  unique ids: {summary.n_unique_ids}")
    typer.echo(f"  missing id: {summary.n_missing_id}")
    typer.echo(f"  duplicate id rows (beyond first occurrence): {summary.n_duplicate_id}")
    typer.echo(f"  missing text: {summary.n_missing_text}")
    typer.echo(f"  empty (whitespace-only) text: {summary.n_empty_text}")
    typer.echo(f"  missing outlet: {summary.n_missing_outlet}")
    typer.echo(f"  missing region: {summary.n_missing_region}")
    typer.echo(f"  missing title: {summary.n_missing_title}")
    typer.echo(f"  missing url: {summary.n_missing_url}")
    typer.echo(f"  unparseable date: {summary.n_invalid_date}")
    typer.echo(f"  date range: {summary.date_min} .. {summary.date_max}")
    typer.echo(f"  outlets: {summary.outlet_counts}")
    typer.echo(f"  regions: {summary.region_counts}")
    if summary.date_range_min is not None or summary.date_range_max is not None:
        typer.echo(f"  configured research period: {summary.date_range_min} .. {summary.date_range_max}")
        typer.echo(
            f"  articles outside research period (informational, not excluded): "
            f"{summary.n_outside_date_range}"
        )


@app.command("import")
def import_data(
    source: str = typer.Argument(..., help="Path to the source .xlsx or .csv file."),
    output_dir: str = typer.Option(
        "data/processed", "--output", "-o", help="Directory for the normalized dataset and reports."
    ),
    mapping_config: Optional[str] = typer.Option(
        None, "--mapping-config", "-m", help="YAML field-mapping config file."
    ),
    column_prefix: Optional[str] = typer.Option(
        None, "--column-prefix", help="Prefix for standardized columns (default 'std_')."
    ),
    include_id_mapping: Optional[str] = typer.Option(
        DEFAULT_INCLUDE_ID_MAPPING,
        "--include-id-mapping",
        help="Path to the persisted Global_ID -> Include_ID mapping JSON (reused across imports).",
    ),
    min_date: Optional[str] = typer.Option(
        None, "--min-date", help="Informational research-period lower bound (YYYY-MM-DD); never excludes rows."
    ),
    max_date: Optional[str] = typer.Option(
        None, "--max-date", help="Informational research-period upper bound (YYYY-MM-DD); never excludes rows."
    ),
    strict: bool = typer.Option(
        False, "--strict", help="Exit non-zero if validation errors are found."
    ),
) -> None:
    """Import a source file: validate, summarize quality, write a normalized dataset."""
    fm = _load_mapping(mapping_config)
    if column_prefix is not None:
        fm = fm.model_copy(update={"column_prefix": column_prefix})

    date_min = _parse_date(min_date) if min_date else None
    date_max = _parse_date(max_date) if max_date else None
    result = process(
        source,
        fm,
        include_id_mapping=include_id_mapping,
        date_range_min=date_min,
        date_range_max=date_max,
    )

    typer.echo(f"Resolved field mapping: {result.column_map}")
    _print_validation(result.validation_report)
    _print_summary(result.quality_summary)

    out = Path(output_dir)
    out.mkdir(parents=True, exist_ok=True)
    stem = Path(source).stem

    normalized_path = write_dataset(result.normalized_df, out / f"{stem}_normalized.csv")
    quality_path = out / f"{stem}_quality_report.json"
    validation_path = out / f"{stem}_validation_report.json"
    quality_path.write_text(result.quality_summary.model_dump_json(indent=2), encoding="utf-8")
    validation_path.write_text(result.validation_report.model_dump_json(indent=2), encoding="utf-8")

    typer.echo(f"\nWrote: {normalized_path}")
    typer.echo(f"Wrote: {quality_path}")
    typer.echo(f"Wrote: {validation_path}")
    if result.include_id_mapping_path:
        typer.echo(f"Wrote include-id mapping: {result.include_id_mapping_path}")

    if strict and not result.validation_report.is_valid:
        raise typer.Exit(code=1)


@app.command()
def validate(
    source: str = typer.Argument(..., help="Path to the source .xlsx or .csv file."),
    mapping_config: Optional[str] = typer.Option(
        None, "--mapping-config", "-m", help="YAML field-mapping config file."
    ),
    output: Optional[str] = typer.Option(
        None, "--output", "-o", help="Optional path to write the JSON validation report."
    ),
    strict: bool = typer.Option(
        False, "--strict", help="Exit non-zero if validation errors are found."
    ),
) -> None:
    """Validate a source file and print the validation report."""
    fm = _load_mapping(mapping_config)
    result = process(source, fm)

    typer.echo(f"Resolved field mapping: {result.column_map}")
    _print_validation(result.validation_report)

    if output:
        out_path = Path(output)
        out_path.parent.mkdir(parents=True, exist_ok=True)
        out_path.write_text(result.validation_report.model_dump_json(indent=2), encoding="utf-8")
        typer.echo(f"Report written to {out_path}")

    if strict and not result.validation_report.is_valid:
        raise typer.Exit(code=1)


@app.command()
def export(
    source: str = typer.Argument(..., help="Path to the source .xlsx or .csv file."),
    output: str = typer.Argument(
        ..., help="Output path; format inferred from extension (.csv/.xlsx/.parquet)."
    ),
    mapping_config: Optional[str] = typer.Option(
        None, "--mapping-config", "-m", help="YAML field-mapping config file."
    ),
    column_prefix: Optional[str] = typer.Option(
        None, "--column-prefix", help="Prefix for standardized columns (default 'std_')."
    ),
    include_id_mapping: Optional[str] = typer.Option(
        DEFAULT_INCLUDE_ID_MAPPING,
        "--include-id-mapping",
        help="Path to the persisted Global_ID -> Include_ID mapping JSON (reused across imports).",
    ),
) -> None:
    """Export a normalized dataset (standardized + original columns)."""
    fm = _load_mapping(mapping_config)
    if column_prefix is not None:
        fm = fm.model_copy(update={"column_prefix": column_prefix})

    result = process(source, fm, include_id_mapping=include_id_mapping)
    write_dataset(result.normalized_df, output)
    typer.echo(f"Wrote {output}")
    if result.include_id_mapping_path:
        typer.echo(f"Wrote include-id mapping: {result.include_id_mapping_path}")


@app.command("build-prompt")
def build_prompt(
    article_id: str = typer.Option(
        ..., "--article-id", help="Article identifier (e.g. Global_ID)."
    ),
    headline: str = typer.Option(
        "", "--headline", help="Article headline, inserted verbatim."
    ),
    text: str = typer.Option(
        ..., "--text", help="Full article text, inserted verbatim."
    ),
    output_dir: str = typer.Option(
        "output", "--output-dir", "-o", help="Directory for the prompt and manifest files."
    ),
    codebook: str = typer.Option(
        DEFAULT_CODEBOOK, "--codebook", help="Path to the approved codebook (read-only)."
    ),
    prompts_dir: str = typer.Option(
        DEFAULT_PROMPTS_DIR,
        "--prompts-dir",
        help="Directory with the prompt template and component files.",
    ),
) -> None:
    """Assemble and save a coding prompt for one article (test mode; no API calls)."""
    prompts = Path(prompts_dir)
    prompt_version = load_prompt_version(prompts / "prompt_config.yaml")

    builder = PromptBuilder(
        codebook_path=codebook,
        template_path=prompts / "prompt_template.txt",
        system_instructions_path=prompts / "system_instructions.txt",
        examples_path=prompts / "examples.txt",
        output_instructions_path=prompts / "output_instructions.txt",
        prompt_version=prompt_version,
    )

    article = Article(article_id=article_id, title=headline or None, text=text)
    artifact = builder.build(article)
    prompt_path, manifest_path = save_prompt_artifact(artifact, output_dir)

    typer.echo(f"Assembled prompt for article {article_id}")
    typer.echo(f"  codebook_version = {artifact.codebook_version}")
    typer.echo(f"  prompt_version   = {artifact.prompt_version}")
    typer.echo(f"Wrote prompt: {prompt_path}")
    typer.echo(f"Wrote manifest: {manifest_path}")
