# Full-Sample News Screening Prompt — v1.1 (Geographic Scope Revision)

**Study:** Comparative Media Coverage of Climate-Related Extreme Weather Events  
**Screening criteria:** v2.3  
**Examples:** 13 researcher-reviewed few-shot demonstrations  
**Input language:** Original Chinese (simplified or traditional)  
**Output language:** English reason; `Include` or `Exclude` label  

## Reproducibility note

This v1.1 prompt revises the geographic scope provisions of Screening Criteria v2.2 to v2.3. Only Geographic eligibility (b) and (c) (with clarifying language in the same paragraph), E4, and Decision Rule 5 are substantively revised. All 13 researcher-reviewed few-shot examples and their labels/reasons are retained unchanged. This revised prompt was not used in the original full-sample v2.2 screening and must be logged as a separate revision. The **SYSTEM / INSTRUCTIONS** section below is the intended instruction payload; the introductory heading and metadata above, and the input template after the instructions, are documentation, not part of the instruction payload. Record actual interface instructions, screening runs, model identifiers when available, and all revisions separately.

The length rule **E1** is to be applied outside the LLM by programmatic counting of non-whitespace characters in `Full_Text`, excluding the headline. A result of exactly 100 characters is eligible for model evaluation. The decision returned by the model for remaining articles is a binary label, plus one short English reason.

## SYSTEM / INSTRUCTIONS — exact content to use

# Article Screening Criteria and Few-shot Examples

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

## 5. Few-shot Examples

**Selection:** Purposively chosen, researcher-reviewed examples illustrating both ordinary and borderline cases. Full Chinese articles are reproduced below as supplied in the working sample files, except for the two additional cases drawn from the source text discussed during criteria development. The nationwide cold-wave excerpt did not include an original headline; the bracketed English descriptor is only a placeholder, **not a source headline**. Before using this set as a literal API prompt, substitute its authentic headline if available, or explicitly use the text-only example as such.

**Methodological note:** These examples are illustrative prompt demonstrations, not a randomly sampled validation set. They must not be reused as independent evidence of model accuracy. The `Reason` text expresses the assigned label concisely; do not ask the LLM to reproduce any hidden chain of thought.

### Example 01 — Include

**Headline:** 破边洲两行山客中暑 直升机两度出动救援

**Article (original Chinese):**

> 【明报专讯】酷热天气警告昨日持续生效11小时，西贡破边洲昨午两小时内先后有两名行山客怀疑中暑，政府飞行服务队直升机奉召到场协助。其中一男由直升机救起送往湾仔停机坪，再由救护车送院。
>
> 警方昨午12 时9 分接获民安队人员报案，指于近破边洲观景台发现一名行山男子怀疑中暑不适。男子其后由奉召到场的飞行服务队直升机救起送往湾仔停机坪，再由救护车送往律敦治医院治理。
>
> 约1 小时后，警方昨午1 时27 分接报，指一名57岁外籍男子在破边洲观景台附近怀疑中暑，头晕呕吐。飞行服务队直升机再次奉召到场，其后该男子经救援人员即场检查后拒绝送院，由消防陪同下山，自行离开。
>
> 天文台昨晨6时45分发出酷热天气警告，下午5时45分取消。天文台表示，高空反气旋正为广东带来普遍晴朗天气，昨午本港酷热，大部分地区气温升至33℃或以上。展望随后一两日大致天晴及酷热。
>
> 国庆日（10 月1 日）预料部分时间有阳光，日间仍然酷热。一股东北季候风预料会在本周后期逐渐影响华南，令该区云量较多及有几阵骤雨，气温略降。

**Decision:** `Include`  
**Reason:** The article reports two heat-related medical emergencies in Hong Kong and the rescue operations carried out during very hot weather.

### Example 02 — Include

**Headline:** 遵循指引勿以身犯险

**Article (original Chinese):**

> 超强台风"桦加沙"日前吹袭本澳，造成多处严重水浸、树木倒塌等意外。在政府超前部署，前线人员秉持为民服务的精神，无私付出投入抗风最前线，成功抵御这次风王袭澳危机。
>
> 八号或以上风球高挂，留守家中，避免到海边追风观浪，保障个人生命安全，同时减轻前线警务、工作人员负担，是所有人应遵的责任。"桦加沙"吹袭期间，香港有一家四口冒险到岸边追风观浪，结果母亲及幼儿遭巨浪卷走，父亲落海救人不果同样待援……母子最终获救却情况严重，过程中要附近渔民冒险救助，贪一时刺激酿成严重后果，实在不值。
>
> 观乎本澳，有居住黑沙环海滨公园附近的居民指出，气象局二十三日下午五时悬挂八号风球，随后两个小时，海滨公园仍见居民散步、跑步。虽然悬挂八号风球初期风势未算猛烈，只是"天有不测风云"，恶劣天气往往骤然而至，抱着侥幸心态、把握暴风雨前的平静"跑多转"，随时换来被巨浪卷走、疾风吹跌受伤、要他人冒险营救的险象。意外一次都嫌多，居民、跑友应提高危机意识，恶劣天气下遵循指引，安守家中，勿让自身、他人生命置于危难之中。
>
> 贾大厨

**Decision:** `Include`  
**Reason:** The commentary focuses on typhoon-related dangers in Macao and urges residents to follow safety guidance during severe weather.

### Example 03 — Include

**Headline:** 台风反复来袭，不能有麻痹情绪和侥幸心理

**Article (original Chinese):**

