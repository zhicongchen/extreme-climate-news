# Extreme climate news: LLM-assisted content analysis workflow and research notes

**Codebook → Prompt → OpenAI API coding → Reliability validation → Full-scale coding**

Comparative media coverage of climate-related extreme weather in Hong Kong, Macao and Shenzhen
(9 newspapers, 1,476 included articles).

![Workflow overview](workflow.png)

*Regenerate with `python plot_workflow.py`.*

**Relation to `docs/content anlysis/climate-media-llm-coding`.** This workflow is built on that
project (Phase 1 data processing + Phase 2A prompt builder) and continues where it stops (API
coding, reliability), but runs independently: it never imports its Python package and never
writes to it.

| From climate-media-llm-coding | Used here as |
|---|---|
| `codebook/codebook_v0.4_pilot.md` | embedded **verbatim** in the system prompt |
| `prompts/system_instructions.txt`, `output_instructions.txt` | embedded **verbatim** |
| `prompts/prompt_template.txt` | same section layout; the ARTICLE section becomes the user message |
| `schemas/coding_output.schema.json` | the Structured Outputs schema, as-is (`rationale` inserted) |
| `coding_validation.py` rules | re-implemented in `codes/qc.py` with the same error rules |
| `data/processed/…_normalized.csv` | input data, so every result carries its `Include_ID` |

The prompt and schema files are verbatim snapshots in `content_coding/sources/`, pinned by
SHA-256 in `UPSTREAM.yaml`. `python run.py check-upstream` reports when the source project has
changed (or a snapshot was edited by mistake); `--update` pulls the new versions.

Part I (§1–5) is the workflow guide: setup, folder layout, the steps and the reporting checklist.
Part II (§6–11) holds the research notes: prompt fingerprints, token usage, quality control,
repository map, output schema fields and prompt templates.

## 中文速览

| 步骤 | 命令 | 产出 |
|---|---|---|
| (0) 同步上游 | `python run.py check-upstream` | 检查 climate-media-llm-coding 的 codebook / prompt / schema 是否有更新 |
| (1) Codebook | 在上游修改 codebook 后 `check-upstream --update`；`codebook.yaml` 为结构化副本 | 载入时自动核对 `codebook.yaml` 与上游 schema、codebook 原文是否一致 |
| (2) Prompt | `python run.py build-prompt` | 原样嵌入上游 system instructions + codebook + output instructions，使用上游 JSON Schema，并估算 token |
| (3) 抽样 + 人工编码表 | `python run.py sample --name pilot --n 60` | 按地区×报纸分层抽样，并为每位编码员生成带下拉菜单的 Excel |
| (4) LLM 编码 | `python run.py code --sample pilot --run-name pilot/v1_gpt-4.1` | 调用 OpenAI API（Structured Outputs，严格 JSON），可断点续跑 |
| (5) 信度检验 | `python run.py validate --coder human=... --coder llm=...` | Krippendorff's α（含 95% CI）、Cohen's κ、Gwet's AC1、一致率、F1、混淆矩阵、分歧清单 |
| (6) 全量编码 | `python run.py batch prepare --all --run-name full/v1_gpt-4.1 --submit` | Batch API（费用减半），结果合并为 `coded.csv` |

建议流程：pilot 样本用于修改 prompt / codebook（可多轮），**另抽一个从未用于调试的 test 样本**报告最终信度；两位人工编码员先计算人–人信度作为基准，再与 LLM 比较。新闻筛选也可用同一套流程（`--task news_selection/v2`，见下文）。

---

# Part I — Workflow guide

## 1. Setup

```bash
pip install -r requirements.txt
cp .env.example .env        # then put your OPENAI_API_KEY in .env
```

Content coding reads climate-media-llm-coding's Phase 1 output
(`data/processed/Included articles_1475_normalized.csv`, 1,476 rows with `Include_ID`). If that
file is missing, run its `climate-media import` step, or switch `data:` in `task.yaml` to
`docs/news selection/Included_Articles_1476_With_Policies.xlsx` (mapping given in the comments).
Screening reads `rawdata/`, a copy of the file in `docs/news selection/`.
Everything generated goes inside the task's own folder: `<task>/prompts/<version>/build/` and `<task>/runs/<sample>/`, which holds the sample itself (`sample/`), the LLM runs on it and the `validate` reports (`validation/`). These folders can contain article text, so check before committing them.

## 2. Folder layout

The workflow has two tasks, each in its own top-level folder. Each task holds its source
documents (`sources/`: the codebook or criteria, with their own version numbers), one folder per
prompt version under `prompts/`, and its outputs. A prompt version is one way of asking the model
to apply the same codebook; its folder holds the files you edit, and `build/` inside it holds what
`build-prompt` generates from them. The Python engine in `codes/` is shared by both tasks.

| Task | v1 | v2 |
|---|---|---|
| `news_selection/` | prompt taken directly from `docs/` (Formal News Screening Prompt v1.1, verbatim) | criterion checklist with verbatim evidence; decision derived in code |
| `content_coding/` | prompt taken directly from `docs/` (climate-media-llm-coding, codebook v0.4) | – |

