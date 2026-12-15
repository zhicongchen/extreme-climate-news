# Article Screening Criteria

**Version:** 2.3 — geographic scope revision  
**Study:** Comparative Media Coverage of Climate-Related Extreme Weather Events  
**Screening unit:** One newspaper article, assessed using its original Chinese headline and full text  
**Allowed decisions:** `Include` / `Exclude`

## 1. Screening Task

Determine whether an article substantively covers extreme weather events, their impacts, risks, or responses, considering its primary subject and geographic scope. The presence or repetition of extreme-weather keywords alone is insufficient. Read the headline and full text together.

## 2. Inclusion Criteria

An article is eligible when extreme weather is its primary focus **or one of its substantive subjects**, and at least one of the following applies:

**I1. Extreme Weather Events and Trends.** Substantive reporting or analysis of the occurrence, development, intensity, characteristics, or long-term trends of extreme weather, including typhoons (台风／颱風), extreme rainfall (暴雨、极端降雨／極端降雨、强降雨／強降雨), heatwaves and extreme heat (热浪／熱浪、高温／高溫、酷热／酷熱), cold spells (寒潮、低温／低溫), severe convective weather (强对流／強對流、雷暴、雷雨大风／雷雨大風、龙卷风／龍捲風、冰雹), droughts (干旱／乾旱), storm surges (风暴潮／風暴潮), and other extreme weather phenomena. A mere forecast of upcoming conditions is insufficient (E2).

**I2. Impacts and Consequences.** Substantive reporting or analysis of human, health, social, economic, infrastructural, or environmental impacts of extreme weather, including weather-induced floods, landslides, and mudslides. A firsthand account qualifies if the impacts of extreme weather are a substantive focus.

**I3. Risk Assessment and Future Projections.** Substantive analysis of extreme-weather risks, exposure, vulnerability, longer-term changes, and future risks; routine forecasts or warning notices alone do not qualify.

**I4. Responses, Adaptation, and Governance.** Substantive reporting or analysis of specific emergency actions, rescue and recovery, preparedness measures, adaptation, public policy, institutional responses, infrastructure, or technologies addressing extreme-weather risks or impacts. General instructions or routine announcements with no substantive coverage do not qualify.

**Geographic eligibility.** Eligible articles may (a) substantively cover extreme-weather events, impacts, risks, or responses in Guangdong Province, Hong Kong, or Macao, including multi-region events with substantive coverage of consequences or responses in the study region; (b) substantively analyze nationwide extreme-weather long-term patterns or risks, or nationwide disaster risk reduction and climate adaptation policies, rather than merely summarize specific extreme-weather events or impacts across provinces; or (c) substantively analyze global or geographically unrestricted long-term extreme-weather trends, risks, or related adaptation issues, rather than merely compile reports of specific events or impacts across foreign countries or regions. Nationwide or international roundups of specific extreme-weather events do not qualify solely because they cover many locations. Passing mentions of Guangdong, Hong Kong, or Macao in lists of affected or forecast areas, warnings, or administrative responses do not establish substantive geographic relevance. An article's publication location is not decisive.

## 3. Exclusion Criteria

Exclude an article if **any** of the following applies, even if extreme-weather keywords or eligible locations are mentioned:

**E1. Insufficient Length.** The main text (`Full_Text`) contains **fewer than 100 characters**, excluding whitespace but including punctuation, Chinese and non-Chinese characters. Do not count the headline. Apply this objective threshold in Python before calling the LLM; a text of exactly 100 characters is not excluded by length alone.

**E2. Forecasts, Warnings, and Routine Notices Without Substantive Coverage.** The article mainly lists predicted weather, storm paths, expected rainfall or temperatures, warning signals, or generic precautionary instructions, without substantive reporting or analysis of actual impacts, specific responses, or broader risks and governance. This exclusion applies even to lengthy articles and forecasts mentioning Guangdong, Hong Kong, or Macao.

**E3. Lack of Substantive Relevance.** Extreme weather serves mainly as incidental background, metaphor, a secondary detail, or a narrative device in an otherwise unrelated article (such as a business story, tourist feature, cultural essay, biographical profile, conservation announcement, or general climate-policy discussion). A genre alone is never grounds for exclusion; topical substance determines eligibility.

**E4. Specific Events Outside the Geographic Scope.** The article primarily reports one or more specific extreme-weather events or their impacts in places outside Guangdong Province, Hong Kong, and Macao, without substantively covering extreme-weather events, impacts, risks, or responses in the study region. This includes nationwide multi-province disaster roundups and international roundups covering multiple countries or regions (such as Europe or Southeast Asia). Incidental mentions of Guangdong, Hong Kong, or Macao in location lists, nationwide warnings, or administrative-response lists do not override this exclusion. Adding general reflections on global climate change does not override this exclusion. Distinguish such event roundups from substantive nationwide policy or long-term risk analysis and from genuine global or geographically unrestricted thematic analysis, which may qualify under Geographic eligibility (b) or (c).

**E5. Disasters Without an Identifiable Weather-Related Cause.** The article concerns a disaster with no identifiable extreme-weather connection, such as a human-caused fire or a landslide unrelated to weather. Weather-induced secondary disasters remain eligible under I2.

## 4. Decision Rules and Precedence

1. Apply **E1** programmatically before submitting an article to the LLM.
2. For the remaining articles, read headline and full text; identify the article's substantive subject rather than counting keywords.
3. Check **E2** carefully: forecasts, warning announcements, or generic preparedness notices do not qualify simply because they concern extreme weather or mention the study region. By contrast, actual impacts, detailed risk analysis, and specific actions discussed substantively can qualify.
4. Apply **E3** to incidental mentions, literary narratives, career profiles, and unrelated topics. Editorials, opinion pieces, and firsthand disaster accounts can qualify when their substance meets I1–I4.
5. Before applying **E4**, determine whether the article primarily reports specific extreme-weather events or impacts (including multi-province or multinational roundups) or instead provides substantive nationwide policy/long-term risk analysis or genuine global/geographically unrestricted thematic analysis. For event-based reporting, require substantive coverage of events, impacts, risks, or responses in Guangdong Province, Hong Kong, or Macao; incidental location mentions are insufficient. Apply **E4** to out-of-scope event reports and roundups.
6. Apply **E5** to disasters without a supported weather connection.
7. Output exactly one decision (`Include` or `Exclude`) and a concise English reason giving the principal criterion. If multiple exclusions apply, use the most decisive one; a separate human-check flag may be used without adding a third decision class.