> 　　广东省气象台消息，今年第21号台风"麦德姆"的中心于10月5日14时50分前后在广东省湛江市徐闻县东部沿海登陆，登陆时中心附近最大风力有14级(42米/秒，强台风级)，中心最低气压965百帕。由于此前"桦加沙"登陆时是13级，"麦德姆"已成为今年登陆广东的最强台风。 
>
>  　　抵御"麦德姆"，广东防风应急响应提升为Ⅰ级，全省上下正在全力以赴。 
>
>  　　时值国庆中秋假期，人流车流密集，叠加广东近期已遭受多次台风袭击，部分地区特别是粤西土壤含水量比较饱和，承灾能力明显减弱，此次"麦德姆"来袭无疑是对广东防灾工作的严峻考验。 
>
>  　　在此关键时刻，必须坚持底线思维、极限思维，把困难估计得更充分一些，把措施准备得更周全一些。正如省委主要领导在防御台风视频调度会上所强调的，要始终把人员安全放在第一位，尽最大努力把灾害损失降到最低。 
>
>  　　人民至上、生命至上是防灾抗灾的首要原则，为此就要坚决果断地做好人员转移安置工作，特别是对在建工地、临时工棚、危旧房屋、低洼易涝区、地质灾害隐患点等风险区域，必须坚决果断组织人员转移避险，做到应转尽转、不漏一人，同时全力做好安置点的服务管理，让接受安置者无后顾之忧。 
>
>  　　防灾抗灾必须突出关键重点。要加强对高空构筑物、海上船只等的安全管理，做好暴雨洪涝灾害防御，紧盯山区降雨集雨情况，强化对水库、山塘等的巡查值守，防范地质灾害，落实旅游业防御措施，关停相关景区景点并妥善安置滞留旅客。 
>
>  　　此外，还需统筹各类救援力量和物资装备，为抢险救援及台风过后关键设施的防护抢修做好准备，保障社会基本运转。 
>
>  　　台风防御不是政府的"独角戏"，而是全民"大合唱"。当下这个节点，对享受浪漫长假的市民和游客来说，也是容易滋生麻痹情绪和侥幸心理的时候，而这种情绪和心理恰是防灾抗灾的大敌。 
>
>  　　湛江市应急部门提醒市民游客，强台风会带来狂风、巨浪、风暴潮等危险，海边区域风险极高；为了自身安全，台风期间请务必远离海边，避免在沿海堤坝、沙滩、礁石等区域逗留；应尽量待在室内安全地带，关注官方发布的预警信息，听从相关部门安排，切勿因好奇或冒险心理而贸然前往海边。 
>
>  　　来自官方的类似警醒不仅及时而且必要！毕竟风景一直都在，生命却只有一次。大自然的力量值得敬畏，不要为了在朋友圈多发一张飞沙走石的高赞照片而拿生命冒险，也不要执着于"来都来了"而罔顾警示轻视风险，坚持在危险区域滞留"观景"。 
>
>  　　抵御台风需要各方合力，而对市民和旅客来说，服从安排就是对防灾抗灾工作的最大支持。当景区关闭、航线停航、列车停运、酒店劝退时，请多一份理解、少一份抱怨；当社区和村干部挨家提醒尽快转移、交警管制道路分流车辆时，不妨少一些牢骚，多一份配合。个人暂时"小不便"，换来的是社会的"大安全"，何乐而不为？ 
>
>  　　灾害天气来临，往往也是谣言横飞为抗灾添乱的时刻。在这个时候，一方面要紧密关注权威信息，另一方面也要自觉与谣言切割，不盲信所谓"内部消息"，不随手转发"旧闻新炒"和各种耸人听闻的P图，坚决不让谣言成为"次生灾害"。 
>
>  　　众志成城，无惧风浪。这个国庆中秋假期虽有台风肆虐，但只要全省上下通力合作，其安宁与温暖的底色相信就不会减弱。

**Decision:** `Include`  
**Reason:** The commentary centers on Typhoon Matmo's landfall in Guangdong and the need for disaster preparedness and public cooperation.

### Example 04 — Include

**Headline:** 以周密准备筑牢防台风坚固防线 尽最大努力把灾害损失降到最低

**Article (original Chinese):**

> 　　南都讯 南方日报记者徐林 骆骁骅 通讯员岳宗 今年第21号台风"麦德姆"于10月5日下午在湛江市徐闻县东部沿海登陆，对我省特别是粤西地区带来严重的强风暴雨影响。此前省委省政府已就台风防御工作进行多轮调度部署，各项防范应对举措全面有序推开。5日上午，省委书记黄坤明主持召开视频调度会，根据台风演进新态势，进一步会商研判，优化完善防御部署，强调要认真学习贯彻习近平总书记关于防汛防台风工作的重要指示精神，迅速进入战时状态，以高度负责的态度和严谨细致的作风，把各项防御措施抓紧抓实抓到位，严阵以待、严防死守，全力以赴打赢这场台风防御硬仗。省委副书记、省政府党组书记，深圳市委书记孟凡利出席会议。 
>
>  　　会上，省委常委、常务副省长张虎通报了前期全省台风防御工作进展，现场先后连线了湛江、茂名、阳江、江门等市，听取当地防御准备情况的汇报。 
>
>  　　黄坤明在讲话中代表省委、省政府向假期仍坚守战斗在防汛防台风一线的同志们表示慰问和感谢。他指出，这次台风"麦德姆"呈逐步加强态势，来袭时正值国庆中秋假期，人流车流密集，叠加我省近期已遭受多次台风袭击，部分地区特别是粤西土壤含水量比较饱和，承灾能力明显减弱，给我们做好防范工作带来了更大挑战。全省各地各部门要深刻认识当前防汛防台风面临的复杂严峻形势，坚持人民至上、生命至上，坚持底线思维、极限思维，坚持守土有责、守土尽责，坚决克服麻痹思想、松劲心态，发扬连续作战精神，以"时时放心不下"的责任感推动各项防御措施落地见效，尽最大努力把灾害损失降到最低，以坚固防线维护好人民群众生命财产安全和社会大局平安稳定。要始终把人员安全放在第一位，坚决果断周密做好人员转移安置工作，根据台风变化持续高效推进危险区域群众转移，对前期已转移地区进行再排查，做到应转尽转；同时尽心尽责做好安置点服务管理，确保转移群众基本生活需求。要突出关键重点，对各项防御措施进行再检查再落实，把防风作为重中之重，加强对塔吊、龙门架、户外广告牌等高空构筑物和悬挂物的安全管理，对海上各类船只严格落实"船回港、人上岸"措施；突出做好暴雨洪涝灾害防御工作，紧盯粤西山区降雨集雨情况，强化对水库、山塘、中小河流的巡查值守和科学调度，有效化解成涝风险；高度关注防内涝工作，对低洼易涝点保持实时监测，第一时间做好应急排涝抢险；严密防范地质灾害，加强对削坡建房、山区公路、铁路沿线以及地质灾害隐患点的巡查监测，一旦发现异常立即报告、果断处置；坚决落实旅游业防御措施，推动相关景区景点及时采取关停管控措施，面向旅客广泛发布预警信息和防范要求，妥善做好滞留旅客安置安抚工作。要坚持精准高效，争分夺秒开展抢险救援，统筹各类救援力量和救灾物资装备，以最高优先级推进被困人员、失联人员搜救工作，全力做好台风过后通信、交通、供电、供水、供气等关键设施的防护抢修，有力保障社会基本运转。要强化宣传引导，滚动发布灾情进展、救援动态、避险提示，主动回应社会关切。要统筹抓好灾后重建，突出做好卫生消杀和防疫工作，及时开展灾毁设施和房屋修缮，安全有序推进复工复产，尽快恢复正常生产生活秩序。全省各级党委政府特别是湛江、茂名、阳江、江门等市要坚决扛起主体责任，党政负责同志要靠前指挥，各级防汛责任人要全部上岗，做到责任到位、工作到位；省三防总指挥部要加强统一指挥、统筹协调；气象、自然资源、水利等部门要加强会商研判，及时滚动发布预警信息；各部门要强化信息共享、措施联动、资源统筹，确保指挥体系高效顺畅、指令执行坚决有力。 
>
>  　　省领导冯忠华、张国智、胡劲军、张少康、陈良贤参加会议。

**Decision:** `Include`  
**Reason:** The article reports Guangdong authorities' emergency planning and protective measures in response to Typhoon Matmo.

### Example 05 — Include

**Headline:** 工作暑警降门槛 多区35℃即升级 未纳湿球黑球温度 劳处：续检视不排斥

**Article (original Chinese):**

