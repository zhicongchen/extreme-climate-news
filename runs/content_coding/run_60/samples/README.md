# run_60: where the 60 articles come from

- **Purpose:** pipeline test of content-coding prompt v1 (December 7, 2026). There is no human coding for this sample.
- **Population:** the 1,476 included articles (`Included articles_1475_normalized.csv` in `docs/content_coding/climate-media-llm-coding/data/processed/`).
- **Selection:** proportional stratified random sample by region x outlet, seed 2026, nothing excluded beforehand
  (`stratified_sample` in `codes/human.py`, used by `python run.py sample`).
- **Article list:** `ids.csv`. The original list was not kept; this one was rebuilt on December 23, 2026 from the coded
  articles in `prompts/v1/gpt-4.1/`. Drawing the sample again with the settings above gives the same 60 articles.
