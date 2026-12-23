"""Content coding, prompt v1 (codebook v4) vs prompt v2 (codebook v5): agreement with Coder_A.

    python runs/content_coding/run_230/analysis/compare_v1_v2/compare_v1_v2.py

Coder_A coded with the v4 categories, so v4 codes (human and v1) and v5 codes (v2) are first
mapped to a shared set of categories (see to_shared). Everything reported here is on that set:

    weather_event    Flooding (v4 only) dropped
    issue_frame      Public safety merged into Public health; Scientific = Scientific Explanation
    news_sources     Public Institutions (v4 only) dropped; articles where the human used it are
                     left out for this variable
    affected_groups  Tourists and Business owners (v5 only) merged into Other;
                     No specific group identified = Not mentioned
    impact_domains   Economic = Business; Social = Social life
    news_tone        Neutral and Mixed (v5) merged into Neutral / Mixed

Writes:
    ../reliability_v2/     reliability report of v2: Coder_A (mapped as above) and the three v2 runs
    compare_v1_v2.csv      per model x variable: alpha of v1 and v2 with the human, paired difference
    compare_v1_v2_llm.csv  alpha among the three models, v1 and v2
../reliability_v1/ is the report of v1 on the original v4 categories (`run.py reliability`), so its
values differ slightly from the v1 values here for the variables that are mapped.
"""

from __future__ import annotations

import datetime as dt
import sys
from pathlib import Path

import numpy as np
import pandas as pd

HERE = Path(__file__).resolve().parent
RUN = HERE.parents[1]                              # runs/content_coding/run_230/
sys.path.insert(0, str(HERE.parents[4]))

from codes import metrics as M                                      # noqa: E402
from codes.data import load_articles, load_coding                   # noqa: E402
from codes.plots import plot_reliability                            # noqa: E402
from codes.reliability import compare, verdict, write_report        # noqa: E402
from codes.task import Category, load_config, load_task             # noqa: E402

MODELS = {"luna": "gpt6_luna", "terra": "gpt6_1_terra", "sol": "gpt6_1_sol"}
HUMAN = "Coder_A"


def shared_task():
    """Prompt v2's task with the categories that both codebooks can express."""
    t = load_task(str(RUN / "prompts" / "v2"))
    ag, tone = t.var("affected_groups"), t.var("news_tone")
    ag.categories = [c for c in ag.categories if c.label not in ("Tourists", "Business owners")]
    tone.categories = [Category("Negative"), Category("Neutral / Mixed"), Category("Positive")]
    return t


def to_shared(df: pd.DataFrame, codebook: str) -> pd.DataFrame:
    df = df.copy()

    def merge(var: str, into: str, *parts: str) -> None:
        df[f"{var}__{into}"] = df[[f"{var}__{p}" for p in parts]].max(axis=1)      # NaN only if all are NaN

    if codebook == "v4":
        merge("issue_frame", "Public health", "Public health", "Public safety")
        merge("issue_frame", "Scientific Explanation", "Scientific")
        merge("affected_groups", "Not mentioned", "No specific group identified")
        merge("impact_domains", "Business", "Economic")
        merge("impact_domains", "Social life", "Social")
    else:
        merge("affected_groups", "Other", "Other", "Tourists", "Business owners")
        df["news_tone"] = df["news_tone"].replace({"Neutral": "Neutral / Mixed", "Mixed": "Neutral / Mixed"})
    return df


def alpha(v, a: pd.DataFrame, b: pd.DataFrame, idx=None) -> float:
    a, b = (a, b) if idx is None else (a.iloc[idx], b.iloc[idx])
    if v.type == "multi":
        return M.kripp_pair(a[v.columns].to_numpy(float).ravel(), b[v.columns].to_numpy(float).ravel(), "nominal")
    return M.kripp_pair(a[v.id].to_numpy(), b[v.id].to_numpy(), v.level if v.type == "count" else "nominal")


