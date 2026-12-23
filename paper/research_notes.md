# Extreme climate news: LLM-assisted content analysis workflow and research notes

**Codebook → Prompt → OpenAI API coding → Reliability → Full-scale coding**

Comparative media coverage of climate-related extreme weather in Hong Kong, Macao and Shenzhen
(9 newspapers, 1,476 included articles).

![Workflow overview](workflow.png)

*Regenerate with `python plot_workflow.py`.*

**Relation to `docs/content_coding/climate-media-llm-coding`.** This workflow is built on that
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

The prompt and schema files are read directly from `docs/` (there is no second copy). Every command that uses a
prompt warns if its fingerprint no longer matches the one recorded by `build-prompt`, so an edit to a prompt file
or to a document in `docs/` does not go unnoticed.

Part I (§1–5) is the workflow guide: setup, folder layout, the steps and the reporting checklist.
Part II (§6–11) holds the research notes: prompt fingerprints, token usage, quality control,
repository map, output schema fields and prompt templates.

## 中文速览

| 步骤 | 命令 | 产出 |
|---|---|---|
| (0) 检查 prompt | 自动（`build-prompt`、`code`、`batch` 运行时） | 若 prompt 文件或其读取的 `docs/` 文档在 build 之后被修改，会给出警告 |
| (1) Codebook | 在 `docs/` 中以新版本号另存 codebook，并在 `task.yaml` 中引用；`codebook.yaml` 为结构化副本 | 载入时自动核对 `codebook.yaml` 与上游 schema、codebook 原文是否一致 |
| (2) Prompt | `python run.py build-prompt --task content_coding/run_60/v1` | 原样嵌入上游 system instructions + codebook + output instructions，使用上游 JSON Schema，并估算 token |
| (3) 抽样 + 人工编码表 | `python run.py sample --task content_coding/run_60/v1 --n 150` | 新建 `run_150/`：按地区×报纸分层抽样，复制 prompt，并为每位编码员生成带下拉菜单的 Excel |
| (4) LLM 编码 | `python run.py code --task content_coding/run_150/v1 --run-name gpt-4.1` | 调用 OpenAI API（Structured Outputs，严格 JSON），可断点续跑 |
| (5) 信度检验 | `python run.py reliability --task content_coding/run_150/v1 --coder human=... --coder llm=...` | Krippendorff's α（含 95% CI）、Cohen's κ、Gwet's AC1、一致率、F1、混淆矩阵、分歧清单 |
| (6) 全量编码 | `python run.py batch prepare --task content_coding/run_1476/v1 --run-name gpt-4.1 --submit` | Batch API（费用减半），结果合并为 `coded.csv` |

建议流程：pilot 样本用于修改 prompt / codebook（可多轮），**另抽一个从未用于调试的 test 样本**报告最终信度；两位人工编码员先计算人–人信度作为基准，再与 LLM 比较。新闻筛选也可用同一套流程（`--task news_selection/run_450/v2`，见下文）。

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
`docs/news_selection/Included_Articles_1476_With_Policies.xlsx` (mapping given in the comments).
Screening reads `rawdata/`, a copy of the file in `docs/news_selection/`.
Everything generated goes under `runs/<task>/run_<N>/`: samples in `samples/`, built prompts in `prompts/<version>/build/`, LLM runs in `prompts/<version>/<model>/` and `reliability` reports in `analysis/`. These folders can contain article text, so check before committing them.

## 2. Folder layout

`docs/` and `runs/` each have one subfolder per task, `news_selection/` and `content_coding/`.
`docs/<task>/` holds the research documents (the codebook or criteria, with their own version
numbers). `runs/<task>/` holds one folder per set of articles, named by the number of articles (`run_450/`).
Each run folder is complete in itself:

* `samples/` – which articles, where they come from and how they were drawn (`README.md`), and their human coding;
* `prompts/<version>/` – the prompt files you edit, what `build-prompt` generates from them (`build/`), and one
  subfolder per model with its results. A prompt version is one way of asking the model to apply the same codebook;
* `analysis/` – reliability reports, comparisons between versions or models, and figures.

A new run folder gets its own copy of the prompt, so the same version can exist in several run folders (content
coding v1 is in `run_60/` and `run_230/`). Copies are the same prompt only if their fingerprints are equal; give a
changed prompt a new version number. The Python engine in `codes/` is shared by both tasks.

| Task | v1 | v2 | v3 |
|---|---|---|---|
| `news_selection/` | prompt taken directly from `docs/` (Formal News Screening Prompt v1.1, verbatim; criteria v2.3) | criterion checklist with verbatim evidence; decision derived in code; criteria v2.3 | design of v1 with the revised documents (Formal News Screening Prompt v1.2, verbatim; criteria v2.4) |
| `content_coding/` | prompt taken directly from `docs/` (climate-media-llm-coding, codebook v0.4) | design of v1 with codebook v0.5 (`Codebook Draft_v5.docx`) | – |

