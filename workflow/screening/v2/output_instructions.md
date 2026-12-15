Return one JSON object that conforms to the supplied JSON Schema.

## `article_id`

Copy the Article ID from the input exactly.

## `checklist`

`primary_subject`: one English sentence naming what the article is mainly about.

Each question below has two fields, filled in this order:

- `evidence`: one or more short verbatim excerpts (at most two sentences each) from the headline or full text that bear on the question, in the original language, separated by " … ". Copy the characters exactly: do not translate, paraphrase, shorten inside an excerpt, or add words. Use an empty string only when no passage bears on the question.
- `answer`: one of the permitted values.

1. `q1_extreme_weather_substantive` — Is extreme weather (an event, trend, impact, risk, or response) the primary focus of the article or one of its substantive subjects? Answer `Yes` or `No`. Answer `No` when extreme weather serves only as background, metaphor, a secondary detail, or a narrative device.
2. `q2_inclusion_criteria` — Which of the inclusion criteria does the article meet substantively? List every one that applies from `I1`, `I2`, `I3`, `I4`; use `["None"]` alone when none applies. A mere forecast does not meet I1, and routine forecasts, warnings, or announcements do not meet I3 or I4.
3. `q3_forecast_or_notice_only` — Does exclusion criterion E2 apply (the article mainly lists forecasts, storm paths, warning signals, or generic precautions, without substantive reporting of actual impacts, specific responses, or broader risks and governance)? Answer `Yes` or `No`.
4. `q4_incidental_or_unrelated` — Does exclusion criterion E3 apply (extreme weather is incidental background, metaphor, a secondary detail, or a narrative device in an otherwise unrelated article)? Answer `Yes` or `No`.
5. `q5_geographic_basis` — On what basis, if any, is the article geographically eligible? Answer one of: `Study region (a)`; `Nationwide analysis (b)`; `Global or unrestricted analysis (c)`; `Specific events outside the study region` (exclusion criterion E4); `Not applicable` (only when the answer to q1 is `No`).
6. `q6_disaster_without_weather_cause` — Does exclusion criterion E5 apply (the article concerns a disaster with no identifiable extreme-weather connection)? Answer `Yes` or `No`; answer `No` when the article is not about a disaster.

## `codes`

- `model_decision`: Your own overall decision under the criteria, `Include` or `Exclude`.
- `reason`: One short English sentence beginning with the principal criterion.
  Examples: "E2: …", "E4: …", "I2/I4: …".
- `case_clarity`: Is the case clear or borderline? Answer `Clear`, or `Borderline` when the evidence supports more than one reasonable reading or a criterion is close to its threshold. This is the separate human-check flag that Decision Rule 7 allows; it never adds a third decision.

Return only the JSON object, with no Markdown or commentary.