def main() -> None:
    cfg = load_config()["reliability"]
    th = {k: cfg[k] for k in ("acceptable", "tentative")}
    n_boot, seed = cfg["bootstrap"], cfg["seed"]
    t4, t5, shared = load_task(str(RUN / "prompts" / "v1")), load_task(str(RUN / "prompts" / "v2")), shared_task()

    problems: list[str] = []

    def load(task, path, codebook):
        df, p = load_coding(task, path)
        problems.extend(p)
        return to_shared(df, codebook)

    human = load(t4, RUN / "samples" / "human_Coder_A.csv", "v4")
    pi = human["news_sources__Public Institutions"] == 1
    human.loc[pi, shared.var("news_sources").columns] = np.nan
    print(f"news_sources: {int(pi.sum())} article(s) left out (human used Public Institutions)")
    v1 = {m: load(t4, RUN / "prompts" / "v1" / d / "coded.csv", "v4") for m, d in MODELS.items()}
    v2 = {m: load(t5, RUN / "prompts" / "v2" / d / "coded.csv", "v5") for m, d in MODELS.items()}

    # 1. full report for v2
    coders = {HUMAN: human, **v2}
    res = compare(shared, coders, reference=HUMAN, articles=load_articles(t5), n_boot=n_boot, seed=seed, thresholds=th)
    out = HERE.parent / "reliability_v2"
    write_report(res, out, {"generated": dt.datetime.now().isoformat(timespec="seconds"),
                            "task": f"{t5.slug} (human codes mapped from codebook v4)", "coders": ", ".join(coders),
                            "reference": HUMAN, "thresholds": str(th), "n_boot": n_boot}, problems)
    plot_reliability(shared, out, th, title="run_230, prompt v2")

    # 2. v1 vs v2 with the human, on identical articles
    rows = []
    for v in shared.coded_variables:
        for m in MODELS:
            ids = human.index
            for d in (human, v1[m], v2[m]):
                ids = ids.intersection(d.index[d[v.columns].notna().any(axis=1)])
            h, a, b = human.loc[ids], v1[m].loc[ids], v2[m].loc[ids]
            a1, a2 = alpha(v, h, a), alpha(v, h, b)
            rng = np.random.default_rng(seed)
            draws = [rng.integers(0, len(ids), len(ids)) for _ in range(n_boot)]
            diff = np.array([alpha(v, h, b, i) - alpha(v, h, a, i) for i in draws], dtype=float)
            lo, hi = np.nanpercentile(diff, [2.5, 97.5])
            rows.append({"variable": v.id, "type": v.type, "model": m, "n": len(ids), "alpha_v1": a1, "alpha_v2": a2,
                         "delta": a2 - a1, "delta_ci_low": lo, "delta_ci_high": hi,
                         "verdict_v1": verdict(a1, th), "verdict_v2": verdict(a2, th)})
    cmp_ = pd.DataFrame(rows)
    cmp_.to_csv(HERE / "compare_v1_v2.csv", index=False, encoding="utf-8-sig", float_format="%.4f")

    # 3. agreement among the three models
    rows = []
    for v in shared.coded_variables:
        r = {"variable": v.id}
        for name, runs in (("v1", v1), ("v2", v2)):
            ids = sorted(set.intersection(*[set(d.index) for d in runs.values()]))
            if v.type == "multi":
                data = [d.loc[ids, v.columns].to_numpy(float).ravel() for d in runs.values()]
            else:
                data = [d.loc[ids, v.id].values for d in runs.values()]
            r[f"alpha_{name}"] = M.krippendorff_alpha(data, v.level if v.type == "count" else "nominal")
        rows.append(r)
    llm = pd.DataFrame(rows)
    llm.to_csv(HERE / "compare_v1_v2_llm.csv", index=False, encoding="utf-8-sig", float_format="%.4f")

    with pd.option_context("display.width", 200, "display.max_rows", 200, "display.float_format", "{:.3f}".format):
        print(cmp_.to_string(index=False))
        print("\nAmong the three models\n" + llm.to_string(index=False))
    for p in problems:
        print("[input]", p)


if __name__ == "__main__":
    main()