```
./
├── run.py                       CLI entry point (python run.py --help)
├── config.yaml                  model, temperature, seed, concurrency, reliability thresholds
├── codes/                       shared Python engine (both tasks, all versions)
│   ├── task.py                  load a task version + codebook; checks codebook.yaml against schema and prompt text
│   ├── upstream.py              snapshot drift check / update
│   ├── prompt.py                codebook -> system prompt, JSON schema, messages, fingerprint
│   ├── derive.py                derived variables computed from the model's answers (screening v2 decision)
│   ├── llm.py                   OpenAI calls (sync + Batch API), resumable results, majority vote
│   ├── qc.py                    checks the schema cannot express (exclusivity, consistency, verbatim evidence…)
│   ├── data.py                  article loading; JSON <-> wide table
│   ├── human.py                 stratified sampling, Excel coding sheets
│   ├── metrics.py               κ, α, AC1, ICC, F1… (numpy only)
│   └── reliability.py           pairwise comparison + Excel/Markdown report
├── news_selection/              Include/Exclude screening, criteria v2.3
│   ├── sources/                 verbatim documents from docs/ (criteria v2.3, formal prompt v1.1) + SOURCES.yaml hashes
│   ├── prompts/
│   │   ├── v1/                  docs-based: verbatim formal prompt (criteria + 13 examples); decision + reason
│   │   │   ├── task.yaml, codebook.yaml
│   │   │   └── build/           build-prompt output (generated)
│   │   └── v2/                  criterion checklist with evidence, decision derived in code
│   │       ├── task.yaml        prompt parts, output contract, data, prefilter
│   │       ├── instructions.md, output_instructions.md, operational_notes.md (DRAFT), schema.json
│   │       ├── codebook.yaml    model variables + derived variables (decision, decision_rule, checklist answers)
│   │       ├── examples.yaml    8 contrastive demonstrations (verbatim excerpts; DRAFT checklist answers)
│   │       └── build/           build-prompt output (generated)
│   └── runs/pilot_450/          450-article pilot: merge/compare/plot scripts and their outputs
│       ├── sample/              ids.csv (450), ids_v2_check.csv (145-article comparison subset), input_cases.csv (human decisions)
│       └── v1_<model>/, v2_<model>/  run folders
└── content_coding/              12-variable content analysis (codebook v0.4)
    ├── sources/                 verbatim snapshots from climate-media-llm-coding + UPSTREAM.yaml
    ├── prompts/v1/              docs-based: task.yaml, codebook.yaml, examples.yaml, additions/ (rationale field)
    │   └── build/               build-prompt output (generated)
    └── runs/
        ├── pilot_60/v1_gpt-4.1/
        └── human230/            sample/ (48 Coder_A articles imported with `import-human`), v1_<model>/ runs, validation/
```

`--task` names a prompt version (`news_selection/v1`, `news_selection/v2`); a bare task name works when
the task has only one version (`content_coding`). `--run-name` is a folder under `<task>/runs/`,
by convention `<sample>/<version>_<model>` (e.g. `pilot_450/v2_gpt6_1_terra`); `--sample NAME` reads
`<task>/runs/NAME/sample/ids.csv`.

The version folders were renamed from earlier labels; run manifests written before the rename
keep the old `task_version`. The earlier labels and the full prompt fingerprints are in §6; the
prompt hash in every result identifies the version unambiguously.

### Naming and file-organization conventions

**Top level.** The repository root is the workflow root: every path is relative to it, and scripts
run from it. There is one `.gitignore` (at the root) and one documentation file (this one, no
separate README). `docs/` holds the research documents unchanged; the workflow copies from it but
never writes to it. `rawdata/` holds full article texts and is not committed.

**Task folders** are named after the research step in the study's own terms (`news_selection/`,
`content_coding/`). The folder name is the task's address in `--task` (`news_selection/v2`). The
`name:` field in `task.yaml` is separate: it is recorded in run manifests and in the schema name sent
to the API, so it keeps its original value (`screening`) for continuity with past runs.

**Inside a task:**

| Folder | Holds | Edited by hand? |
|---|---|---|
| `sources/` | verbatim source documents (the codebook or criteria) + SHA-256 hashes | no: change at the source, then re-sync |
| `prompts/<vN>/` | one prompt version: `task.yaml`, `codebook.yaml`, prompt parts, examples | yes |
| `prompts/<vN>/build/` | what `build-prompt` generates (`system_prompt.md`, `schema.json`, `example_messages.json`, `manifest.json`) | never: rebuild with `--force` |
| `runs/<sample>/` | everything about one set of articles; full-scale coding uses `runs/full/` (no `sample/`) | – |
| `runs/<sample>/sample/` | the article list (`ids.csv`) and human coding sheets | generated, then filled in by coders |
| `runs/<sample>/<vN>_<model>/` | one LLM run (e.g. `pilot_450/v2_gpt6_1_terra`) | no |
| `runs/<sample>/validation/` | reliability reports for the runs on that sample (`validation_<name>/` for extra comparisons) | no |

**Three version numbers, kept apart:**