> 【明报专讯】本港本月初破百年高温纪录，劳工处仍只发出最低级别的黄色「工作暑热警告」，掀起社会讨论。劳工处昨日宣布今起改善工作暑热警告系统，新增两个升级条件，包括极端酷热天气特别提示生效时，警告升级门槛会降低，惟继续采用「香港暑热指数」，未有采纳多名天文台前台长倡议的「湿球黑球温度」。劳工处表示暑热指数在香港较湿热的环境下，对热压力反应较敏感，会继续检视并改良系统，包括研究加入湿球黑球温度数据为系统指标之一。
>
> 增两升级条件 今起实施
>
> 劳工处长许泽森昨公布新措施时称，主要利用原有机制增设两个升级条件（见表），提高系统对异常高温的敏感度。他说决定今日起实施，是因预料酷热天气或持续，希望改良系统及早保障工人，并及早搜集数据，会留意持份者意见，持续检讨系统。
>
> 其中一个新增升级条件为当天文台发出极端酷热天气特别提示时，工作暑热警告升级门槛会降低，例如以往京士柏站或9个监测站中有4个香港暑热指数达32，方会触发红色警告，在新制下，京士柏站或9 个监测站中有两个香港暑热指数达32，已达触发门槛。
>
> 另一新条件与地区实测气温挂钩，当天文台39 个气温监测站中，有四成实测气温达35 ℃ ， 除触发警告门槛降低外，警告级别亦会自动上调一级，例如当京士柏站或9 个监测站中有4 个香港暑热指数达30 ，以往只触发黄色警告，倘同时有四成监察站实测气温达35℃，会直接触发红色警告。
>
> 新制下料每年最多7红2黑
>
> 劳工处副处长（职业安全及健康）蒋志豪称，据天文台提供过往的气象分析，套用新系统后，每年可能有4至7日会发出红色警告、1至2日发出黑色警告；以本月8日及9日天气而言，新制下8日会发出红色及黑色警告，9日会发出红色。
>
> 被问为何本月9 日高温破纪录仅触发红色警告，蒋志豪解释热压力有多个因素，包括气温、湿度、风速、太阳幅射等，当日湿度及风速较本月8 日理想，又说曾与天文台量度湿球黑球温度，结果反映本月8日热压力风险较高。
>
> 暑热指数按湿球温度（ 80% ）、黑球温度（ 5% ）和乾球温度（ 15% ）综合计算；湿球黑球温度则按湿球温度（ 70% ）、黑球温度（ 20% ）、乾球温度（10%）计算，当中黑球温度反映太阳热辐射和风力影响。天文台前台长林超英、李本滢及岑智明近期先后促请劳工处改用国际通用的黑球湿球温度。
>
> 沿用暑热指数因港潮湿
>
> 称与湿球黑球各有优势
>
> 就今次未采纳湿球黑球温度，劳工处高级职业环境卫生师（发展）黄志清称，现时使用的香港暑热指数与湿球黑球温度并无抵触，同属筛选工具，处方亦不排斥使用湿球黑球温度。他说香港较湿热，暑热指数在湿热情况下对热压力的反应较敏感，而湿球黑球温度则在阳光充沛、乾燥日子较敏感。他说，即使采用湿球黑球温度，因其只属筛选工具，需再研究怎样运算才可评估中暑风险；目前劳工处指引以香港暑热指数为基础， 利用ISO 7933 预测热应变模型，评估某热压力环境下工人劳动量与核心温度上升情况，定出调整休息时间门槛，避免工人核心温度超出38℃。
>
> 蒋志豪重申，香港暑热指数与湿球黑球温度为不同的评估工具，各有应用场景及优势，不同地方的人能承受的热压力程度不同，不宜硬套其他地区所用标准。
>
> 指沿用暑热指数不科学 林超英：待处理的缺憾
>
> 劳工处今日起于原有工作暑热警告系统加入两个新触发条件，惟未应多名天文台前台长建议采用「湿球黑球温度」。有份倡议的天文台前台长林超英回应称，新安排吸收极端酷热提示和实测气温作发出警告的因素属进步，惟仍以「香港暑热指数」为基本因子，并不科学，是「待处理的缺憾」，促请劳工处于下个夏天前「梳理好」，以国际通用的湿球黑球温度取代。
>
> 林赞纳「极端酷热」等属进步
>
> 林超英认为警告的指标和门槛「只是整件事的起点」，现时的降温措施只属指引，据工友反映，目前赶工文化下措施难有效执行，建议当局订为法定要求。香港建造业总工会亦指出，劳工处《预防工作时中暑指引》没有法律效力，目前改善未能全面回应前线工友面对的热伤害，促请当局立法落实执行。
>
> 李本滢：只属小修补
>
> 另一天文台前台长李本滢称，新机制仍沿用香港暑热指数，计算上黑球温度占比甚低，不适用于户外工作，劳工处的应用于科学上站不住脚；至于加入实测气温考虑，亦未能完全照顾到湿度、风力等因素，只属小修补，以回应出现极端高温时没更高级别警告的窘境。他说今年炎热天气未过，户外工作者保障不足，「只能自求多福」。
>
> 工业伤亡权益会相信今次改善系统，整体上能提升警告的敏感度，更易触发更高级别警告，以反映户外工作者面对的热压力，促请政府继续观察新机制下警告的实际发出情况，以及其与湿球黑球指数的相符程度，并于一年后检讨，研究需否将湿球黑球指数纳入机制。
>
> 工权会促改善暑热指引补偿
>
> 工权会亦建议当局改善现有指引，订明当黑色工作暑热警告生效时，高危户外工作须停工；其余级别则保障工人可按需要自主休息，雇主不得惩罚。该会表示，现行工伤保障机制未能全面涵盖暑热风险，促请当局全面检讨并改善中暑及相关热疾病的工伤补偿，包括研究将暑热相关疾病纳入职业病。
>
> 香港建造商会认为今次优化非单纯增加警告次数，而是透过更清晰的风险提示，业界可预早部署，按实际情况调整工作时段及工序。该会关注黑色警告生效时，户外及高热风险工序或需暂停，会影响工程进度和项目交付时间，期望工程合约的「恶劣天气条款」可涵盖因应工作暑热警告情况，为承建商提供合理工期延展及适当合约保障。
>
>
> 劳工处长许泽森（图）昨午公布「工作暑热警告」系统新措施，称决定今日起即实施改良，是因预料酷热天气或持续，希望改良系统及早保障工人。许泽森发言后即离场，未设传媒问答环节，现场记者追问，他亦未回应。劳工处副处长蒋志豪等人其后举行简报会回应传媒提问。
>
> 清洁工昨日在闹市街道工作。劳工处「工作暑热警告」推出逾3年，只发出过最低的黄色警告，早前连日高温亦未升级，劳工处与天文台随后商讨改善，劳工处昨公布于原有机制加入两个触发不同级别警告的新条件。

**Decision:** `Include`  
**Reason:** The article examines changes to Hong Kong's work heat warning system and measures to protect workers during extreme heat.

