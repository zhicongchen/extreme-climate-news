# LLM-assisted content analysis workflow

**Codebook → Prompt → OpenAI API coding → Reliability validation → Full-scale coding**

Comparative media coverage of climate-related extreme weather in Hong Kong, Macao and Shenzhen
(9 newspapers, 1,476 included articles).

![Workflow overview](docs/workflow.png)

*Regenerate with `python docs/make_workflow_diagram.py`.*

**Relation to `content anlysis/climate-media-llm-coding`.** This workflow is built on that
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

The prompt and schema files are verbatim snapshots in `tasks/content_coding/original/`, pinned by
SHA-256 in `UPSTREAM.yaml`. `python run.py check-upstream` reports when the source project has
changed (or a snapshot was edited by mistake); `--update` pulls the new versions.

## 中文速览

| 步骤 | 命令 | 产出 |
|---|---|---|
| (0) 同步上游 | `python run.py check-upstream` | 检查 climate-media-llm-coding 的 codebook / prompt / schema 是否有更新 |
| (1) Codebook | 在上游修改 codebook 后 `check-upstream --update`；`codebook.yaml` 为结构化副本 | 载入时自动核对 `codebook.yaml` 与上游 schema、codebook 原文是否一致 |
| (2) Prompt | `python run.py build-prompt` | 原样嵌入上游 system instructions + codebook + output instructions，使用上游 JSON Schema，并估算 token |
| (3) 抽样 + 人工编码表 | `python run.py sample --name pilot --n 60` | 按地区×报纸分层抽样，并为每位编码员生成带下拉菜单的 Excel |
| (4) LLM 编码 | `python run.py code --sample pilot --run-name pilot_v1` | 调用 OpenAI API（Structured Outputs，严格 JSON），可断点续跑 |
| (5) 信度检验 | `python run.py validate --coder human=... --coder llm=...` | Krippendorff's α（含 95% CI）、Cohen's κ、Gwet's AC1、一致率、F1、混淆矩阵、分歧清单 |
| (6) 全量编码 | `python run.py batch prepare --all --run-name full_v1 --submit` | Batch API（费用减半），结果合并为 `coded.csv` |

建议流程：pilot 样本用于修改 prompt / codebook（可多轮），**另抽一个从未用于调试的 test 样本**报告最终信度；两位人工编码员先计算人–人信度作为基准，再与 LLM 比较。新闻筛选也可用同一套流程（`--task screening`，见下文）。

---

## 1. Setup

```bash
cd workflow
pip install -r requirements.txt
cp .env.example .env        # then put your OPENAI_API_KEY in .env
```

Content coding reads climate-media-llm-coding's Phase 1 output
(`data/processed/Included articles_1475_normalized.csv`, 1,476 rows with `Include_ID`). If that
file is missing, run its `climate-media import` step, or switch `data:` in `task.yaml` to
`../docs/news selection/Included_Articles_1476_With_Policies.xlsx` (mapping given in the comments).
Screening reads `rawdata/`, a copy of the file in `../docs/news selection/`.
Everything generated goes to `runs/`, `prompts/`, `samples/` and `validation/` (set in `config.yaml` `paths:`; git-ignored, because they contain article text).

## 2. Folder layout

```
workflow/
├── run.py                       CLI entry point (python run.py --help)
├── config.yaml                  model, temperature, seed, concurrency, reliability thresholds
├── tasks/
│   ├── content_coding/          12-variable content analysis (codebook v0.4)
│   │   ├── task.yaml            prompt version, data file, user-message template
│   │   ├── original/            verbatim snapshots from climate-media-llm-coding + UPSTREAM.yaml
│   │   ├── additions/           text this workflow adds to the prompt (rationale field)
│   │   ├── codebook.yaml        structured copy of the codebook (QC, coding sheets, metrics)
│   │   └── examples.yaml        optional few-shot examples (empty = zero-shot)
│   └── screening/               Include/Exclude screening, criteria v2.3, prompt v1.1
├── codes/                       Python package
│   ├── task.py                  load task + codebook; checks codebook.yaml against upstream
│   ├── upstream.py              snapshot drift check / update
│   ├── prompt.py                codebook -> system prompt, JSON schema, messages, fingerprint
│   ├── llm.py                   OpenAI calls (sync + Batch API), resumable results, majority vote
│   ├── qc.py                    checks the schema cannot express (exclusivity, consistency…)
│   ├── data.py                  article loading; JSON <-> wide table
│   ├── human.py                 stratified sampling, Excel coding sheets
│   ├── metrics.py               κ, α, AC1, ICC, F1… (numpy only)
│   └── reliability.py           pairwise comparison + Excel/Markdown report
├── prompts/                     build-prompt output                (git-ignored)
├── samples/                     validation samples + coding sheets (git-ignored)
├── runs/                        one folder per --run-name          (git-ignored)
└── validation/                  reliability reports                (git-ignored)
```

## 3. Step by step

### (1) Codebook

The model reads `original/codebook_v0.4_pilot.md` verbatim. Change the codebook **upstream**
(in climate-media-llm-coding), then:

```bash
python run.py check-upstream            # what changed upstream?
python run.py check-upstream --update   # copy new versions into original/, re-pin hashes
```