| Version | Where | Example | Changes when |
|---|---|---|---|
| Codebook / criteria | inside `sources/` | criteria v2.3, codebook v0.4 | the research instrument changes; every prompt version using it is rebuilt |
| Prompt version | folder `prompts/vN/` and `version:` in `task.yaml` | v1, v2 | a new way of asking the model gets a new folder; raise `version` after any change that reaches the model |
| Prompt fingerprint | `prompt_sha256` in `build/manifest.json` and every result | `74ada9ce…` | automatically, whenever any text sent to the model changes |

`codebook.yaml` in a version folder is not the codebook itself: it lists the output variables the
code checks (QC, coding sheets, reliability), and its `version:` names the codebook version it follows.

**Paths.** Paths inside `task.yaml` are relative to that file's folder (`../../sources/…`); all other
paths (data, `source_repo`, `--coder` arguments, script comments) are relative to the repository root.

**Records are never rewritten.** `run_manifest.json`, `results.jsonl` and run folders keep the names
and paths in use when the run was made (`"task": "screening"`, old `workflow/…` paths, earlier labels
such as `1.1.0`). A rename changes folders and documentation only; §6 maps earlier labels to current ones.

**Words.** "Screening" remains the ordinary word for the activity (screening v2, `screening_checklist`,
`merge_screening_ratings.py`); only the folder is called `news_selection`. "System prompt" means the
system message only (the part identical for every article); the complete request for one article is
`build/example_messages.json`, which contains article text and must be checked before committing.

## 3. Step by step

### (1) Codebook

The model reads `sources/codebook_v0.4_pilot.md` verbatim. Change the codebook **upstream**
(in climate-media-llm-coding), then:

```bash
python run.py check-upstream            # what changed upstream?
python run.py check-upstream --update   # copy new versions into sources/, re-pin hashes
```

`content_coding/prompts/v1/codebook.yaml` is a structured copy of the same codebook used for QC, the
human coding sheets and the reliability report. Each variable has an `id` (JSON field), `type`
(`single` / `multi` / `count` / `text`), the coding question, categories and rules. Every time a
task loads, each variable and label in it is checked against the upstream schema and codebook
text; any mismatch stops the run, so the two cannot drift silently. It adds two machine-checkable
rules:

* `exclusive_with` on a category — e.g. *General Extreme Weather* cannot co-occur with specific
  event types; absence categories such as *No response discussed* must stand alone.
* `consistency_rules` — cross-variable checks reported as warnings
  (e.g. `response_efficacy = Not Applicable` ⇔ `response_type = [No response discussed]`).

**Bump `version` in `task.yaml` after any change that reaches the model.**

### (2) Prompt

```bash
python run.py build-prompt                     # content_coding
python run.py build-prompt --task news_selection/v2
```

Writes `<task>/prompts/<version>/build/` once; if the folder exists it is skipped (`--force` rebuilds it): `system_prompt.md`, `schema.json`,
`example_messages.json` (a complete request for one article) and `manifest.json` (token estimate,
upstream snapshot and upstream `prompt_version`).
Read `system_prompt.md` once in full before the first paid run.

Prompt design:

* **System message** = upstream system instructions + `===== CODEBOOK =====` + upstream codebook +
  `===== OUTPUT INSTRUCTIONS =====` + upstream output instructions + `additions/rationale.md`
  (the only text this workflow adds). It is identical for every article, so OpenAI's automatic
  prompt caching discounts it after the first call.
* **Few-shot examples** (if any) = user/assistant turns.
* **User message** = the `===== ARTICLE =====` section of the upstream template, with the
  article inserted verbatim (headline + full text, no truncation or translation).
* **Structured Outputs** (`response_format: json_schema, strict: true`) with the upstream schema
  guarantee valid JSON with only permitted category labels. Field order is
  `global_id → rationale → codes → uncertainty_flags`, so the model writes its justification
  before choosing codes. Set `include_rationale: false` to use the upstream schema unchanged.
* Every result stores `prompt_sha256`, a hash of the system prompt + schema + examples + user
  template, so each coded article can be traced to the exact prompt version.

Current estimate (content coding, all 1,476 articles; `content_coding/prompts/v1/build/manifest.json`):
~3.6k-token static prefix + ~730 tokens per article on average (max ≈ 21k), ≈ 6.3M input tokens in
total, ≈ 1.3M output tokens with rationales. Measured token usage of the pilot runs is in §7.

### (3) Validation samples and human coding

```bash
# development (pilot) set: used to revise prompt / codebook, can be re-coded many times
python run.py sample --name pilot --n 60  --coders coderA coderB
# held-out test set: never used for prompt tuning; report final reliability on it
python run.py sample --name test  --n 150 --coders coderA coderB --exclude-samples pilot
```

* Proportional stratified random sample by `region × outlet` (fixed seed, reproducible).
* Sheets list `article_id` (Global_ID) and `include_id`.
* Few-shot example articles and earlier samples are excluded automatically.
* `<task>/runs/<name>/sample/human_coding_<coder>.xlsx`: one row per article; single-
  response variables have drop-downs, multiple-response variables have one 0/1 column per
  category, counts accept whole numbers; sheets `instructions` and `codebook` are included.
  Coders must work independently and blind to the LLM output.