### Example 06 — Exclude

**Headline:** 首学术报告出炉 拆解中尼泥石流肇因

**Article (original Chinese):**

> 中国与尼泊尔边境发生山洪泥石流灾难3周后，首份分析肇事原因的学术报告指出，这场灾难是由气温上升、冰川变薄、永冻土融化及既有地质变脆弱等现象，相互作用引起的「复合型事件」。
>
> 8月26日中尼边境喜马拉雅山区发生大型冰体与岩石崩塌，引发山洪和泥石流灾难重创下游社区和基建。截至周三，共造成1446人死亡，最少6669人失踪；单是尼泊尔录得约1400人死亡、6150人失踪。
>
> 暖化影响 冰川变薄退缩
>
> 国际权威气候科研组织世界天气归因联盟（World Weather Attribution）周四（17日）发表分析报告，表示塌冰落石位置为「地质脆弱山坡」。该研究虽未能直接将全球暖化累积所致的「气候崩溃」归结为事故根本原因，惟气候变化确实破坏高山环境。该研究发现，事发地区整体气温已较工业化前升温约2℃，单以今年7、8月而言亦升了1.5℃。当地7 、8 月间曾录得史上最高温，肇事前几天较过去30年的平均气温高出5℃。
>
> 由于气温上升且高温持续时间变长，喜马拉雅山的零度线（freezing threshold）自1980年代，每10年上升了约100米，导致由永冻土层巩固的山坡结构不如以往稳定。长期暖化又使冰川自2000 年起，每年约以0.5 米的速度变薄而易裂，增加地质不稳，致崩塌位置失去具巩固作用的冰体。与之同时，去年10 月和11 月下大雪，令山体水量增加。此外， 2015 年该区曾发生7.8 级强震破坏了山体，尽管未确定此情况跟今趟灾难的关系。（BBC/卫报/法新社）
>
>
> 搜救队员周三从尼泊尔一处遭受洪水和泥石流袭击的水力发电站隧道，合力抬出一具罹难者遗体。

**Decision:** `Exclude`  
**Reason:** The article investigates a landslide and flood at the China–Nepal border, a specific extreme-weather-related disaster outside the study's geographic scope.

### Example 07 — Exclude

**Headline:** "桦加沙"下的符号美学

**Article (original Chinese):**

> 住在内港的二十年多里，我亲历了"黑格比"、"天鸽"、"山竹"等台风一次次侵袭澳门，目睹海水倒灌、街道成河的景象。随着近年政府对风灾宣传的加强和防灾预算的提前部署，今年商户们的防灾准备显得更为从容。当台风"桦加沙"来临前，旧区街头的橱窗上悄然贴满了米字形胶带——这既是实用的防灾手段，也如同一场无声的街头艺术展，更在无形中化作一道现代版的平安符。
>
> 米字形胶带是澳门商铺应对台风的传统智慧，既能分散风压、防止玻璃碎裂，也在无形中成为城市肌理的防护符号。当我透过镜头凝视这些交错的线条，它们彷佛不只是物理的防护网，更是一种心理上的安全阀。贴胶带的动作，犹如现代人对自然力量的仪式性回应，既表达敬畏，也隐含抵抗。
>
> 桑塔格在《论摄影》中指出，我们往往是先察觉到某种现象，才去拍摄它。台风前贴胶带这一行为，暗示着"现实是隐蔽的"，而镜头能揭开这种日常中的隐喻。传统灾难摄影常聚焦于洪水肆虐、市民挣扎、灾后疮痍等冲击性画面，但对常年经历台风的澳门而言，或许需要更细腻的视觉语言来表达我们与灾难共处的状态。
>
> 这种转向也体现在我过往的艺术实践中。例如在上一届"艺文荟澳"中，我与吴卫鸣、君士坦丁、邹志全等艺术家合作创作了"命运台风"。我们以大炮台附近被台风吹断的树干为基础，结合模仿台风形态的大型艺术装置和行为艺术视频短片，将自然的破坏力转化为对生命无常的思考。同样，米字形胶带在玻璃上形成的几何图案、雨滴沿胶带滑落的水痕、风灾后残留的胶印，皆可成为创作素材。这种视角不再单纯记录破坏，而是透过防灾的细节，折射人与自然之间持续的对话。
>
> 在创作上，我还尝试拓展多个方向：通过站在受灾的墙内与水位高度进行对照拍摄，或是黏贴黑胶带标示不同时期的水位线，以科学对比的手法呈现"水位与记忆"；将米字形胶带与澳门传统符号结合的"防风符"系列，探讨防灾行为中的文化心理；近距离拍摄胶带纹理的"胶带的几何学"；以及记录灾后残痕的"灾后痕迹学"。这些尝试都旨在将实用性的防护行为，提升为对人类生存状态的深刻反思。
>
> 走在台风将至的澳门街头，每一个贴满米字形胶带的橱窗，都是居民面对自然力量的创作宣言。当"桦加沙"逼近，澳门人不只是加固门窗，更是在无意识中参与一场集体艺术行为。那些横竖交错的胶带，是这座城市面对不可抗力时既坚韧又诗意的回应。透过镜头与其他艺术手法的探索，我们见证的不仅是台风的来临，更是一种在重复灾难中逐渐昇华的生存美学。
>
> 陈显耀
>
>
> 市政署
>
> 白马行华伦泰花店
>
> 关前后街

**Decision:** `Exclude`  
**Reason:** The essay mainly explores the visual symbolism and aesthetics of storm-preparation practices rather than substantively reporting typhoon impacts or responses.

### Example 08 — Exclude

**Headline:** 新规明确提出优化红树林湿地候鸟栖息地夜间照明布局与管控 深圳立法保护"海洋卫士"打造鸟类友好城市

**Article (original Chinese):**