```
./
├── run.py                       CLI entry point (python run.py --help)
├── config.yaml                  model, temperature, seed, concurrency, reliability thresholds
├── codes/                       shared Python engine (both tasks, all versions)
│   ├── task.py                  load a task version + codebook; checks codebook.yaml against schema and prompt text
│   ├── prompt.py                codebook -> system prompt, JSON schema, messages, fingerprint
│   ├── derive.py                derived variables computed from the model's answers (screening v2 decision)
│   ├── llm.py                   OpenAI calls (sync + Batch API), resumable results, majority vote
│   ├── qc.py                    checks the schema cannot express (exclusivity, consistency, verbatim evidence…)
│   ├── data.py                  article loading; JSON <-> wide table
│   ├── human.py                 stratified sampling, Excel coding sheets
│   ├── metrics.py               κ, α, AC1, ICC, F1… (numpy only)
│   └── reliability.py           pairwise comparison + Excel/Markdown report
├── docs/                        research documents, read verbatim by the prompts
│   ├── news_selection/          screening criteria, formal prompt, human annotation and comparison workbooks
│   └── content_coding/          codebook drafts, human coding workbook, climate-media-llm-coding/
└── runs/
    ├── news_selection/          Include/Exclude screening, criteria v2.3 (v1, v2) and v2.4 (v3)
    │   └── run_450/             450-article pilot
    │       ├── samples/         README.md, ids.csv (450), ids_v2_check.csv (145-article subset), input_cases.csv (human decisions)
    │       ├── prompts/
    │       │   ├── v1/          docs-based: verbatim formal prompt (criteria + 13 examples); decision + reason
    │       │   │   ├── task.yaml, codebook.yaml
    │       │   │   ├── Formal_News_Screening_Prompt_v1.1_system.md   system block extracted from the docs/ file
    │       │   │   ├── build/   build-prompt output (generated)
    │       │   │   └── gpt6_luna/, gpt6_1_terra/, gpt6_1_sol/        LLM runs
    │       │   ├── v3/          as v1, with formal prompt v1.2 (criteria v2.4); same files and models
    │       │   └── v2/          criterion checklist with evidence, decision derived in code
    │       │       ├── task.yaml    prompt parts, output contract, data, prefilter
    │       │       ├── instructions.md, output_instructions.md, operational_notes.md (DRAFT), schema.json
    │       │       ├── codebook.yaml    model variables + derived variables (decision, decision_rule, checklist answers)
    │       │       ├── examples.yaml    8 contrastive demonstrations (verbatim excerpts; DRAFT checklist answers)
    │       │       ├── build/   build-prompt output (generated)
    │       │       └── gpt6_luna/, gpt6_1_terra/, gpt6_1_sol/        LLM runs
    │       └── analysis/        merge/reliability, v1 vs v2 and v1 vs v3 scripts with their tables and figures; v2 and v3 review sheets
    └── content_coding/          12-variable content analysis (codebook v0.4 in v1, v0.5 in v2)
        ├── run_60/              60-article pipeline test (no human coding)
        │   ├── samples/         README.md, ids.csv
        │   └── prompts/v1/      prompt files, build/, gpt-4.1/
        └── run_230/             human coding set of 230 articles; 48 coded so far (Coder_A)
            ├── samples/         README.md, ids.csv (48), human_Coder_A.csv, source.json
            ├── prompts/v1/      docs-based: task.yaml, codebook.yaml, examples.yaml, additions/ (rationale field), build/,
            │                    gpt6_luna/, gpt6_1_terra/, gpt6_1_sol/
            ├── prompts/v2/      as v1, with codebook v0.5; same files and models
            └── analysis/
                ├── reliability_v1/   Coder_A and the three v1 runs (codebook v0.4 categories)
                ├── reliability_v2/   Coder_A (codes mapped to v0.5) and the three v2 runs
                └── compare_v1_v2/    v1 vs v2 on shared categories: scripts, tables, figure
```

`--task` names a prompt version in a run folder (`news_selection/run_450/v2`); a shorter name works when it fits only
one (`news_selection/v2`). `--run-name` is the folder of one LLM run inside that prompt version, by convention the
model (`gpt6_1_terra`). `code` and `batch` read the articles from the run folder's `samples/ids.csv` unless
`--ids-file` or `--all` is given.

The version folders were renamed from earlier labels; run manifests written before the rename
keep the old `task_version`. The earlier labels and the full prompt fingerprints are in §6; the
prompt hash in every result identifies the version unambiguously.

### Naming and file-organization conventions

**Top level.** The repository root is the workflow root: every path is relative to it, and scripts
run from it. There is one `.gitignore` (at the root) and one documentation file (this one, no
separate README). `docs/` holds the research documents unchanged; the workflow reads them in place and
never writes to them. `rawdata/` holds full article texts and is not committed.

**Task folders** are named after the research step in the study's own terms (`news_selection/`,
`content_coding/`), the same under `docs/` and `runs/`. The folder name is the task's address in `--task` (`news_selection/run_450/v2`). The
`name:` field in `task.yaml` is separate: it is recorded in run manifests and in the schema name sent
to the API, so it keeps its original value (`screening`) for continuity with past runs.