### (4) LLM coding

```bash
python run.py code --sample pilot --run-name pilot/v1_gpt-4.1 --dry-run      # inspect the request, no cost
python run.py code --sample pilot --run-name pilot/v1_gpt-4.1 --limit 3      # try 3 articles first
python run.py code --sample pilot --run-name pilot/v1_gpt-4.1                # all of the sample
python run.py code --sample pilot --run-name pilot/v1_gpt-4.1_x3 --runs 3    # stability: 3 independent runs
```

Output in `<task>/runs/<run-name>/`:

| file | content |
|---|---|
| `results.jsonl` | one line per article × run: parsed JSON, model snapshot, `system_fingerprint`, tokens, QC findings, errors |
| `coded.csv` | wide table for analysis (majority vote if `--runs` > 1) incl. include_id / region / outlet / rationales |
| `coded_run<k>.csv` | each run separately (only with `--runs` > 1) |
| `qc_findings.csv` | rule violations (errors and warnings); the checks are listed in §8.1 |
| `summary.json` | status counts, models returned, token usage. `finalize` re-runs the QC on the stored outputs (offline), so these files always follow the current `qc.py` |
| `run_manifest.json`, `system_prompt.md`, `schema.json` | provenance, incl. upstream snapshot hashes and git HEAD |

Re-running the same command resumes: successfully coded items are skipped, failed ones retried.
A run folder refuses a different prompt or model (use a new `--run-name` for each prompt version).

### (5) Reliability validation

```bash
# human vs human (baseline), human vs LLM
python run.py validate --name pilot_v1 \
  --coder coderA=content_coding/runs/pilot/sample/human_coding_coderA.xlsx \
  --coder coderB=content_coding/runs/pilot/sample/human_coding_coderB.xlsx \
  --coder gpt=content_coding/runs/pilot/v1_gpt-4.1 \
  --reference coderA

# LLM run-to-run stability
python run.py validate --name stability \
  --coder r1=content_coding/runs/pilot/v1_gpt-4.1_x3@run1 \
  --coder r2=content_coding/runs/pilot/v1_gpt-4.1_x3@run2 \
  --coder r3=content_coding/runs/pilot/v1_gpt-4.1_x3@run3
```

`--coder` accepts a human Excel sheet, an LLM run folder (`coded.csv`), `results.jsonl`, or any CSV
in the same wide format (e.g. an adjudicated gold-standard sheet); paths are relative to
the repository root. Report in `<task>/runs/<sample>/validation/`; the sample folder is inferred from the coder paths
(`runs/<sample>/…`), otherwise pass `--run-group <sample>`. `--name X` writes `validation_X/` for a second comparison;
`--force` overwrites:

| sheet | content |
|---|---|
| `variable_summary` | per pair × variable: **Krippendorff's α** with bootstrap 95% CI, **Cohen's κ** (+CI), **Gwet's AC1**, % agreement, verdict; multi-response adds exact match, mean Jaccard, micro/macro F1; counts add ICC(2,1), Pearson/Spearman, MAE, exact and ±1 agreement |
| `category_summary` | per category: prevalence for each coder, κ, α, AC1, precision / recall / F1 (coder_b vs reference) |
| `all_coders_alpha` | α across all coders (≥ 3 coders) |
| `confusion_matrices` | single-response variables |
| `disagreements` | every disagreeing article with both values and the LLM rationale → material for revising the prompt / codebook |

`validate` also draws two figures into the same folder (`python run.py plot-validation --run-group <sample>` redraws them):
`variable_agreement.png/.pdf` (per variable, each coder vs the reference: Krippendorff's α and Cronbach's α, each with
its bootstrap 95% CI; gray diamond = mean between the other coders) and `category_agreement.png/.pdf` (every
categorical variable, per category: % of articles on which each coder made the same yes/no decision as the reference).
Cronbach's α (`cronbach_alpha` in `variable_summary`) treats the two coders as items, on one-vs-rest 0/1 indicators
for single-response variables, pooled article x category 0/1 decisions for multi-response, and the counts for count
variables. It measures consistency, not exact agreement: it stays high when one coder is systematically higher.

How the indices are computed:

* **Single-response:** nominal α and κ on the label.
* **Multiple-response:** each category becomes a 0/1 decision; α is pooled over all article ×
  category decisions, κ is the mean of per-category κs, and category-level values are in
  `category_summary`. Report category-level reliability for the categories you analyse.
* **Count:** α at ratio level (set `level:` in the codebook to change), plus ICC(2,1).
* **Verdict:** α ≥ .800 acceptable, ≥ .667 tentative, otherwise revise (Krippendorff, 2004;
  thresholds in `config.yaml`). κ is undefined when a category never occurs; use AC1 and %
  agreement in that case.

### (6) Full-scale coding

After the prompt passes on the held-out test sample, freeze `task.yaml` (version, prompt hash) and
`config.yaml` (model snapshot), then code everything. The Batch API costs half as much and returns
within 24 h:

```bash
python run.py batch prepare --all --run-name full/v1_gpt-4.1            # writes batch_input_*.jsonl
python run.py batch submit  --run-name full/v1_gpt-4.1
python run.py batch status  --run-name full/v1_gpt-4.1
python run.py batch collect --run-name full/v1_gpt-4.1                  # -> results.jsonl, coded.csv
python run.py code --all --run-name full/v1_gpt-4.1                     # retry any failed items (sync)
```

(`python run.py code --all --run-name full/v1_gpt-4.1` also works synchronously.)

## 4. Screening with the API (`--task news_selection/v1` or `news_selection/v2`)

`news_selection/` reuses the same engine for Include/Exclude screening. Both versions apply
Screening Criteria v2.3 verbatim and apply rule **E1** (< 100 non-whitespace characters) in Python
before any API call (`status: prefiltered`).

| | v1 (docs-based) | v2 (criterion checklist) |
|---|---|---|
| System message | verbatim formal prompt v1.1 from `docs/`: criteria + 13 full examples (~17k tokens) | role + criteria v2.3 verbatim + operational notes (DRAFT) + output instructions (~2.8k tokens) |
| Demonstrations | inside the system message, grouped by label | 8 verbatim excerpts as user/assistant turns, interleaved, in contrastive pairs (~6k tokens) |
| Model output | `decision`, then `reason` | six checklist questions (I1–I4, E2, E3, E4/geography, E5), each with verbatim evidence before the answer; `model_decision`, `reason`, `case_clarity` |
| Decision | written by the model | computed by `codes/derive.py` from the checklist (Decision Rules 3–6); `decision_rule` records which rule decided |
| QC additions | – | `decision_conflict` (model's own decision differs from the derived one); `evidence_not_verbatim` (excerpt not in the article; checked at `finalize`) |
| Article ID | not shown (no ID check) | shown in the user message |

v2's operational notes and the checklist answers of its examples were written from the criteria
and the researchers' example reasons; they are marked DRAFT for researcher review.

```bash
python run.py build-prompt --task news_selection/v2
python run.py code --task news_selection/v2 --ids-file news_selection/runs/pilot_450/sample/ids_v2_check.csv \
    --run-name pilot_450/v2_gpt6_1_terra --model gpt-6.1-terra
python news_selection/runs/pilot_450/compare_v1_v2.py        # v1 vs v2 against the human, by group
python news_selection/runs/pilot_450/plot_compare_v1_v2.py   # figures of the comparison
python run.py validate --task news_selection/v2 --coder human=news_selection/runs/screen_test/sample/human_coding_coderA.xlsx \
                       --coder gpt=news_selection/runs/screen_test/v2_gpt6_1_terra --reference human
python run.py batch prepare --task news_selection/v2 --all --run-name full/v2_gpt6_1_terra --submit
```

`news_selection/runs/pilot_450/sample/ids_v2_check.csv` holds the version-comparison subset of the
450-article pilot: the 39 articles where all three v1 models agreed with each other but not with
the human, 60 controls where they agreed with the human, and 46 articles on which the v1 models
split. Demonstration articles of either version are excluded. The subset over-represents hard cases,
so use it to compare versions, not to estimate reliability. `v2_review_cases.csv` lists the 56 v2
disagreements with the human with a tentative pattern and an empty `researcher_ruling` column.

## 5. Reproducibility and reporting checklist

* Model: set a dated snapshot in `config.yaml`; the snapshot actually served and its
  `system_fingerprint` are stored per article. `temperature: 0` and a fixed `seed` reduce but do
  not eliminate variation; quantify it with `--runs 3` and the stability validation above.
  Reasoning models (o-series, gpt-5 family) ignore temperature; use `reasoning_effort` instead.
* Prompt: `task.yaml` version + `prompt_sha256` in every result, and the upstream snapshot hashes
  in every run manifest; keep each prompt version in its own run folder; log what changed and why
  (from the `disagreements` sheet). Commit the upstream files in climate-media-llm-coding too:
  they were untracked there when this workflow was set up.
* Validation design: human–human reliability first, then human (or adjudicated gold) vs LLM on a
  held-out sample that was never used for prompt development; report α / κ with CIs per variable
  (and per category for multi-response variables).
* Release: code, the task folders' `sources/` and version folders (upstream snapshots, additions, codebook.yaml, examples), `config.yaml`,
  and the reliability reports. Article texts and the generated folders are not committed.
* Data protection: full article texts are sent to the OpenAI API. Check that this is compatible
  with the newspapers' / database licence terms.

---

# Part II — Research notes

Technical details moved out of `docs/Tables and Figures.docx` (Dec 15, 2026). The figures come from
the run folders under `news_selection/runs/pilot_450/` and `content_coding/runs/pilot_60/`
(`summary.json`, `run_manifest.json`) and from the prompt manifests under `*/prompts/*/build/`.

## 6. Prompt versions, earlier labels, and fingerprints

Every result stores `prompt_sha256`. It is a SHA-256 hash, computed by `codes/prompt.py`, over
everything that defines the prompt except the article: system prompt, JSON schema, demonstration
messages and user-message template. A run folder refuses results whose fingerprint or model differs
from its own, so each coded article can be traced to the exact prompt version.

| Task / version | Earlier label | Prompt fingerprint (SHA-256) |
|---|---|---|
| Screening v1 | 1.1.0 | `26662dd90e5072be90143eeb0c33a31b237b1a488125ed50dc296b99ddb6cfab` |
| Screening v2 | 1.2.0 | `74ada9ce9daee7a2dc888a5db2f2cdc0305550366a05eb5e48f8305a9291e23d` |
| Content coding v1 | 1.0.0 | `66f42e614ff8a9d9fa46f59d2c8ee10c37628fef8f14467196c9fe53188953f0` |

* The versions were renamed v1 and v2 on Dec 13, 2026. Run manifests written before that date record
  the earlier labels. The fingerprints did not change with the rename.
* The article-ID QC correction of Dec 11, 2026, which re-ran QC offline on stored outputs, did not
  modify any prompt, so the fingerprints stayed the same.
* Every revision of a prompt changes its fingerprint.
* Content coding v1 also records its upstream snapshot: climate-media-llm-coding at Git commit
  `0b0fe9a`, snapshot date Dec 4, 2026, upstream prompt version 0.3.0. The per-file SHA-256 hashes
  are in `content_coding/sources/UPSTREAM.yaml`.

## 7. Token usage

All runs used temperature 0, seed 20261202, a completion-token cap of 16,000 and the model's default
reasoning effort. Prompt tokens include cached tokens; output tokens include reasoning tokens.

### 7.1 Screening v1, 450-article pilot (three models)

Each run coded 448 articles through the API. The other 2 were excluded by rule E1 before the call.

| Run | Model | Date | Prompt tokens (cached) | Output tokens (reasoning) |
|---|---|---|---|---|
| `v1_gpt6_luna` | gpt-6-luna | 2026-12-07 | 7,998,101 (7,570,404) | 60,881 (37,877) |
| `v1_gpt6_1_terra` | gpt-6.1-terra | 2026-12-09 | 7,998,101 (7,587,378) | 37,686 (16,164) |
| `v1_gpt6_1_sol` | gpt-6.1-sol | 2026-12-09 | 7,998,101 (7,587,378) | 25,040 (2,984) |

About 95% of prompt tokens were served from the provider's cache. Only the final user message
varies between requests, so the static prefix (about 16,900 tokens) is cached after the first calls.

### 7.2 Screening v1 vs. v2 with GPT-6.1 Terra

| Measure | v1 (pilot run) | v2 (145-article subset run) |
|---|---|---|
| Date | 2026-12-09 | 2026-12-13 |
| Articles coded through the API | 448 | 145 |
| Prompt tokens, total (cached) | 7,998,101 (7,587,378) | 1,440,096 (463,392) |
| Output tokens, total (reasoning) | 37,686 (16,164) | 80,897 (26,172) |
| Prompt tokens per article | 17,853 | 9,932 |
| Share of prompt tokens served from cache | 94.9% | 32.2% |
| Uncached prompt tokens per article | 917 | 6,736 |
| Output tokens per article (reasoning) | 84 (36) | 558 (180) |

The v2 prompt is shorter (cacheable prefix about 8,900 tokens, against about 16,900 in v1), but
the v2 run cost more per article. It used about seven times as many uncached prompt tokens, because
its cache share was lower. It also used about seven times as many output tokens, mostly for the
evidence fields and checklist answers. The provider decides which requests are served from the
cache. The v2 run was short, and its cache share was much lower than in the v1 run although its
prefix is about half as long.

### 7.3 Content coding v1, 60-article pipeline test

| Run | Model | Date | Prompt tokens (cached) | Output tokens (reasoning) |
|---|---|---|---|---|
| `pilot_60/v1_gpt-4.1` | gpt-4.1-2025-04-14 | 2026-12-07 | 323,391 (208,384) | 31,473 (0) |

That is about 5,390 prompt tokens per article (64% cached) and 525 output tokens per article, most of
them rationales. Planning estimate from the prompt manifest for all 1,476 included articles: a static
prefix of about 3,570 tokens plus about 730 tokens per article, about 6.3M input tokens in total.

## 8. Output validation and quality control (QC)

`codes/qc.py` checks every response after the call. Results with errors are kept and reported in
each run's `qc_findings.csv`; they are never silently corrected.

### 8.1 Checks

| Check | Severity | Rule |
|---|---|---|
| Schema | Error | Output violates the JSON schema (types, enumerated labels, required fields) |
| ID mismatch | Error | Article ID in the output differs from the input ID; checked only when the user message shows the ID (screening v2, content coding) |
| Duplicate category | Error | A label appears twice in a multiple-response variable |
| Empty array | Error | A multiple-response variable is an empty list instead of an absence or Unclear category |
| Exclusive category | Error / warning | Error for explicit codebook exclusivity (e.g., General Extreme Weather, or None together with I1–I4 in screening v2); warning when an absence category or Unclear is combined with other labels |
| Count format | Error | A count is negative or not an integer |
| Uncertainty flag | Error | A result of Unclear or null is missing from `uncertainty_flags`, or a flag is listed twice |
| Consistency | Warning | A cross-variable consistency rule from the codebook is violated (content coding has two such rules) |
| Decision conflict | Warning | Screening v2: the model's own decision differs from the decision derived from its checklist |
| Evidence not verbatim | Warning | Screening v2: an evidence excerpt does not occur in the headline or text (segments of at least four characters, compared after removing whitespace and punctuation); checked when results are finalized |

Structured Outputs (strict mode) enforce field names, types and category labels. The checks above
cover rules the schema cannot express.

### 8.2 Correction of the article-ID check (Dec 11, 2026)

The screening v1 user message does not show the article ID, although the screening schema
requires one. The model therefore had to invent an ID, and the original QC flagged all 448
API-coded pilot records as `id_mismatch`. The flags were spurious: the workflow always keeps the
input ID, and the model never saw an ID, so the decisions cannot have been affected. On Dec 11, 2026,
the check was restricted to prompts whose user template shows `{article_id}`. The `finalize`
command was also changed to re-run QC offline on stored outputs. Re-finalizing the three pilot runs
reduced QC errors from 448 to 0 per run. Coded decisions and reasons were unchanged, and the prompt
was not modified. Screening v2 shows the ID in the user message, so the check applies to it.

### 8.3 QC results per run

| Run | Articles coded through the API | Valid JSON | QC errors | QC warnings |
|---|---|---|---|---|
| Screening v1, `v1_gpt6_luna` | 448 (2 excluded by E1 before the call) | 448 | 0 (after the ID correction) | 0 |
| Screening v1, `v1_gpt6_1_terra` | 448 | 448 | 0 | 0 |
| Screening v1, `v1_gpt6_1_sol` | 448 | 448 | 0 | 0 |
| Screening v2, `v2_gpt6_1_terra` (145-article subset) | 145 | 145 | 0 | 2 `evidence_not_verbatim`; 0 decision conflicts |
| Content coding v1, `pilot_60/v1_gpt-4.1` | 60 | 60 | 5 (4 `exclusive_category`, 1 `duplicate_category`) | 0 |

* In the v2 run, the model's own decision always matched the decision derived from its checklist.
* All eight demonstrations of screening v2 pass QC, and for each one the derived decision equals
  the researchers' decision.

## 9. Repository map

Where the items described in the supplementary materials live in the repository. Paths are
relative to the repository root; the folder tree is in §2.

### 9.1 Workflow layout

| Item | Location |
|---|---|
| Workflow root | repository root (`./`) |
| Command-line program for both tasks | `run.py` (e.g., `python run.py code --task news_selection/v2`) |
| Shared Python engine | `codes/` |
| Renders system prompt, JSON schema and chat messages | `codes/prompt.py` |
| Derives the screening v2 decision from the checklist | `codes/derive.py` |
| Quality-control checks | `codes/qc.py` |
| Task folders | `news_selection/`, `content_coding/` |
| Inside a task folder | `sources/` (verbatim source documents), `prompts/v1/`, `prompts/v2/` (one folder per prompt version, generated files in its `build/`), `runs/<sample>/` (the sample in `sample/`, its LLM runs and `validation/` reports) |
| Files that make up a prompt version, its user-message template and input data | `<task>/prompts/<version>/task.yaml` |
| Structured copy of the codebook (QC, human coding sheets, reliability) | `<task>/prompts/<version>/codebook.yaml` |
| Source snapshots and their SHA-256 hashes | `news_selection/sources/SOURCES.yaml`, `content_coding/sources/UPSTREAM.yaml` |
| Drift check against the content-coding project | `python run.py check-upstream` |
| Workflow additions kept apart from the sources | `content_coding/prompts/v1/additions/rationale.md`, `news_selection/prompts/v2/operational_notes.md` |
| Screening v2 demonstrations | `news_selection/prompts/v2/examples.yaml` |
| Content-coding demonstrations (none yet) | `content_coding/prompts/v1/examples.yaml` |
| Workflow diagram (Figure S1) | `workflow.png`, drawn by `plot_workflow.py` |

### 9.2 Data and results

| Item | Location |
|---|---|
| Human screening of the 450 pilot articles | `docs/Human_Annotation_Blinded_450.xlsx` |
| Human–AI comparison workbook (earlier AI screening) | `docs/Human_AI_Screening_Comparison_450.xlsx` |
| 450-article screening pilot (all runs) | `news_selection/runs/pilot_450/` (`v1_gpt6_luna/`, `v1_gpt6_1_terra/`, `v1_gpt6_1_sol/`, `v2_gpt6_1_terra/`) |
| Merged ratings and reliability (Figure S2) | `merge_screening_ratings.py`, `plot_reliability_alpha.py` → `reliability_alpha.csv`, `reliability_alpha.png` (in `pilot_450/`) |
| v1 vs. v2 comparison (Figures S3, S4) | `compare_v1_v2.py`, `plot_compare_v1_v2.py` → `compare_v1_v2.csv`, `compare_v2_rules.csv`, `compare_v1_v2_agreement.png`, `compare_v2_diagnostics.png` (in `pilot_450/`) |
| 450-article list and human decisions | `news_selection/runs/pilot_450/sample/ids.csv`, `input_cases.csv` |
| Comparison subset article list (145 articles) | `news_selection/runs/pilot_450/sample/ids_v2_check.csv` |
| Review sheet of the 56 v2 disagreements (evidence summary, tentative pattern, empty column for researcher rulings) | `news_selection/runs/pilot_450/v2_review_cases.csv` |
| Content-coding 60-article pipeline test | `content_coding/runs/pilot_60/v1_gpt-4.1/` |

## 10. Output schema field names

The supplementary materials describe the outputs in plain words. The JSON field names are listed
here. All schemas are sent as `response_format` (`json_schema`, `strict: true`): every property is
required, labels are enumerated and no additional properties are allowed. Schema files:
`<task>/prompts/<version>/build/schema.json`.

### 10.1 Screening v1

| Field | Type | Values | Described in the doc as |
|---|---|---|---|
| `article_id` | string | — | Article ID |
| `codes.decision` | string | Include, Exclude | Decision |
| `codes.reason` | string | short English text | Reason |

### 10.2 Screening v2

| Field | Type | Values | Described in the doc as |
|---|---|---|---|
| `article_id` | string | — | Article ID |
| `checklist.primary_subject` | string | one English sentence | Primary subject |
| `checklist.q1_extreme_weather_substantive` | {`evidence`, `answer`} | Yes, No | q1 |
| `checklist.q2_inclusion_criteria` | {`evidence`, `answer`[]} | I1, I2, I3, I4, None | q2 |
| `checklist.q3_forecast_or_notice_only` | {`evidence`, `answer`} | Yes, No | q3 |
| `checklist.q4_incidental_or_unrelated` | {`evidence`, `answer`} | Yes, No | q4 |
| `checklist.q5_geographic_basis` | {`evidence`, `answer`} | Study region (a); Nationwide analysis (b); Global or unrestricted analysis (c); Specific events outside the study region; Not applicable | q5 |
| `checklist.q6_disaster_without_weather_cause` | {`evidence`, `answer`} | Yes, No | q6 |
| `codes.model_decision` | string | Include, Exclude | The model's own decision |
| `codes.reason` | string | starts with the principal criterion | Reason |
| `codes.case_clarity` | string | Clear, Borderline | Case-clarity flag / Borderline flag |

Each `evidence` field holds verbatim excerpts in the original language, or an empty string, and is
written before its `answer`. Variables derived in code from the checklist (`codes/derive.py`, function
`screening_checklist`; defined in `news_selection/prompts/v2/codebook.yaml` with `derived: true`):

| Derived variable | Values | Described in the doc as |
|---|---|---|
| `decision` | Include, Exclude | Screening decision (compared with the human decision) |
| `decision_rule` | Include, E1 (pre-filter), E2, E3, E4, E5, No inclusion criterion | Recorded rule (the rule that decided the article) |

### 10.3 Content coding v1

Top-level fields, in this order: `global_id` (article ID), `rationale` (one string per variable,
written before the codes; the workflow addition), `codes` (the 12 variables; enumerated labels,
nullable), and `uncertainty_flags` (the variables coded Unclear or null).

| Variable ID | Name in the doc (codebook label) |
|---|---|
| `weather_event` | Weather event |
| `issue_frame` | Issue frame |
| `climate_change_linkage` | Climate-change linkage |
| `political_actor_mentions` | Political actor mentions |
| `policy_document_mentions` | Policy document mentions |
| `news_sources` | News sources |
| `affected_groups` | Affected groups |
| `impact_domains` | Impact domains |
| `risk_severity` | Risk severity |
| `response_type` | Response type |
| `response_efficacy` | Response efficacy |
| `news_tone` | News tone |

## 11. Prompt templates and section markers

The supplementary materials describe the messages in plain words. The exact text is given here.

### 11.1 User-message templates

Placeholders in braces are filled with the article's data, inserted verbatim (no truncation or
translation). Source: `user_template` in each version's `task.yaml`.

Screening v1 (no article ID):

```
Headline: {headline}

Full_Text:
{text}
```

Screening v2:

```
Article ID: {article_id}
Headline: {headline}

Full_Text:
{text}
```

Content coding v1. This is the ARTICLE section of the upstream `prompt_template.txt` of
climate-media-llm-coding, moved into the user message:

```
===== ARTICLE =====

Article ID: {article_id}
Headline: {headline}

Full text:
{text}
```

### 11.2 Section markers in the system message

The system message joins its parts with these headers (`codes/prompt.py`):

| Marker | Content that follows |
|---|---|
| (none) | Task instructions |
| `===== CODEBOOK =====` | Codebook or screening criteria text |
| `===== OPERATIONAL NOTES =====` | Operational notes (screening v2 only) |
| `===== OUTPUT INSTRUCTIONS =====` | Output instructions, followed by workflow additions such as the rationale instruction |

Screening v1 does not use these markers. Its system message is the verbatim Formal News Screening
Prompt v1.1.