> 深圳福田红树林湿地。 新华社资料图
>
> 今年年初，有网友建议在深圳湾公园增设路灯，公园管理机构出于保护候鸟的考虑婉拒了该建议，让深圳"为鸟熄灯"成为全网热点话题。9月1日，深圳市七届人大常委会第五十次会议通过《深圳经济特区红树林湿地保护若干规定》（以下简称《若干规定》）。《若干规定》的一大看点，是将深圳护鸟实践经验法治化，明确提出要优化红树林湿地候鸟栖息地及其周边区域夜间照明布局与管控，推动鸟类友好城市建设。
>
> 禁止捕鱼、捡拾鸟蛋
>
> 挖捕底栖生物
>
> 今年年初，有网友发帖反映，夜间在深圳湾公园散步时，发现部分路段照明较暗，希望增设路灯，让夜间环境更加明亮。考虑到增设高亮度灯具会破坏深圳湾区域的自然生态平衡，尤其会干扰候鸟越冬栖息和迁飞节律，深圳市公园管理中心婉拒了该建议，引发广泛关注，深圳"为鸟熄灯"也成为热点话题。
>
> 深圳拥有地处城市中心腹地的红树林湿地生态系统，是"山海连城绿美深圳"的一张独特生态名片。深圳红树林湿地还是"东亚—澳大利西亚"候鸟迁飞通道的重要节点和关键停歇地。《若干规定》将深圳护鸟实践经验固化为法条，明确林业主管部门应当会同有关部门加强候鸟保护，开展红树林湿地候鸟资源调查、监测和评估，优化红树林湿地候鸟栖息地及其周边区域夜间照明布局与管控，推动鸟类友好城市建设。
>
> 据悉，红树林湿地周边的景观照明、道路灯光等易干扰候鸟的生物钟并影响栖息环境。本次立法将强化候鸟保护，为候鸟营造安全、宁静的栖息环境。
>
> 《若干规定》还要求，在红树林湿地及其周边区域施工、使用无人驾驶航空器以及进行其他人为活动的，相关单位或者个人应当采取有效措施，防止对候鸟栖息、迁徙造成干扰。在红树林湿地以及有红树林分布的其他湿地，禁止捕鱼、挖捕底栖生物、捡拾鸟蛋、破坏鸟巢等危及红树林和水鸟生存繁衍的活动。
>
> 对红树林湿地保护对象
>
> 作出清晰界定
>
> 红树林被称为"海洋卫士"和"消浪先锋"。红树林湿地在抵御风暴潮、净化水质、维护生物多样性、增强气候韧性和固碳储碳等方面发挥重要作用。
>
> 值得关注的是，《若干规定》对红树林湿地保护对象作出清晰界定，明确对红树林湿地实行全面保护。
>
> 《若干规定》将红树植物群落、滩涂、潮沟、浅水水域及在红树林湿地栖息、觅食的各种野生动物纳入保护对象范围。明确禁止投放、种植危害红树林湿地的物种，加强红树林湿地有害生物防治和外来物种管控，维护红树林湿地原生生态系统稳定与生物多样性。同时，禁止占用红树林湿地。擅自使用、占用湿地并造成损害的，由责任人承担修复责任；对于因历史原因、公共利益、重大自然灾害造成湿地受损，或是修复责任主体灭失的情况，则明确由区政府组织开展生态修复。
>
> 采写：南都记者 王睦广

**Decision:** `Exclude`  
**Reason:** The article primarily covers Shenzhen's mangrove and bird-habitat conservation legislation; extreme weather is not a substantive focus.

### Example 09 — Exclude

**Headline:** 湾仔海滨开轻食档 青年叹望天打卦 大雨下全日仅一客 盼办恒常活动聚人

**Article (original Chinese):**

> 毗邻湾仔码头近年开放一幅3000 平方呎海滨草地，设座椅和饮品零售机，空旷但配套不多。19岁的Wing 、Thomas及阿和今年7月进驻经营美食车，为游人炮制冻饮和小食，成为这公共空间及政府海滨轻食计划的「开荒牛」。开档近3个月最大挑战是天气，Thomas忆述上月有日下大雨，全日只得一个客人，「大部分时间坐喺度无嘢做，感到很意外」，亦曾遭台风吹毁设备。他们正部署应对，如推雨后优惠吸客。 明报记者 廖俊升
>
> 生意额因活动和天气而浮动， Thomas 说平均每日赚约800元，有活动可达1500 元，举例他们为7月童军活动炮制50份餐点，连同其他客，全日共赚约1800元。3人有感海滨摊档不易做，恒常活动或成关键，盼能在草地设排球网，让不同机构办活动吸人流。
>
> 日均赚800元 有活动可达1500
>
> 政府近年力推海滨发展，去年提出在4区海滨设轻食摊，去年底率先向游乐场协会批出湾仔「海滨休闲站」两个摊档。本身是中学死党的阿和、Thomas 和 Wing 在游协社工鼓励下，今年7月进场开设名为「Minute.Co」的轻食美食车，为挑战创业储经验。
>
> 热爱烹饪的阿Wing 是团队的厨艺担当， Thomas 与阿和则包办财政、订货、联络和推广等后勤工作， 3 人兼顾学业和工作，逢周五六日轮流当值。他们最初常为餐单争论，阿Wing重视食材品质， Thomas 和阿和关注成本控制，经社工引导，3人讨论后总能平衡意见，甚至更了解对方，成为宝贵经验。
>
> 台风曾毁设备 拟推雨后优惠
>
> 3 人认为湾仔海滨位置良好，不少游客从尖沙嘴搭小轮到湾仔，下船后会喝杯冻梳打消暑，周末在草地休憩的外佣则会光顾雪糕和冰粒。美食车有电力供应，亦设厨房硬件，减少营运障碍。不过，天气变幻是户外摊的最大挑战，上周日（20日）下午2时气温高达33℃，据记者观察，遮荫座位坐满外佣，多张无盖座椅烈日下空无一人，鲜有游人经过，一小时仅一人光顾饮料。
>
> 盼善用草地 争设排球网
>
>  Thomas 表示，炎热之外，连场风雨打击亦大，帐幕杆遭台风吹断，又曾因下雨全日得一人光顾，营业额只得双位数，「天气非常棘手，因不能预测，落雨啲人通常即刻散晒！变相那天生意额很小，大部分时间坐喺度无嘢做，感到很意外」。阿和自言经验不足，「天气好睇运气，香港特别不稳定」，美食车不像可避雨的梗铺，他们计划推雨后优惠，于码头摆宣传品。
>
> 3 人看着对出的空旷无人草地，谈到这公共空间的想像，阿和说与游乐场协会讨论后，下月现场将举办不同街头音乐表演活动，盼吸引人流。
>
>  Wing 则说，近年流行排球，他们也因排球相熟，刚巧香港缺场地，盼争取在草地设排球网，他们每日拉网，冀能带旺人流和推广排球，亦免浪费空间，「与其加其他场地和配套，不如运用好现有场地做不同活动」。
>
>
> 19岁的Wing（左起）、阿和跟Thomas今年7月起在湾仔海滨休闲站开美食车。他们说经营户外轻食饮品摊最大挑战是天气，炎热与天雨皆打击生意，盼对出草地设排球网，好天时多办活动带旺海滨人流。 （钟林枝摄）

**Decision:** `Exclude`  
**Reason:** The article centers on young entrepreneurs' food-stall operations; rain, heat, and typhoon damage are discussed as business challenges rather than the main subject.

### Example 10 — Exclude

**Headline:** 明晚至周六初时料挂一号波 周日或打风低地水浸

**Article (original Chinese):**

> 【本报消息】气象局预测，位于菲律宾以东的低压区已发展成热带气旋，明晚至周六初时进入本澳八百公里范围，届时当局将发出一号风球。
>
> 有强风大骤雨
>
> 按现时预测路径，该热带气旋大致趋向广东西岸至海南岛一带，周日日间最接近本澳，风势会显著增强，有频密大骤雨。
>
> 同时，由于周日早上正值天文大潮，视乎该热带气旋路径及强度变化，不排除部分低洼地区可能受风暴潮影响。当局将密切监测热带气旋的最新动态，居民宜留意最新天气资讯，适时做好预防措施。
>
>
> 气象局料有热带气旋趋近本澳