**Inside `docs/` and `runs/`:**

| Folder | Holds | Edited by hand? |
|---|---|---|
| `docs/<task>/` | research documents (the codebook or criteria), human annotation workbooks | yes: prompts read these files directly |
| `runs/<task>/run_<N>/` | everything about one set of N articles; full-scale coding is `run_1476/` | – |
| `run_<N>/samples/` | `README.md` (where the N come from and how), the article list (`ids.csv`) and human coding sheets | generated, then filled in by coders |
| `run_<N>/prompts/<vN>/` | one prompt version: `task.yaml`, `codebook.yaml`, prompt parts, examples | yes |
| `run_<N>/prompts/<vN>/build/` | what `build-prompt` generates (`system_prompt.md`, `schema.json`, `example_messages.json`, `manifest.json`) | never: rebuild with `--force` |
| `run_<N>/prompts/<vN>/<model>/` | one LLM run (e.g. `run_450/prompts/v2/gpt6_1_terra`) | no |
| `run_<N>/analysis/` | analysis scripts and their outputs; `reliability` reports in `reliability_<version>/` (`reliability_<version>_<name>/` for extra comparisons) | the scripts; also the `tentative_pattern` and `researcher_ruling` columns of `v2_review_cases.csv` |

Because prompts read `docs/` directly, editing a document there changes the prompt. Save a revised
criteria or codebook file under a new version number instead of editing one that a prompt uses.

**Three version numbers, kept apart:**

| Version | Where | Example | Changes when |
|---|---|---|---|
| Codebook / criteria | file names in `docs/<task>/` | criteria v2.3, codebook v0.4 | the research instrument changes; every prompt version using it is rebuilt |
| Prompt version | folder `run_<N>/prompts/vN/` and `version:` in `task.yaml` | v1, v2 | a new way of asking the model gets a new folder; raise `version` after any change that reaches the model |
| Prompt fingerprint | `prompt_sha256` in `build/manifest.json` and every result | `74ada9ce…` | automatically, whenever any text sent to the model changes |

`codebook.yaml` in a version folder is not the codebook itself: it lists the output variables the
code checks (QC, coding sheets, reliability), and its `version:` names the codebook version it follows.

**Paths.** Paths inside `task.yaml` are relative to that file's folder (`../../../../../docs/…`); all other
paths (data, `--coder` arguments, script comments) are relative to the repository root.

**Records are never rewritten.** `run_manifest.json`, `results.jsonl` and run folders keep the names
and paths in use when the run was made (`"task": "screening"`, old `workflow/…` and `docs/content anlysis/…` paths, earlier labels
such as `1.1.0`). A rename changes folders and documentation only; §6 maps earlier labels to current ones.
On Dec 23, 2026 the folders were regrouped by number of articles: `<task>/runs/pilot_450/` became
`runs/news_selection/run_450/`, `pilot_60` became `run_60` and `human230` became `run_230`; an LLM run
`<sample>/<vN>_<model>/` became `run_<N>/prompts/<vN>/<model>/`. The document copies in `<task>/sources/` and the
command `check-upstream` were dropped: prompts read `docs/` directly.

**Words.** "Screening" remains the ordinary word for the activity (screening v2, `screening_checklist`,
`merge_screening_ratings.py`); only the folder is called `news_selection`. "System prompt" means the
system message only (the part identical for every article); the complete request for one article is
`build/example_messages.json`, which contains article text and must be checked before committing.

## 3. Step by step

### (1) Codebook

The model reads `codebook/codebook_v0.4_pilot.md` in `docs/content_coding/climate-media-llm-coding/` verbatim. To
change the codebook, save it there under a new version number and point `codebook_text:` in a new prompt version's
`task.yaml` to it.

