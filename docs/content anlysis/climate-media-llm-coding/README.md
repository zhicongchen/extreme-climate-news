# Comparative Media Coverage of Climate-Related Extreme Weather Events

A reproducible, Python-based content analysis pipeline for an academic study of
how newspapers in Hong Kong, Macao, and Shenzhen cover climate-related extreme
weather events (dataset: ~1,476 included news articles from nine newspapers).

The end-to-end goal is automated, theory-driven content coding against a
predefined codebook, followed by human–LLM reliability assessment. The source
code and prompts will be released publicly.

**This repository currently implements Phase 1 (data processing) and Phase 2A
(prompt builder infrastructure). No LLM/API calls are made yet.**

---

## Phase 1 scope and constraints

Phase 1 ingests, validates, and normalizes news data. It does **not**:

- make any OpenAI/LLM API calls,
- define a codebook or coding categories,
- use keyword rules or heuristics to make substantive content judgments,
- truncate, summarize, translate, or rewrite article text.

The architecture is designed so that OpenAI API integration and LLM coding can
be added in later phases (see [Roadmap](#roadmap)).

## Installation

```bash
python -m venv .venv
source .venv/bin/activate
pip install -e ".[dev]"          # package + test tooling
# optional: pip install -e ".[parquet]"   # .parquet read/write support
```

Requires Python 3.10+.

## Project structure

```
.
├── pyproject.toml                 # packaging, dependencies, pytest config
├── .env.example                   # placeholder for later-phase secrets
├── .gitignore                     # keeps data/outputs out of version control
├── codebook/
│   └── codebook_v0.4_pilot.md     # researcher-approved codebook (read-only)
├── prompts/
│   ├── prompt_template.txt        # generic prompt template with placeholders
│   ├── system_instructions.txt    # system instructions (editable; placeholder)
│   ├── examples.txt               # coding examples (editable; placeholder)
│   ├── output_instructions.txt    # output instructions (editable; placeholder)
│   └── prompt_config.yaml         # prompt_version
├── config/
│   └── field_mapping.example.yaml # example explicit column mapping
├── src/climate_media/
│   ├── config.py                  # FieldMapping + column resolution
│   ├── models.py                  # Article + validation/quality models
│   ├── utils.py                   # missing-value / native-type helpers
│   ├── loader.py                  # .csv / .xlsx / .parquet readers
│   ├── builder.py                 # DataFrame -> Article
│   ├── validation.py              # id/text/date validation
│   ├── quality.py                 # data quality summary
│   ├── export.py                  # normalized dataset export
│   ├── include_id.py              # persistent Global_ID -> Include_ID mapping
│   ├── pipeline.py                # end-to-end orchestration
│   ├── cli.py                     # typer CLI (import / validate / export / build-prompt)
│   └── prompting/
│       ├── builder.py             # PromptBuilder + placeholder rendering
│       ├── hashing.py             # SHA-256 helpers
│       └── models.py              # PromptArtifact
├── tests/                         # pytest suite using synthetic records
├── data/raw/                      # drop source files here (git-ignored)
├── data/processed/                # normalized datasets + reports (git-ignored)
└── output/                        # scratch outputs (git-ignored)
```

## Data model

The standardized internal model is `Article` (in
[`src/climate_media/models.py`](src/climate_media/models.py)):

| field             | required | meaning                                      |
| ----------------- | -------- | -------------------------------------------- |
| `article_id`      | yes      | unique article identifier                    |
| `include_id`      | no       | stable sequential id (`INC-0001`, …)         |
| `text`            | yes      | full article body, preserved verbatim        |
| `outlet`          | no       | newspaper / outlet                           |
| `region`          | no       | region (e.g. 香港 / 澳门 / 深圳)             |
| `title`           | no       | headline                                     |
| `publication_date`| no       | parsed to a `date` (or `None`)               |
| `url`             | no       | source URL                                   |
| `raw`             | —        | every original source column/value, verbatim |
| `source_file`     | —        | path the record came from                    |
| `source_row`      | —        | 0-based row index in the source file         |

All original source columns and values are preserved without modification and
carried through to the normalized export.

## Field mapping

Source column names are **never assumed**. Each standardized field is resolved
to a source column by, in order:

1. an explicit entry in a mapping config (`mapping: {article_id: "文章编号"}`), or
2. auto-detection against an ordered candidate list (see
   [`src/climate_media/config.py`](src/climate_media/config.py)).

`article_id` and `text` are required and must resolve; the pipeline raises a
clear error listing the available columns otherwise.

To configure an explicit mapping, copy
[`config/field_mapping.example.yaml`](config/field_mapping.example.yaml), edit
the column names, and pass it with `--mapping-config`.

## Include_ID, research period, and screening metadata

- **`Include_ID`** is a stable sequential identifier (`INC-0001`, `INC-0002`,
  …) assigned in source row order. The `Global_ID -> Include_ID` assignment is
  persisted separately (default `data/processed/include_id_mapping.json`) and
  reused across imports, so existing articles are never renumbered and newly
  added articles receive fresh IDs without disturbing prior ones. Override the
  mapping path with `--include-id-mapping`.
- **Research period is informational only.** `--min-date` / `--max-date` count
  how many dated articles fall outside the configured period in the quality
  report (`n_outside_date_range`); they never exclude any article.
- **Screening metadata is preserved but never acted on.** All records in the
  source are treated as included articles. Fields such as `Decision_Conflict`
  and other prior screening judgments are carried through verbatim and are not
  used to include, exclude, or recode anything.

## CLI

After `pip install -e .`, the `climate-media` command is available (or use
`python -m climate_media`).

### `import` — full pipeline

```bash
climate-media import data/raw/articles.csv --output data/processed
climate-media import data/raw/articles.xlsx -m config/my_mapping.yaml --strict
```

Validates the data, prints a quality summary, and writes four files into the
output directory (named after the source file's stem):

- `<stem>_normalized.csv` — standardized columns (`std_article_id`,
  `std_include_id`, `std_text`, `std_outlet`, `std_region`, `std_title`,
  `std_publication_date`, `std_url`) plus **all** original columns verbatim,
- `<stem>_quality_report.json`,
- `<stem>_validation_report.json`,
- `include_id_mapping.json` — the persisted `Global_ID -> Include_ID` mapping.

### `validate` — validation only

```bash
climate-media validate data/raw/articles.csv --strict -o report.json
```

Prints the validation report (errors for duplicate/missing ids and missing/empty
text; warnings for unparseable dates) and optionally writes it as JSON.
`--strict` exits non-zero when validation errors are present.

### `export` — normalized dataset only

```bash
climate-media export data/raw/articles.csv data/processed/normalized.csv
climate-media export data/raw/articles.csv data/processed/normalized.xlsx
```

The output format is inferred from the extension (`.csv`, `.xlsx`, `.parquet`).

### `build-prompt` — prompt assembly (test mode)

```bash
climate-media build-prompt \
  --article-id "SYN-0001" \
  --headline "粤港澳大湾区极端高温天气持续" \
  --text "（合成示例正文……）" \
  --output-dir output
```

Assembles a full coding prompt for one article and saves it — plus a provenance
manifest — for human inspection. It makes **no** API calls. See
[Prompt builder (Phase 2A)](#prompt-builder-phase-2a).

## Outputs and data hygiene

- **Source data** (`data/raw/`) and **generated outputs**
  (`data/processed/`, `output/`) are excluded from version control via
  `.gitignore` (only `.gitkeep` placeholders are tracked).
- The normalized dataset is a superset: it never drops original columns, and
  standardized columns are prefixed (`std_` by default) to avoid collisions.
  Change the prefix with `--column-prefix` or the YAML config.

## Running the tests

```bash
pytest               # run the full suite
pytest -q            # concise output
pytest --cov=climate_media tests/   # coverage report (needs pytest-cov)
```

All tests use synthetic news records (no real data), including edge cases for
duplicate ids, missing ids, whitespace-only text, missing text, and
unparseable dates.

## Prompt builder (Phase 2A)

The prompt builder ([`src/climate_media/prompting/`](src/climate_media/prompting/))
assembles a coding prompt for one article from editable, researcher-approved
source files. It performs **no** truncation, summarization, translation, or
rewriting, and it makes **no** API calls.

### Generic template and placeholders

[`prompts/prompt_template.txt`](prompts/prompt_template.txt) is the generic
template. It references these named placeholders, which are substituted in a
single pass (values are never re-scanned, so article text is preserved
byte-for-byte even if it contains `{{...}}`):

| placeholder                | source                                              |
| -------------------------- | --------------------------------------------------- |
| `{{system_instructions}}`  | `prompts/system_instructions.txt` (editable)         |
| `{{codebook}}`             | `codebook/codebook_v0.4_pilot.md` (read-only)        |
| `{{examples}}`             | `prompts/examples.txt` (editable)                    |
| `{{article_id}}`           | `Article.article_id`                                 |
| `{{headline}}`             | `Article.title` (verbatim)                           |
| `{{text}}`                 | `Article.text` (verbatim)                            |
| `{{output_instructions}}`  | `prompts/output_instructions.txt` (editable)         |

### Provenance and version tracking

Every assembled prompt returns a `PromptArtifact` recording:

- `prompt_version` — read from `prompts/prompt_config.yaml`,
- `codebook_version` — read from the codebook itself (its `vX.Y` filename marker
  or a `vX.Y` marker in its text; `None` if none is present),
- `file_hashes` — SHA-256 digests of the codebook, the template, and the three
  component files, so any result can be traced to the exact inputs that
  produced it.

### Research boundaries and open questions

The codebook is opened strictly read-only and embedded verbatim. To avoid
inventing content before the researcher approves it:

- `system_instructions.txt`, `examples.txt`, and `output_instructions.txt`
  currently contain clearly labeled `[PLACEHOLDER — …]` markers; replace them
  with researcher-approved content before production coding.
- No few-shot examples, reliability thresholds, or validation metrics are
  defined here.

Open questions for the researcher:

1. The task referenced `codebook/codebook.md`, but the approved file on disk is
   `codebook/codebook_v0.4_pilot.md`. The builder defaults to the on-disk file
   and is configurable via `--codebook`.
2. The final wording of the system instructions, coding examples, and output
   instructions is still pending.

## Roadmap

- **Phase 2A (done)** — prompt builder infrastructure (this phase).
- **Phase 2B** — finalize researcher-approved prompt content (system
  instructions, coding examples, output instructions); OpenAI API integration.
- **Phase 3** — LLM coding pipeline over the normalized dataset.
- **Phase 4** — human–LLM reliability assessment.

Phase 2B+ will add an API/`llm` module alongside the existing package; the
normalized dataset, `Article` model, and assembled prompts are the stable
hand-off points.

## Reproducibility notes

- Pin the environment: `pip freeze > requirements.lock` after installation.
- The resolved field mapping is recorded in every quality report
  (`resolved_columns`) so downstream analysis can trace which source columns
  were treated as which standardized field.
- The full source code and prompts will be released publicly under the MIT
  license.