**Decision:** `Exclude`  
**Reason:** The article is primarily a brief weather forecast describing a possible incoming tropical cyclone, with limited substantive reporting beyond anticipated conditions and routine precautions.

### Example 11 — Exclude

**Headline:** 脱下戎装换警服，巡特警先锋吴绍宗： 他与时间竞速 台风险境中救援生命

**Article (original Chinese):**

> "强影"行动期间，巡特警大队深入辖区人流密集的商超区域，实施驻点巡防，切实提升见警率与震慑力。
>
> 台风"桦加沙"期间，台山市公安局巡特警大队风雨护航，紧急护送临产孕妇平安就医。
>
> 吴绍宗
>
> 台山市公安局巡警特警大队四级警长、警务技能专职教官。早年于人民武装警察部队服役八年，2015年转业参加公安工作。从军营到警营，脱下军装换上警服，他长期扎根巡特警一线，常年冲锋在抢险救灾、应急处突最前沿，先后处置各类急难险重警情，在一次次直面风险的实战当中积累大量一线处置经验，先后荣获个人二等功、三等功，获评江门市优秀共产党员，以实干担当践行公安民警对党忠诚、服务人民的使命担当。
>
> 狂风卷着树枝碎石迎面扑来，山崖边上，吴绍宗与同事顶着暴雨争分夺秒锯开挡路的大树。车内，临产的孕妇阵痛不断，随时都有生产的可能，每多耽搁一秒，母子二人便多一分危险……这是去年台风"桦加沙"侵袭台山时发生的一场与狂风竞速的生命救援，也是台山市公安局巡警特警大队吴绍宗十余载从警生涯的一个缩影。
>
> 从军营练兵场，到台山公安第一线，他既是危难时刻挺身而出的一线特警战斗员，为战友打磨安全装备的实干者，也是倾囊相授的实战教官，以一身担当守护侨乡群众平安。
>
> 风雨逆行"下车清障！"台风里抢通生命通道
>
> 时间回到2025年9月24日，超强台风"桦加沙"正面影响台山，辖区阵风最高达17级，狂风裹挟暴雨席卷城乡。刚刚值完通宵班的吴绍宗与队员驻守应急指挥中心待命。
>
> 当天上午9时56分，120急救中心接到求救：端芬镇隆文村一名孕妇突发临产征兆，见红破水，情况危急。然而，隆文村地处深山，往返市区医院全程50多公里环山险路，倒伏树木、落石阻断通路，救护车无法抵达，家属自行撤离也未能成功。接到调度指令后，吴绍宗立刻带队驾驶特警车辆，搭载产科医护人员奔赴山村。
>
> 进山沿途满目狼藉，大量树木、电线杆被狂风折断横在路面，山坡碎石持续滚落。行至一处山路弯道，一声沉闷巨响轰然响起，不知是高空落石还是被狂风卷飞的树干狠狠砸在车身上，重达8吨的装甲车剧烈震颤。"如果是普通民用车辆，这一下足以造成严重损毁。"吴绍宗事后回忆。
>
> 历经1小时20分钟的艰难跋涉，队伍抵达产妇家中，医护人员立刻对孕妇开展监护。然而，更大的考验发生在返程途中，此时恰逢台风登陆，风力进一步加强。山顶风口处被一棵倒树彻底封堵，车辆无法通行。车外，左侧是200多米深的山崖，右侧是泥土松动的山坡，不时有碎石、土块哗哗往下滑落；车内，孕妇宫缩不断，脸色苍白，随时都有可能生产。吴绍宗果断下达指令，"下车清障！"
>
> 吴绍宗一边安排人员警戒山体与上空风险，一边与其余队员做好防护，手持电锯争分夺秒清理障碍。狂风呼啸，暴雨夹着断枝、树叶扑面而来，每一秒都暗藏险情，而此时的紧急也容不得他们犹豫，仅用5分钟便打通受阻路段。14时22分，孕妇顺利被送达医院，半小时后，一名健康的男婴平安降生。任务结束，吴绍宗和队员没有休息，马不停蹄继续投入台风抢险工作。
>
> 戎装换警服 与时间赛跑，山林搜捕肇事伤人者
>
> 八年军旅生涯，锻造了吴绍宗坚毅果敢的行事风格。在他看来，部队与特警虽同样讲究训练、讲究冲锋，但岗位内核有着明显区别：军营讲究"养兵千日，用兵一时"，而公安特警是时时用警，大量工作要直面群众，既要处置险情，也要学会做好群众工作。
>
> 回忆刚入警时，辖区发生一起肇事伤人案件，涉案人员逃入深山。山林草木繁茂，视野受限，嫌疑人潜藏在暗处，未知的危险笼罩整片山林。吴绍宗跟随队伍开展地毯式搜捕，在崇山之间持续摸排近3个小时。山林搜捕耗费巨大体力，精神也要时刻保持高度紧绷，所有人都在和时间赛跑，嫌疑人一日没有归案，周边村民就多一分安全隐患。直到成功将嫌疑人抓获控制，悬在大家心头的石头才终于落地。这场漫长的搜山行动，也让他真切体会到，特警的每一次出动，背后牵着的是一方百姓的安宁。
>
> 还有一起疯牛伤人的警情。事发乡间，一头受外界刺激的耕牛彻底失控，在村庄田野间横冲直撞，已经有村民被顶伤。先期到场的民警试过迂回驱赶、设置障碍物阻隔，然而几番尝试全部失败，根本无法近身处置，现场气氛高度紧张。吴绍宗带队赶到后，快速勘察周边地形，并带着装备悄悄抢占高位点位。此时，疯牛依旧来回躁动，时跑时停。突然，吴绍宗找准转瞬即逝的有利时机，果断将疯牛击毙。危机消散，惊魂未定的围观群众爆发出掌声与欢呼。吴绍宗说，训练场千百次重复的射击、战术演练，所有备勤与苦练让自己有能力挡在群众身前，化解迫在眉睫的危机。
>
> 实战研教 改良喷射装备拿到国家实用新型专利
>
> 在经历一次次处置对抗性警情后，吴绍宗深切体会到一线民警面临的现实风险。尤其是处置冲突警情时，原有催泪喷射器有效射程仅有一两米，民警必须近距离抵近才能发挥作用，咫尺之间极易遭到攻击受伤。
>
> 能不能拉开安全处置距离，让战友不必直面近身危险？这个来自实战的疑问，在吴绍宗心里挥之不去。并非工科出身的他，没有专业研发条件，只能挤用休息时间开展钻研。罐体压力、喷嘴规格、雾化效果，每一项参数都要反复调试，历经两年多反复试验迭代，改良后的喷射装备终于成型，有效喷射距离提升至5米，成功拿到国家实用新型专利。对吴绍宗来说，专利不是光环，而是守护战友的一份心意。"搞研发不为评奖，只希望一线出警的同事多一层安全保障。"目前该装备已在台山公安小范围实战试用。
>
> 与此同时，身为大队专职警务技能教官，吴绍宗更把多年沉淀的实战经验倾囊传授给年轻民警。他不搞花架子，拒绝走过场式教学，坚持围绕思想、业务、实战、作风四个维度开展全方位带教。训练场之上，他结合自己亲历的各类处突、救援案例，拆解险情处置要点，重点强调风险预判、自我防护，告诫新人冲锋之前先要学会保护自己。在他眼中，台上是师徒，台下是并肩冲锋的战友。实战练兵不能只练动作招式，更要锤炼面对危急时刻的心理素质与底线思维。截至目前，他已累计开展专项授课80余场，培训民辅警7600余人次，带动队伍形成比学赶超的练兵氛围，把从战火险情里摸出来的经验，变成整个巡特警队伍的实战能力。
>
> 从军营到警营，改变的是身上的装束，不变的是挺身而出的担当。无论是台风之中与狂风竞速的生命救援，危难现场直面凶险的应急处置，还是立足实战钻研装备、站上训练场传道授业，吴绍宗始终扎根巡特警一线。对他而言，警察的价值，不只在于危难时刻逆行冲锋，更在于把每一次实战收获转化为守护力量。侨乡台山山海交错，警灯闪烁处，吴绍宗和战友们依旧随时待命，闻令即动，逆行向前，以担当守护一方烟火安宁。
>
> 采写：南都记者 罗忠明 通讯员台公宣