`codebook.yaml` in the prompt folder is a structured copy of the same codebook used for QC, the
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
python run.py build-prompt --task content_coding/run_60/v1
python run.py build-prompt --task news_selection/run_450/v2
```

Writes `build/` in the prompt folder once; if the folder exists it is skipped (`--force` rebuilds it): `system_prompt.md`, `schema.json`,
`example_messages.json` (a complete request for one article) and `manifest.json` (prompt fingerprint and token
estimate).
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

Current estimate (content coding, all 1,476 articles; `runs/content_coding/run_60/prompts/v1/build/manifest.json`):
~3.6k-token static prefix + ~730 tokens per article on average (max ≈ 21k), ≈ 6.3M input tokens in
total, ≈ 1.3M output tokens with rationales. Measured token usage of the pilot runs is in §7.

### (3) Validation samples and human coding

```bash
# development (pilot) set: used to revise prompt / codebook, can be re-coded many times
python run.py sample --task content_coding/run_60/v1 --n 80 --coders coderA coderB       # creates run_80/
# held-out test set: never used for prompt tuning; report final reliability on it
python run.py sample --task content_coding/run_60/v1 --n 150 --coders coderA coderB --exclude-runs run_80
```

* Creates `runs/<task>/run_<N>/` with `samples/` (incl. a `README.md` on how the sample was drawn) and a copy of the
  `--task` prompt in `prompts/<version>/`.
* Proportional stratified random sample by `region × outlet` (fixed seed, reproducible).
* Sheets list `article_id` (Global_ID) and `include_id`.
* Few-shot example articles are excluded automatically, earlier samples with `--exclude-runs`.
* `samples/human_coding_<coder>.xlsx`: one row per article; single-
  response variables have drop-downs, multiple-response variables have one 0/1 column per
  category, counts accept whole numbers; sheets `instructions` and `codebook` are included.
  Coders must work independently and blind to the LLM output.

### (4) LLM coding

```bash
python run.py code --task content_coding/run_80/v1 --run-name gpt-4.1 --dry-run      # inspect the request, no cost
python run.py code --task content_coding/run_80/v1 --run-name gpt-4.1 --limit 3      # try 3 articles first
python run.py code --task content_coding/run_80/v1 --run-name gpt-4.1                # all of the sample
python run.py code --task content_coding/run_80/v1 --run-name gpt-4.1_x3 --runs 3    # stability: 3 independent runs
```

Output in `prompts/<version>/<run-name>/` of the run folder:

| file | content |
|---|---|
| `results.jsonl` | one line per article × run: parsed JSON, model snapshot, `system_fingerprint`, tokens, QC findings, errors |
| `coded.csv` | wide table for analysis (majority vote if `--runs` > 1) incl. include_id / region / outlet / rationales |
| `coded_run<k>.csv` | each run separately (only with `--runs` > 1) |
| `qc_findings.csv` | rule violations (errors and warnings); the checks are listed in §8.1 |
| `summary.json` | status counts, models returned, token usage. `finalize` re-runs the QC on the stored outputs (offline), so these files always follow the current `qc.py` |
| `run_manifest.json`, `system_prompt.md`, `schema.json` | provenance: prompt fingerprint, model settings, and the exact prompt and schema sent |

Re-running the same command resumes: successfully coded items are skipped, failed ones retried.
A run folder refuses a different prompt or model (each prompt version has its own folder; use a new `--run-name` for each model).

### (5) Reliability

```bash
# human vs human (baseline), human vs LLM
python run.py reliability --task content_coding/run_80/v1 \
  --coder coderA=runs/content_coding/run_80/samples/human_coding_coderA.xlsx \
  --coder coderB=runs/content_coding/run_80/samples/human_coding_coderB.xlsx \
  --coder gpt=runs/content_coding/run_80/prompts/v1/gpt-4.1 \
  --reference coderA

# LLM run-to-run stability
python run.py reliability --task content_coding/run_80/v1 --name stability \
  --coder r1=runs/content_coding/run_80/prompts/v1/gpt-4.1_x3@run1 \
  --coder r2=runs/content_coding/run_80/prompts/v1/gpt-4.1_x3@run2 \
  --coder r3=runs/content_coding/run_80/prompts/v1/gpt-4.1_x3@run3
```

`--coder` accepts a human Excel sheet, an LLM run folder (`coded.csv`), `results.jsonl`, or any CSV
in the same wide format (e.g. an adjudicated gold-standard sheet); paths are relative to
the repository root. Report in `analysis/reliability_<version>/` of the `--task` run folder; `--name X` writes `analysis/reliability_<version>_X/` for a second comparison;
`--force` overwrites:

| sheet | content |
|---|---|
| `variable_summary` | per pair × variable: **Krippendorff's α** with bootstrap 95% CI, **Cohen's κ** (+CI), **Gwet's AC1**, % agreement (+CI), verdict; multi-response adds exact match, mean Jaccard, micro/macro F1; counts add ICC(2,1), Pearson/Spearman, MAE, exact and ±1 agreement |
| `category_summary` | per category: prevalence for each coder, κ, α, AC1, precision / recall / F1 (coder_b vs reference) |
| `all_coders_alpha` | α across all coders (≥ 3 coders) |
| `confusion_matrices` | single-response variables |
| `disagreements` | every disagreeing article with both values and the LLM rationale → material for revising the prompt / codebook |

`reliability` also draws two figures into the same folder (`python run.py plot-reliability --task <task>/run_<N>/<version>` redraws them):
`variable_agreement.png/.pdf` (per variable, each coder vs the reference: percent agreement and Krippendorff's α, each
with its bootstrap 95% CI) and `category_agreement.png/.pdf` (every categorical variable, per category: percent agreement
and Krippendorff's α on the yes/no decision for each article; α is undefined, and not drawn, where neither coder used the category).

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
python run.py sample --task content_coding/run_80/v1 --all                          # creates run_1476/ with all articles
python run.py batch prepare --task content_coding/run_1476/v1 --run-name gpt-4.1    # writes batch_input_*.jsonl
python run.py batch submit  --task content_coding/run_1476/v1 --run-name gpt-4.1
python run.py batch status  --task content_coding/run_1476/v1 --run-name gpt-4.1
python run.py batch collect --task content_coding/run_1476/v1 --run-name gpt-4.1    # -> results.jsonl, coded.csv
python run.py code --task content_coding/run_1476/v1 --run-name gpt-4.1             # retry any failed items (sync)
```

