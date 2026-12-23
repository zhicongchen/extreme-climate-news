# run_450: where the 450 articles come from

- **Purpose:** human validation of news selection (Include / Exclude).
- **Population:** the 7,212 deduplicated articles from 9 newspapers (`Merged_Deduplicated_9Newspapers_v2.3_Provisional.xlsx`).
- **Selection:** stratified simple random sample without replacement, 9 newspapers x 2 classes of the earlier AI screening
  (Include / Exclude) x 25 articles, seed 20261022 (Python `random.Random`). Equal allocation, so newspapers and included
  articles are not represented in proportion to the population.
- **Human decisions:** one coder, blind to the AI decision, in `docs/news_selection/Human_Annotation_Blinded_450.xlsx`. The
  workbook's instructions name Screening Criteria v2.2; prompts v1 and v2 use v2.3, prompt v3 uses v2.4.
- **Earlier AI decisions:** `docs/news_selection/Human_AI_Screening_Comparison_450.xlsx`.
- **Files:** `ids.csv` (the 450 articles), `input_cases.csv` (human and earlier AI decisions), `ids_v2_check.csv` (145-article
  subset used for the first v2 run: 39 articles where the three v1 models agreed with each other but not with the human, 60
  controls where they agreed with the human, 46 on which the v1 models split; it over-represents hard cases).