**Decision:** `Exclude`  
**Reason:** The article is primarily a professional profile of a police officer; typhoon rescue serves as one episode illustrating his career rather than the central subject.

### Example 12 — Exclude

**Headline:** [Headline not provided in source excerpt — nationwide cold-wave forecast]

**Article (original Chinese):**

> 据新华社、央视新闻网消息：中央气象台十二日十时发布暴雪蓝色预警，预计十二日十四时至十三日十四时，山西西部和北部、山东西南部、河南中东部和南部、安徽北部、江苏西北部等地部分地区有大雪。其中，山西西部、河南中部等地局地有暴雪。
>
> 局地降温逾12℃
>
> 十日开始，寒潮东移南下影响中国，新疆北部率先出现剧烈降温，部分地区降幅超十四摄氏度。昨天，新疆、甘肃西部、东北地区中南部、山东中东部等地气温下降六至十摄氏度，局地降温十二摄氏度以上。
>
> 十二日早晨，寒潮前沿抵达甘肃一带，十二日、十三日两天寒潮还将影响中国大部地区。预计中东部日平均或最低气温普遍下降六至十摄氏度，青海东部、黄淮南部、江淮西部、江南北部以及广东北部等地部分地区下降十至十二摄氏度，局地降温可达十二至十四摄氏度。
>
> 多地气温创新低
>
> 十二日起三天，南北方将陆续迎来本次降温过程的气温低点，长江中下游及其以北多地气温将刷新下半年来的新低。最高气温的十摄氏度线将退至湖北、安徽南部一带，二十摄氏度线退至华南沿海。
>
> 省会、首府、直辖市中，太原、北京、天津、兰州、济南最高气温将在十二日、十三日降至冰点或以下，十三日和十四日，上海、杭州最高气温也将降至个位数。
>
> 冷空气今影响粤
>
> 十二日夜间起一股中等偏强冷空气南下，快速南压影响广东，十三日凌晨率先影响粤北，下午达到南部沿海。
>
> 除了最高气温创新低外，多地早晨的寒意也将更加明显。十四日早晨，最低温度○摄氏度线将南压至浙江南部、江西北部、湖北南部一带。
>
> 兰州、北京最低气温将跌至负十摄氏度或以下，南京、贵阳、成都最低气温也有可能降至○摄氏度或以下。
>
> 好在此次寒潮影响时间不长，十三日夜间影响基本收尾。十四日之后，冷空气势力明显减弱，全国大部气温迅速回升，将陆续转为较常年同期偏高。

**Decision:** `Exclude`  
**Reason:** The article primarily forecasts snowfall and temperature changes across China, including Guangdong, without substantively reporting extreme weather impacts or response measures.

### Example 13 — Include

**Headline:** 热死人

**Article (original Chinese):**