(The last command also works on its own, without the Batch API.)

## 4. Screening with the API (`--task news_selection/run_450/v1` or `…/v2`)

`news_selection/` reuses the same engine for Include/Exclude screening. Versions v1 and v2 apply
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
python run.py build-prompt --task news_selection/run_450/v2
python run.py code --task news_selection/run_450/v2 --run-name gpt6_1_terra --model gpt-6.1-terra   # add --ids-file for a subset
python runs/news_selection/run_450/analysis/compare_v1_v2.py        # v1 vs v2 against the human, by group
python runs/news_selection/run_450/analysis/plot_compare_v1_v2.py   # figures of the comparison
python run.py sample --task news_selection/run_450/v2 --all          # full scale: run_7212/, then batch prepare
```

`runs/news_selection/run_450/samples/ids_v2_check.csv` holds the version-comparison subset of the
450-article pilot: the 39 articles where all three v1 models agreed with each other but not with
the human, 60 controls where they agreed with the human, and 46 articles on which the v1 models
split. Demonstration articles of either version are excluded. The subset over-represents hard cases,
so use it to compare versions, not to estimate reliability. `v2_review_cases.csv` lists the 56 v2
disagreements with the human with a tentative pattern and an empty `researcher_ruling` column.

On all 450 articles, v2 agrees with the human about as well as v1: Δα is +.012 (Luna), −.001 (Terra) and +.010 (Sol),
and every paired 95% CI includes zero (`compare_v1_v2.csv`).

![Screening v1 vs v2: agreement with the human, paired change, disagreements](../runs/news_selection/run_450/analysis/compare_v1_v2_agreement.png)

### 4.1 Prompt v3: Screening Criteria v2.4 (Dec 23, 2026)

v3 keeps the design of v1 and replaces the document with Formal News Screening Prompt v1.2. Two things
changed: Screening Criteria v2.4 accept only articles with substantive coverage of Guangdong, Hong Kong or
Macao (nationwide and global analyses no longer qualify on their own; Geographic eligibility, E4 and Decision
Rule 5), and Example 12 was replaced and the reason of Example 13 revised. The checklist design (v2) was not
carried over to the new criteria because it did not agree better with the human than v1.

Agreement with the human coder on the same 450 articles (`compare_v1_v3.csv`; bootstrap 95% CI, 1,000 resamples):

| Model | α, v1 (criteria v2.3) | α, v3 (criteria v2.4) | Δα [95% CI] | McNemar p | Agreement v1 → v3 | Model Include / human Exclude | Model Exclude / human Include |
|---|---|---|---|---|---|---|---|
| GPT-6 Luna | .687 [.617, .753] | .728 [.655, .791] | +.042 [−.009, .091] | .163 | 84.9% → 86.9% | 53 → 49 | 15 → 10 |
| GPT-6.1 Terra | .729 [.661, .792] | .735 [.666, .797] | +.006 [−.035, .047] | 1.000 | 87.3% → 87.6% | 32 → 34 | 25 → 22 |
| GPT-6.1 Sol | .722 [.656, .786] | .762 [.694, .821] | +.040 [.002, .082] | .078 | 86.7% → 88.7% | 46 → 37 | 14 → 14 |

![Screening v1 vs v3: agreement with the human, paired change, disagreements](../runs/news_selection/run_450/analysis/compare_v1_v3_agreement.png)

* All three models stay in the tentative range (.667 ≤ α < .800). Among the three models, α = .881 [.844, .914].
* The geography rule works as intended. Of the 16 articles that at least one v2 run had classified as nationwide
  or global analysis, v1 included 12 (Luna), 6 (Terra) and 11 (Sol); v3 includes 2, 1 and 0. The human had already
  excluded 13 of the 16.
* The human decisions were made with criteria v2.2. Four articles that the human included are now excluded on
  geography by at least two models and need a new human decision: MDN-01533, SSD-00119, SSD-00141, SSD-00336.
* Most of the remaining disagreement is not about geography. In 28 articles all three models include and the human
  excludes; all are local (preparedness drills, flood-control infrastructure, observed temperature or rainfall
  records, transport suspensions). They are listed with the models' reasons in `v3_review_cases.csv`.
* Decisions also changed on local articles that the revision does not concern, in both directions. The models are not
  fully deterministic and each version was run once, so part of the v1–v3 difference is run-to-run variation.
* Leaving out the four pilot articles that are also few-shot examples in the prompt changes α by about .005 or less.

```bash
python run.py code --task news_selection/run_450/v3 --run-name gpt6_1_sol --model gpt-6.1-sol
python runs/news_selection/run_450/analysis/compare_v1_v3.py        # reliability of v3, v1 vs v3
python runs/news_selection/run_450/analysis/plot_compare_v1_v3.py   # figure of the comparison
```

### 4.2 Content coding prompt v2: codebook v0.5 (Dec 23, 2026)

v2 keeps the design of v1 and replaces the codebook with v0.5 (`Codebook Draft_v5.docx`): Flooding, Public safety and
Public Institutions removed; Tourists and Business owners added; Neutral and Mixed tone separated; definitions for the
impact domains; scientific and technical officials excluded from political actors. The schema with the new labels is
`coding_output_v0.5.schema.json`.

**The human codes are still v0.4 codes** (Coder_A, 48 articles), so human, v1 and v2 codes were mapped to the categories
both codebooks can express (mapping: `compare_v1_v2.py`). The results are provisional until articles are coded by hand
with v0.5. The split of Neutral and Mixed and the two new affected groups could not be tested.

Krippendorff's α with Coder_A, v1 → v2, on the same 41–48 articles (paired CIs in `compare_v1_v2.csv`):

| Variable | GPT-6 Luna | GPT-6.1 Terra | GPT-6.1 Sol | Among the three models |
|---|---|---|---|---|
| `weather_event` | .808 → .795 | .833 → .799 | .784 → .735 | .925 → .870 |
| `issue_frame` | .457 → .453 | .475 → .556 | .448 → .489 | .879 → .830 |
| `climate_change_linkage` | .410 → .505 | .544 → .410 | .541 → .541 | .829 → .880 |
| `political_actor_mentions` | .605 → .614 | .683 → .535 | .677 → .695 | .944 → .930 |
| `policy_document_mentions` | .547 → .582 | .538 → .545 | .567 → .486 | .826 → .892 |
| `news_sources` | .642 → .687 | .664 → .687 | .690 → .684 | .863 → .849 |
| `affected_groups` | .629 → .621 | .637 → .522 | .663 → .654 | .792 → .824 |
| `impact_domains` | .718 → .696 | .713 → .689 | .701 → .673 | .887 → .847 |
| `risk_severity` | .672 → .502 | .540 → .582 | .480 → .493 | .716 → .777 |
| `response_type` | .499 → .483 | .511 → .494 | .456 → .492 | .815 → .822 |
| `response_efficacy` | .703 → .766 | .692 → .725 | .693 → .659 | .763 → .761 |
| `news_tone` | .431 → .463 | .524 → .457 | .648 → .555 | .705 → .694 |

![Content coding v1 vs v2: agreement with the human and paired change, by variable](../runs/content_coding/run_230/analysis/compare_v1_v2/compare_v1_v2_agreement.png)

*Regenerate with `compare_v1_v2.py`, then `plot_compare_v1_v2.py` (in `runs/content_coding/run_230/analysis/compare_v1_v2/`).*

* No variable reaches .800 with the human for any model in v2. Most v1–v2 differences are within sampling error.
* Flooding has no place in v0.5, and the models put it in Other. Without the category Other, α for weather event is
  .832 (Luna), .874 (Terra) and .833 (Sol), the same as v1 to within .01.
* In MPD-00122, ODN-00782 and ODN-00796 the human counted scientific officials, whom v0.5 excludes; all three models
  give 0. Without these three articles α for political actors is .739, .683 and .786 (v1: .570, .621, .569). The
  articles were identified from the disagreements, so this is exploratory.
* The models assign more categories than the human, mainly Scientific Explanation, Risk reduction, Risk assessment,
  Early warning and Emergency Response.

## 5. Reproducibility and reporting checklist

* Model: set a dated snapshot in `config.yaml`; the snapshot actually served and its
  `system_fingerprint` are stored per article. `temperature: 0` and a fixed `seed` reduce but do
  not eliminate variation; quantify it with `--runs 3` and the stability check above.
  Reasoning models (o-series, gpt-5 family) ignore temperature; use `reasoning_effort` instead.
* Prompt: `task.yaml` version + `prompt_sha256` in every result; keep each prompt version in its own run folder; log what changed and why
  (from the `disagreements` sheet). Commit the upstream files in climate-media-llm-coding too:
  they were untracked there when this workflow was set up.
* Validation design: human–human reliability first, then human (or adjudicated gold) vs LLM on a
  held-out sample that was never used for prompt development; report α / κ with CIs per variable
  (and per category for multi-response variables).
* Release: code, the source documents in `docs/` that the prompts read, the prompt version folders (additions, codebook.yaml, examples), `config.yaml`,
  and the reliability reports. Article texts and the generated folders are not committed.
* Data protection: full article texts are sent to the OpenAI API. Check that this is compatible
  with the newspapers' / database licence terms.

---

# Part II — Research notes

Technical details moved out of `docs/Tables and Figures.docx` (Dec 15, 2026). The figures come from
the LLM runs under `runs/news_selection/run_450/prompts/` and `runs/content_coding/run_60/prompts/`
(`summary.json`, `run_manifest.json`) and from the prompt manifests under `runs/*/*/prompts/*/build/`.

## 6. Prompt versions, earlier labels, and fingerprints

Every result stores `prompt_sha256`. It is a SHA-256 hash, computed by `codes/prompt.py`, over
everything that defines the prompt except the article: system prompt, JSON schema, demonstration
messages and user-message template. A run folder refuses results whose fingerprint or model differs
from its own, so each coded article can be traced to the exact prompt version.

| Task / version | Earlier label | Prompt fingerprint (SHA-256) |
|---|---|---|
| Screening v1 | 1.1.0 | `26662dd90e5072be90143eeb0c33a31b237b1a488125ed50dc296b99ddb6cfab` |
| Screening v2 | 1.2.0 | `74ada9ce9daee7a2dc888a5db2f2cdc0305550366a05eb5e48f8305a9291e23d` |
| Screening v3 | – | `0ba77b3bbd05d0c44db7851104a98f243ed883a12fe8c7e6f3401d06b6c8a73d` |
| Content coding v1 | 1.0.0 | `66f42e614ff8a9d9fa46f59d2c8ee10c37628fef8f14467196c9fe53188953f0` |
| Content coding v2 | – | `f2e52fce4cb4878e195fbbf872cbcf46644c14991b00f8636865a40c5240dabc` |

* The versions were renamed v1 and v2 on Dec 13, 2026. Run manifests written before that date record
  the earlier labels. The fingerprints did not change with the rename.
* The article-ID QC correction of Dec 11, 2026, which re-ran QC offline on stored outputs, did not
  modify any prompt, so the fingerprints stayed the same.
* Every revision of a prompt changes its fingerprint.
* Content coding v1 also records its upstream snapshot: climate-media-llm-coding at Git commit
  `0b0fe9a`, snapshot date Dec 4, 2026, upstream prompt version 0.3.0. The per-file SHA-256 hashes
  are in each run's `run_manifest.json`.

## 7. Token usage

All runs used temperature 0, seed 20261202, a completion-token cap of 16,000 and the model's default
reasoning effort. Prompt tokens include cached tokens; output tokens include reasoning tokens.

### 7.1 Screening v1 and v3, 450-article pilot (three models)

Each run coded 448 articles through the API. The other 2 were excluded by rule E1 before the call.

| Run | Model | Date | Prompt tokens (cached) | Output tokens (reasoning) |
|---|---|---|---|---|
| `run_450/prompts/v1/gpt6_luna` | gpt-6-luna | 2026-12-07 | 7,998,101 (7,570,404) | 60,881 (37,877) |
| `run_450/prompts/v1/gpt6_1_terra` | gpt-6.1-terra | 2026-12-09 | 7,998,101 (7,587,378) | 37,686 (16,164) |
| `run_450/prompts/v1/gpt6_1_sol` | gpt-6.1-sol | 2026-12-09 | 7,998,101 (7,587,378) | 25,040 (2,984) |
| `run_450/prompts/v3/gpt6_luna` | gpt-6-luna | 2026-12-23 | 7,936,725 (7,526,139) | 58,559 (35,340) |
| `run_450/prompts/v3/gpt6_1_terra` | gpt-6.1-terra | 2026-12-23 | 7,936,725 (7,526,139) | 38,190 (16,411) |
| `run_450/prompts/v3/gpt6_1_sol` | gpt-6.1-sol | 2026-12-23 | 7,936,725 (7,526,139) | 25,349 (3,300) |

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
| `run_60/prompts/v1/gpt-4.1` | gpt-4.1-2025-04-14 | 2026-12-07 | 323,391 (208,384) | 31,473 (0) |

That is about 5,390 prompt tokens per article (64% cached) and 525 output tokens per article, most of
them rationales. Planning estimate from the prompt manifest for all 1,476 included articles: a static
prefix of about 3,570 tokens plus about 730 tokens per article, about 6.3M input tokens in total.

### 7.4 Content coding v2, 48 human-coded articles

| Run | Model | Date | Prompt tokens (cached) | Output tokens (reasoning) |
|---|---|---|---|---|
| `run_230/prompts/v2/gpt6_luna` | gpt-6-luna | 2026-12-23 | 270,971 (231,569) | 93,779 (66,054) |
| `run_230/prompts/v2/gpt6_1_terra` | gpt-6.1-terra | 2026-12-23 | 270,971 (231,569) | 52,907 (29,781) |
| `run_230/prompts/v2/gpt6_1_sol` | gpt-6.1-sol | 2026-12-23 | 270,971 (226,642) | 44,602 (13,740) |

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
| Screening v1, `run_450/prompts/v1/gpt6_luna` | 448 (2 excluded by E1 before the call) | 448 | 0 (after the ID correction) | 0 |
| Screening v1, `run_450/prompts/v1/gpt6_1_terra` | 448 | 448 | 0 | 0 |
| Screening v1, `run_450/prompts/v1/gpt6_1_sol` | 448 | 448 | 0 | 0 |
| Screening v3, `run_450/prompts/v3/gpt6_luna` | 448 | 448 | 0 | 0 |
| Screening v3, `run_450/prompts/v3/gpt6_1_terra` | 448 | 448 | 0 | 0 |
| Screening v3, `run_450/prompts/v3/gpt6_1_sol` | 448 | 448 | 0 | 0 |
| Screening v2, `run_450/prompts/v2/gpt6_1_terra` (145-article subset) | 145 | 145 | 0 | 2 `evidence_not_verbatim`; 0 decision conflicts |
| Content coding v1, `run_60/prompts/v1/gpt-4.1` | 60 | 60 | 5 (4 `exclusive_category`, 1 `duplicate_category`) | 0 |
| Content coding v2, `run_230/prompts/v2/gpt6_luna` | 48 | 48 | 2 `empty_array` | 1 `consistency` |
| Content coding v2, `run_230/prompts/v2/gpt6_1_terra` | 48 | 48 | 0 | 0 |
| Content coding v2, `run_230/prompts/v2/gpt6_1_sol` | 48 | 48 | 0 | 0 |

* In the v3 runs, 225 requests (43 Luna, 99 Terra, 83 Sol) first failed on the tokens-per-minute limit with 8 parallel
  requests per model; all were coded on a retry with 2. The failed attempts stay in `results.jsonl` as `api_error`
  (organization ID masked) and are not used.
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
| Command-line program for both tasks | `run.py` (e.g., `python run.py code --task news_selection/run_450/v2`) |
| Shared Python engine | `codes/` |
| Renders system prompt, JSON schema and chat messages | `codes/prompt.py` |
| Derives the screening v2 decision from the checklist | `codes/derive.py` |
| Quality-control checks | `codes/qc.py` |
| Task folders | `docs/news_selection/`, `docs/content_coding/`, `runs/news_selection/`, `runs/content_coding/` |
| Inside `runs/<task>/run_<N>/` | `samples/` (where the N articles come from, article list, human coding), `prompts/<version>/` (prompt files, generated files in `build/`, one subfolder per model run), `analysis/` (reliability reports, comparisons, figures) |
| Files that make up a prompt version, its user-message template and input data | `runs/<task>/run_<N>/prompts/<version>/task.yaml` |
| Structured copy of the codebook (QC, human coding sheets, reliability) | `runs/<task>/run_<N>/prompts/<version>/codebook.yaml` |
| Check that a prompt is unchanged since it was built | automatic in `build-prompt`, `code` and `batch prepare` (fingerprint against `build/manifest.json`) |
| Workflow additions kept apart from the sources | `runs/content_coding/run_230/prompts/v1/additions/rationale.md`, `runs/news_selection/run_450/prompts/v2/operational_notes.md` |
| Screening v2 demonstrations | `runs/news_selection/run_450/prompts/v2/examples.yaml` |
| Content-coding demonstrations (none yet) | `runs/content_coding/run_230/prompts/v1/examples.yaml` |
| Workflow diagram (Figure S1) | `workflow.png`, drawn by `plot_workflow.py` |

### 9.2 Data and results

| Item | Location |
|---|---|
| Human screening of the 450 pilot articles | `docs/news_selection/Human_Annotation_Blinded_450.xlsx` |
| Human–AI comparison workbook (earlier AI screening) | `docs/news_selection/Human_AI_Screening_Comparison_450.xlsx` |
| 450-article screening pilot (all runs) | `runs/news_selection/run_450/prompts/v1/`, `…/v2/` and `…/v3/` (each: `gpt6_luna/`, `gpt6_1_terra/`, `gpt6_1_sol/`) |
| Merged ratings and reliability (Figure S2) | `merge_screening_ratings.py`, `plot_reliability_alpha.py` → `reliability_alpha.csv`, `reliability_alpha.png` (in `runs/news_selection/run_450/analysis/`) |
| v1 vs. v2 comparison (Figures S3, S4) | `compare_v1_v2.py`, `plot_compare_v1_v2.py` → `compare_v1_v2.csv`, `compare_v2_rules.csv`, `compare_v1_v2_agreement.png`, `compare_v2_diagnostics.png` (in `runs/news_selection/run_450/analysis/`) |
| v1 vs. v3 comparison and reliability of v3 | `compare_v1_v3.py`, `plot_compare_v1_v3.py` → `reliability_alpha_v3.csv`, `compare_v1_v3.csv`, `compare_v1_v3_changes.csv`, `v3_review_cases.csv`, `compare_v1_v3_agreement.png` (in `runs/news_selection/run_450/analysis/`) |
| 450-article list and human decisions | `runs/news_selection/run_450/samples/ids.csv`, `input_cases.csv` |
| Comparison subset article list (145 articles) | `runs/news_selection/run_450/samples/ids_v2_check.csv` |
| Review sheet of the 56 v2 disagreements (evidence summary, tentative pattern, empty column for researcher rulings) | `runs/news_selection/run_450/analysis/v2_review_cases.csv` |
| Content-coding 60-article pipeline test | `runs/content_coding/run_60/prompts/v1/gpt-4.1/` |
| How each sample was drawn | `samples/README.md` in every run folder |

## 10. Output schema field names

The supplementary materials describe the outputs in plain words. The JSON field names are listed
here. All schemas are sent as `response_format` (`json_schema`, `strict: true`): every property is
required, labels are enumerated and no additional properties are allowed. Schema files:
`runs/<task>/run_<N>/prompts/<version>/build/schema.json`.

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
`screening_checklist`; defined in `runs/news_selection/run_450/prompts/v2/codebook.yaml` with `derived: true`):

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