`tasks/content_coding/codebook.yaml` is a structured copy of the same codebook used for QC, the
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
python run.py build-prompt --task screening
```

Writes `prompts/<task>/` once; if the folder exists it is skipped (`--force` rebuilds it): `system_prompt.md`, `schema.json`,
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

Current estimate (content coding, all 1,476 articles): ~4.5k-token static prefix + ~820 tokens per
article on average (max ≈ 26k), ≈ 7.8M input tokens in total, ≈ 1.3M output tokens with rationales.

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
* `samples/content_coding/<name>/human_coding_<coder>.xlsx`: one row per article; single-
  response variables have drop-downs, multiple-response variables have one 0/1 column per
  category, counts accept whole numbers; sheets `instructions` and `codebook` are included.
  Coders must work independently and blind to the LLM output.

### (4) LLM coding

```bash
python run.py code --sample pilot --run-name pilot_v1 --dry-run   # inspect the request, no cost
python run.py code --sample pilot --run-name pilot_v1 --limit 3   # try 3 articles first
python run.py code --sample pilot --run-name pilot_v1             # all of the sample
python run.py code --sample pilot --run-name pilot_v1_x3 --runs 3 # stability: 3 independent runs
```

Output in `runs/<run-name>/`:

| file | content |
|---|---|
| `results.jsonl` | one line per article × run: parsed JSON, model snapshot, `system_fingerprint`, tokens, QC findings, errors |
| `coded.csv` | wide table for analysis (majority vote if `--runs` > 1) incl. include_id / region / outlet / rationales |
| `coded_run<k>.csv` | each run separately (only with `--runs` > 1) |
| `qc_findings.csv` | rule violations. Errors match upstream `coding_validation.py` (schema, negative / non-integer counts, duplicate labels, General Extreme Weather exclusivity, Unclear/null not flagged, id mismatch — checked only when `user_template` shows `{article_id}`, which the screening prompt does not) plus empty arrays; warnings: absence categories or Unclear combined with other labels, cross-variable consistency |
| `summary.json` | status counts, models returned, token usage. `finalize` re-runs the QC on the stored outputs (offline), so these files always follow the current `qc.py` |
| `run_manifest.json`, `system_prompt.md`, `schema.json` | provenance, incl. upstream snapshot hashes and git HEAD |

Re-running the same command resumes: successfully coded items are skipped, failed ones retried.
A run folder refuses a different prompt or model (use a new `--run-name` for each prompt version).

### (5) Reliability validation

```bash
# human vs human (baseline), human vs LLM
python run.py validate --name pilot_v1 \
  --coder coderA=samples/content_coding/pilot/human_coding_coderA.xlsx \
  --coder coderB=samples/content_coding/pilot/human_coding_coderB.xlsx \
  --coder gpt=runs/pilot_v1 \
  --reference coderA

# LLM run-to-run stability
python run.py validate --name pilot_stability \
  --coder r1=runs/pilot_v1_x3@run1 --coder r2=runs/pilot_v1_x3@run2 \
  --coder r3=runs/pilot_v1_x3@run3
```

`--coder` accepts a human Excel sheet, an LLM run folder (`coded.csv`), `results.jsonl`, or any CSV
in the same wide format (e.g. an adjudicated gold-standard sheet). Report in
`validation/<task>/<name>/`:

| sheet | content |
|---|---|
| `variable_summary` | per pair × variable: **Krippendorff's α** with bootstrap 95% CI, **Cohen's κ** (+CI), **Gwet's AC1**, % agreement, verdict; multi-response adds exact match, mean Jaccard, micro/macro F1; counts add ICC(2,1), Pearson/Spearman, MAE, exact and ±1 agreement |
| `category_summary` | per category: prevalence for each coder, κ, α, AC1, precision / recall / F1 (coder_b vs reference) |
| `all_coders_alpha` | α across all coders (≥ 3 coders) |
| `confusion_matrices` | single-response variables |
| `disagreements` | every disagreeing article with both values and the LLM rationale → material for revising the prompt / codebook |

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
python run.py batch prepare --all --run-name full_v1            # writes batch_input_*.jsonl
python run.py batch submit  --run-name full_v1
python run.py batch status  --run-name full_v1
python run.py batch collect --run-name full_v1                  # -> results.jsonl, coded.csv
python run.py code --all --run-name full_v1                     # retry any failed items (sync)
```

(`python run.py code --all --run-name full_v1` also works synchronously.)

## 4. Screening with the API (`--task screening`)

`tasks/screening/` reuses the same engine for Include/Exclude screening:

* `instructions.md` is the verbatim instruction payload of
  `docs/news selection/Formal_News_Screening_Prompt_v1.1.md` (criteria v2.3 + 13 few-shot examples).
* Rule **E1** (< 100 non-whitespace characters) is applied in Python before any API call, as the
  prompt requires; those articles are recorded with `status: prefiltered`.
* Output: `decision` (`Include`/`Exclude`) and `reason`.

```bash
python run.py build-prompt --task screening
python run.py sample --task screening --name screen_test --n 300 --coders coderA
python run.py code   --task screening --sample screen_test --run-name screen_v1_1
python run.py validate --task screening --coder human=samples/screening/screen_test/human_coding_coderA.xlsx \
                       --coder gpt=runs/screen_v1_1 --reference human
python run.py batch prepare --task screening --all --run-name screen_full --submit
```

The screening prompt is long (~19k tokens with the 13 examples), so all 7,212 articles are about
143M input tokens before caching: use the Batch API. The examples are documented as illustrative,
so do not include them in a validation sample.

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
* Release: code, `tasks/` (upstream snapshots, additions, codebook.yaml, examples), `config.yaml`,
  and the reliability reports. Article texts and the generated folders are not committed.
* Data protection: full article texts are sent to the OpenAI API. Check that this is compatible
  with the newspapers' / database licence terms.