> 人类历史大部分时间都在防严寒，如何防炎热则较次，因为寒冷会令农耕失收，随之而来的是饥荒、死亡，人类于是发展出火炉、火炕（中国北方民众冬天上炕取暖），建筑及室内设备都以御寒为主。至于防热，则倾向「从简」，要冷却就主要靠地下室。
>
> 古代夏季当然有炎热日子，但只是大自然春夏秋冬四季的分别。好像在欧洲，夏天虽稍为炎热，惟太阳落山后就回复凉意。因人为造成而开始出现暖化效应和酷热天气，据《自然》期刊的研究发现，是在约190 年前北半球大陆和海洋因为工业时代的化石燃料排放所致，令温室气体增加而开始暖化。
>
> 纵使右翼政客不断否认气候暖化，认为是伪命题，但今年欧洲夏天又再出现破纪录极端高温。根据欧盟「哥白尼气候变迁服务」（Copernicus Climate Change Service）数据，西欧今年6月是有纪录以来最热的6月，平均气温比1991至2020年的基准高出摄氏3 度。法国、英国、德国等都打破历史高温纪录，部分地区气温更突破44度。
>
> 香港亦如是，8月9日天文台录得最高36.9度，打破1884年有纪录以来的历史最高温纪录。北区如上水，更录得39.8度的极端高温！
>
> 气候变化或掀大灾难 绝非杞人忧天
>
> 据科学家研究，温室气体增加导致暖化现象，最早于1830年出现在热带海洋和北极，距今近200年；而气候暖化导致的极高温天气，则是在近20年开始变得明显。2016年香港天文台全年录得多达38日酷热天气，创下当时最高纪录；该年全年又录得36天热夜（最低气温达摄氏28度或以上），属有纪录以来第二高。随后日子，最高温度纪录不断创新高，酷热现象没有纾缓。没有最热，只有更热，今年高温纪录相信很快又会被打破！
>
> 气候变化加剧温度上升，影响湿度和风向，会导致体感温度进一步上升。中文大学地理与资源管理学系陈永勤教授和浸会大学李剑锋博士率领的研究团队，研究过去数十年气候变化如何改变体感温度。团队发现，2005年前，地球每10年的平均体感温度升幅，较实际温度增幅快0.04 度，因为实际温度上升时，湿度也随之增加；若不减少碳排放，体感温度上升更会每10 年快0.17 度。以实际温度32 度、相对湿度80% 为例，市民体感温度可达摄氏43度！研究指全球暖化影响人类的热舒适度，跟暑热相关的疾病发病率和死亡率将随之上升，人类健康和劳动生产力将首当其冲（参考2018年2月《中大通讯》文章〈燃眉一刻〉）。
>
> 美国记者Jeff Goodell 于2023 年出版探讨热浪「杀人」的书——The Heat Will Kill You First ，讲述极高温环境带来的致命威胁，很多人在户外时会「不知不觉」间被高温热死，2003年巴黎在一个月内就有1.5万人因酷热丧生。此外，热浪也会造成粮食危机、全球疫情，甚至不公义的种族隔离。而欧洲大城市如伦敦、巴黎等，都因为过去未尝过极高温气候，建筑和城市规划都无考虑极端高温带来的危机。
>
> 暑热天气不断恶化，酷热难当，热浪是否会令人类难以生存，出现科学界提出的所谓「气候终局」（climate endgame）？极端高温不再只是体感不适，而是透过连串灾难如大规模饥荒、水资源枯竭、致命传染病等，触发全球体系瓦解，大部分人无法生存！不少文明古国覆灭，都是因为气候变化所致。有史为鉴，对气候变化可能带来大灾难，绝非杞人忧天。
>
> 新加坡两招应对
>
> 联合国曾刊出报告《气候变化的原因和影响》，指2011 至2020 年是有史以来最暖的10 年，而自1980年代以来，每10年都比前一个10年更温暖；于2010 至2019 年间，平均每年约有2310 万人因天气相关事件而流离失所，许多人也因此更易陷入贫困。全球大多数难民，其实都是来自最脆弱且没有做好适应气候变化影响的国家。
>
> 应对极端气候和高温，不少国家都在努力尝试不同方法。新加坡有两大措施，一是加强骑楼（covered walkway）功能。新加坡市区重建局在都市规划上，要求于中央商业区、商住混合区、公共交通站方圆400 公尺，如果有「骑楼底」，其深度要达3公尺；若是在方圆200公尺内，骑楼底深度要达3.6公尺，以确保良好的遮太阳效果。
>
> 其次，是在人行道上增设遮蔽通道，连接公共运输系统和公共建筑。这种可遮太阳又可挡雨的有盖行人道，香港早已有之，而且本港这些行人道网络覆盖面广，增加了民众在室外行走时的舒适度。可以说，酷热天气正在令城市设计转变为要更凉快、更抗热。台湾媒体称这些设计具「温度正义」，意指在酷热天气下这些有盖行人道可以消弭升温造成的「不公平」（见「未来城市」文章〈高温特报又来！捷运400 公尺内保证晒不到太阳，新加坡怎么做？〉，2024年8月6日）。
>
> 本港临时避暑中心 不足应付基层市民需求
>
> 事实上极端高温确会衍生社会不公问题，例如低收入户、无家可归者等弱势群体，于高温环境下生活会更艰难、更易死于热浪。现在西方国家开始强调「冷却权」（access to cooling）是基本人权，政府必须主动建立社区避暑中心帮助弱势社群得到「冷却权」，免受酷热煎熬。
>
> 香港在酷热天气警告生效时，会全日24小时开放19个社区会堂和社区中心，供临时避暑之用。对居住环境较差的基层市民来说，这是最直接受惠的帮助。不过有关注团体向政府提交建议书，认为应「提升社区气候应变能力、改善现时临时避暑中心」。建议书指避暑中心「因地理位置、个人财产安全和卫生、资讯不清晰等」各种原因未被善用，而随着酷热日子愈来愈长，现有避暑设施将不足应付未来需求；政府应做长远规划，增设降温设备及公共空间（社区气候应变关注组〈提升社区气候应变能力〉，2022年8月29日）。
>
> 过去政府的临时庇护中心，都是以应付突发自然灾害为主，属临时性质，为市民提供暂时栖身地。惟酷热天气持续时间长，香港从5月开始转热一直至8 、9 月，而且每年都有酷热季节，政府提供的临时避暑中心已应付不了当前酷热天气下基层市民需求。从过去应付短期的风灾、雨灾，到现在要处理长达几个月的「热灾」，政府的规划和设施是否足以应付？
>
> 绿色建筑是城市应对酷热天气的另一主要政策。其防热功能主要透过外壳隔热、节能空调、室内热舒适设施等，限制外墙与窗户的热负荷，计算空调与照明耗能，规范室内温度和湿度及辐射的热调控，确保使用者在各个季节可享有稳定舒适环境。
>
> 香港绿色建筑议会推行的「绿建环评」获广泛应用，但主要应用于新建筑；占整体大多数的旧楼，在提升能源效益和抗热能力方面却进展缓慢，大部分建筑物仍是高耗能、抗热力不足，酷热天气下唯一方法就是在室内加大空调「力度」降温。结果是商业和住宅电费开支都会上升，大部分人都要为酷热天气「付出代价」，且代价将愈来愈大。
>
> 西方国家宁增军费 却不谋投入改善环境
>
> 由于应付全球暖化的《巴黎气候协议》一再受阻，地球温度持续上升的趋势似乎难以逆转，气候变化造成的破坏也日益明显，但大部分国家对此却束手无策！欧洲受热浪折磨年复一年，可能很快就到面对生态和环境危机的地步。于生死存亡关头，包括23个欧盟国家在内的北约，去年决定进一步加大军费投入，同意于2035年之前将国防支出翻倍，从经济产值占比2%（约3810亿欧元），调高至5%。宁可提高国防预算开支，而不谋增加资源改善环境生态为欧洲「降温」，为人类生存谋一条生路。如此执迷不悟，实在令人忧心、伤心。
>
> 陈景祥资深传媒人
>
>
> 本港近日出现极端酷热天气，有孩童于公园的喷泉嬉水降温。8 月10 日上水录得摄氏39.3 度，是1980年代设自动气象站以来香港第二最高温，仅次于8月9日的39.8度。

**Decision:** `Include`  
**Reason:** The article substantively examines extreme heat trends and their health and social impacts, alongside cooling and urban adaptation measures, with detailed discussion of Hong Kong.
Return one decision and one short English reason. Do not reclassify demonstration examples.


---

## ARTICLE INPUT TEMPLATE — fill once per article

The following is the input message structure used in the pilot API script. Replace placeholders with the article's authentic source text; do not translate, summarize, omit, or insert an existing screening label.

```text
Headline: {ORIGINAL_CHINESE_HEADLINE}

Full_Text:
{ORIGINAL_CHINESE_FULL_TEXT}
```

## OUTPUT CONTRACT — API implementation

The original pilot API script requested structured JSON with the following shape; this schema is enforced by the API call, not by the prose instruction above.

```json
{
  "decision": "Include",
  "reason": "One short English sentence explaining the main criterion."
}
```

`decision` must be `Include` or `Exclude`; `reason` must be a string. No third decision class is permitted. Optional review flags, if used in the full-sample interface workflow, are external annotations recorded separately and must not be mistaken for an original API schema field.

## Research implementation record — complete for each batch

- Date of screening; interface/API access method; model name as actually shown or returned
- Criteria version `2.3`, this revised prompt version `1.1`, and the unchanged 13 attached examples
- Number and identifiers of records; raw input file hash or version; article order and batch size
- Original prediction and reason; programmatic E1 exclusions; any technical errors
- Later human review and changed final decision in **separate** fields, never overwriting the original prediction

**Source-text limitation:** Example 12 (national cold-wave forecast) contains a placeholder rather than an authenticated original headline. Keep that status explicit unless the authentic headline is recovered; do not invent one. No pilot accuracy claim is implied by this prompt document.
