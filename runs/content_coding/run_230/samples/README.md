# run_230: where the 230 articles come from

- **Purpose:** human coding with the 12-variable codebook, to validate the LLM codes.
- **Population:** the 1,476 included articles.
- **Selection:** stratified random sample without replacement, 9 newspaper strata, proportional allocation with at least 8
  articles per newspaper, seed 20261113 (Python `random.Random`); then random allocation to three non-overlapping
  phases: Pilot 30, Development 50, Validation 150. The allocation and weights per newspaper are in the sheet
  `Sampling_Allocation` of `docs/content_coding/Extreme_Weather_Human_Coding_230_Binary.xlsx`.
- **Coded so far:** 48 of the 230 articles, by Coder_A (28 Pilot, 20 Development); Coder_B has not started. The LLM runs
  cover these 48 articles.
- **Files:** `ids.csv` (the 48 coded articles), `human_Coder_A.csv` (their codes), `source.json` (record of the import with
  `python run.py import-human`).
