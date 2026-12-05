"""Exam 3: the within-person test on LifeSnaps.

71 people wore a Fitbit Sense for months and answered mood check-ins. NHANES (Exam 2)
compared people with each other. This exam asks what happens inside one person over time.

  A. How much of each stream is "who you are" and how much is "how today went"?
     How many days until a personal baseline is known?
  B. How many independent directions do the day-to-day changes move in?
  C. Can tonight's body state be predicted from last night and today's actions?
     Shared model, personal model, or both?
  D. A new person joins. How does error fall as their days accumulate?
  E. Within a person, can cheap streams stand in for expensive ones?
  F. Does the watch know how the person says they feel?
  G. Checks: shuffled actions, personal slopes, and whether a response to load is a stable trait.

Usage:  python3 -I exam3_lifesnaps.py /path/to/rais_anonymized results.json
"""
import json
import sys
import warnings

import numpy as np
import pandas as pd
from sklearn.linear_model import LogisticRegression, RidgeCV
from sklearn.metrics import roc_auc_score
from sklearn.model_selection import GroupKFold
from sklearn.pipeline import make_pipeline
from sklearn.preprocessing import StandardScaler

warnings.filterwarnings("ignore")

NIGHT_HEART = ["nremhr", "rmssd", "full_sleep_breathing_rate"]
NIGHT_TEMP = ["nightly_temperature"]
SLEEP = ["minutesAsleep", "sleep_efficiency", "sleep_deep_ratio", "sleep_rem_ratio"]
DAY_HEART = ["resting_hr", "bpm", "calories"]
MOTION = ["steps", "very_active_minutes", "moderately_active_minutes",
          "lightly_active_minutes", "sedentary_minutes"]
MOOD = ["ALERT", "HAPPY", "NEUTRAL", "RESTED/RELAXED", "SAD", "TENSE/ANXIOUS", "TIRED"]
STATE = NIGHT_HEART + NIGHT_TEMP + SLEEP + ["resting_hr"]
ACTIONS = MOTION + ["day_bpm", "calories"]     # day_bpm: mean heart rate 09:00-21:00 only
STREAMS = NIGHT_HEART + NIGHT_TEMP + SLEEP + DAY_HEART + MOTION
TARGETS = ["nremhr", "rmssd", "full_sleep_breathing_rate", "nightly_temperature",
           "minutesAsleep", "resting_hr"]
ALPHAS = np.logspace(-1, 4, 16)


def load(root):
    d = pd.read_csv(f"{root}/csv_rais_anonymized/daily_fitbit_sema_df_unprocessed.csv")
    d["date"] = pd.to_datetime(d["date"])
    d = d.sort_values(["id", "date"]).drop_duplicates(["id", "date"])
    for c in ["nremhr", "rmssd", "full_sleep_breathing_rate", "minutesAsleep", "steps", "bpm"]:
        d.loc[d[c] <= 0, c] = np.nan
    d.loc[d["nightly_temperature"] < 28, "nightly_temperature"] = np.nan
    d.loc[d["minutesAsleep"] < 120, SLEEP] = np.nan            # naps and fragments
    not_worn = d["steps"].isna() | (d["sedentary_minutes"] >= 1440)
    d.loc[not_worn, MOTION + ["calories", "bpm"]] = np.nan
    # daytime heart rate from the hourly table, so no hour of the coming night leaks into "today"
    h = pd.read_csv(f"{root}/csv_rais_anonymized/hourly_fitbit_sema_df_unprocessed.csv",
                    usecols=["id", "date", "hour", "bpm"])
    h["date"] = pd.to_datetime(h["date"])
    h = h[(h["hour"] >= 9) & (h["hour"] < 21)].groupby(["id", "date"])["bpm"].agg(["mean", "count"]).reset_index()
    h.loc[h["count"] < 8, "mean"] = np.nan
    d = d.merge(h.rename(columns={"mean": "day_bpm"})[["id", "date", "day_bpm"]], on=["id", "date"], how="left")
    d.loc[not_worn.to_numpy(), "day_bpm"] = np.nan
    out = []
    for pid, x in d.groupby("id"):
        x = x.set_index("date").asfreq("D")                     # true calendar lags
        x["id"] = pid
        x["weekend_next"] = (x.index.dayofweek.isin([4, 5])).astype(float)  # tonight precedes a day off
        out.append(x.reset_index())
    return pd.concat(out, ignore_index=True)


def model():
    return make_pipeline(StandardScaler(), RidgeCV(alphas=ALPHAS))


# ---------------------------------------------------------------- A. who you are vs how today went
def variance_split(d):
    rows = {}
    for c in STREAMS:
        x = d[["id", c]].dropna()
        keep = x.groupby("id")[c].transform("size") >= 20
        x = x[keep]
        within = x.groupby("id")[c].transform(lambda s: s - s.mean())
        between = x.groupby("id")[c].mean()
        vw, vb = within.var(), between.var()
        lag = []
        for _, s in d.groupby("id")[c]:
            p = pd.concat([s, s.shift(1)], axis=1).dropna()
            if len(p) >= 20 and p.iloc[:, 0].std() > 0:
                lag.append(np.corrcoef(p.iloc[:, 0], p.iloc[:, 1])[0, 1])
        rows[c] = {"people": int(x["id"].nunique()), "days": int(len(x)),
                   "share_between_people": round(float(vb / (vb + vw)), 2),
                   "sd_between": round(float(np.sqrt(vb)), 2),
                   "sd_within": round(float(np.sqrt(vw)), 2),
                   "day_to_day_carryover": round(float(np.nanmean(lag)), 2) if lag else None}
    return rows


def baseline_days(d, ks=(1, 3, 7, 14, 28)):
    """Across people: does the mean of your first k days match your mean after day 28?"""
    rows = {}
    for c in ["resting_hr", "nremhr", "rmssd", "nightly_temperature", "minutesAsleep", "steps"]:
        first = {k: [] for k in ks}
        later = []
        for _, s in d.groupby("id")[c]:
            s = s.dropna().to_numpy()
            if len(s) < 45:
                continue
            later.append(s[28:].mean())
            for k in ks:
                first[k].append(s[:k].mean())
        rows[c] = {"people": len(later)}
        for k in ks:
            rows[c][f"r_{k}d"] = round(float(np.corrcoef(first[k], later)[0, 1]), 2)
            rows[c][f"err_{k}d"] = round(float(np.sqrt(np.mean((np.array(first[k]) - np.array(later)) ** 2))), 2)
    return rows


# ---------------------------------------------------------------- B. axes of day-to-day change
AXIS_VARS = ["nremhr", "rmssd", "full_sleep_breathing_rate", "nightly_temperature",
             "minutesAsleep", "sleep_efficiency", "resting_hr", "bpm", "calories",
             "steps", "very_active_minutes", "sedentary_minutes"]


def n_axes(X, rng, n_perm=200):
    """Parallel analysis: count eigenvalues above the 95th percentile of shuffled data."""
    X = (X - X.mean(0)) / X.std(0)
    ev = np.sort(np.linalg.eigvalsh(np.corrcoef(X.T)))[::-1]
    null = np.empty((n_perm, X.shape[1]))
    for i in range(n_perm):
        Z = np.column_stack([rng.permutation(X[:, j]) for j in range(X.shape[1])])
        null[i] = np.sort(np.linalg.eigvalsh(np.corrcoef(Z.T)))[::-1]
    thr = np.percentile(null, 95, axis=0)
    k = 0
    while k < len(ev) and ev[k] > thr[k]:
        k += 1
    return k, ev


def axes(d, rng):
    x = d[["id"] + AXIS_VARS].dropna()
    x = x[x.groupby("id")["id"].transform("size") >= 20]
    cen = x[AXIS_VARS] - x.groupby("id")[AXIS_VARS].transform("mean")
    cen = cen / x.groupby("id")[AXIS_VARS].transform("std")
    cen = cen.replace([np.inf, -np.inf], np.nan).dropna()
    ids = x.loc[cen.index, "id"]
    k, ev = n_axes(cen.to_numpy(), rng)
    w, v = np.linalg.eigh(np.corrcoef(cen.to_numpy().T))
    order = np.argsort(w)[::-1]
    load = {}
    for a in range(min(k, 5)):
        vec = v[:, order[a]]
        vec = vec * np.sign(vec[np.argmax(np.abs(vec))])
        top = np.argsort(-np.abs(vec))[:5]
        load[f"axis_{a + 1}"] = {AXIS_VARS[j]: round(float(vec[j]), 2) for j in top}
    out = {"people": int(ids.nunique()), "days": int(len(cen)), "streams": len(AXIS_VARS),
           "axes_pooled": int(k),
           "variance_share": [round(float(e / len(AXIS_VARS)), 3) for e in ev[:6]],
           "axes_for_80pct": int(np.searchsorted(np.cumsum(ev) / len(AXIS_VARS), 0.8) + 1),
           "loadings": load, "per_person_by_days": {}}
    big = [g.to_numpy() for _, g in cen.groupby(ids) if len(g) >= 56]
    for n in (14, 28, 56):
        ks = [n_axes(g[:n], rng, n_perm=60)[0] for g in big if np.all(g[:n].std(0) > 0)]
        out["per_person_by_days"][str(n)] = {"people": len(ks), "mean_axes": round(float(np.mean(ks)), 2)}
    return out


# ---------------------------------------------------------------- C. tonight from last night + today
def night_table(d, target, min_rows=30, frac=0.6):
    """One row per night with a target. Features are known before that night starts."""
    rows = []
    for pid, x in d.groupby("id"):
        x = x.reset_index(drop=True)
        y = x[target].shift(-1)                       # row d+1 holds the night after day d
        t = pd.DataFrame({"id": pid, "date": x["date"], "y": y, "yesterday": x[target]})
        for c in STATE:
            t["s_" + c] = x[c]
        for c in ACTIONS:
            t["a_" + c] = x[c]
        t["a_weekend_next"] = x["weekend_next"]
        for c in MOOD:
            t["m_" + c] = x[c]
        t = t[t["y"].notna()].reset_index(drop=True)
        if len(t) < min_rows:
            continue
        cut = int(round(len(t) * frac))
        t["train"] = np.arange(len(t)) < cut
        cutoff = t["date"].iloc[cut - 1]
        hist = x[x["date"] <= cutoff]                 # personal baseline: training period only
        t["base"] = hist[target].mean()
        for c in STATE:
            t["s_" + c] -= hist[c].mean()
        for c in ACTIONS:
            t["a_" + c] -= hist[c].mean()
        rows.append(t)
    t = pd.concat(rows, ignore_index=True)
    t["yc"] = t["y"] - t["base"]
    feats = [c for c in t.columns if c[:2] in ("s_", "a_", "m_")]
    t["has_mood"] = t["m_TIRED"].notna()
    t[feats] = t[feats].fillna(0.0)                   # missing -> personal average
    return t


def skill(t, pred, rng=None, n_boot=500):
    """1 - error / error of the personal mean, on exam nights. Bootstrap over people."""
    e = t.loc[~t["train"]]
    p = np.asarray(pred)
    g = pd.DataFrame({"id": e["id"].to_numpy(), "a": (e["yc"].to_numpy() - p) ** 2,
                      "b": e["yc"].to_numpy() ** 2}).groupby("id").sum()
    s = 1 - g["a"].sum() / g["b"].sum()
    if rng is None:
        return round(float(s), 3)
    bs = []
    for _ in range(n_boot):
        i = rng.integers(0, len(g), len(g))
        bs.append(1 - g["a"].to_numpy()[i].sum() / g["b"].to_numpy()[i].sum())
    return [round(float(s), 3), round(float(np.percentile(bs, 2.5)), 3), round(float(np.percentile(bs, 97.5)), 3)]


def forecast(d, rng):
    out = {}
    for target in TARGETS:
        t = night_table(d, target)
        tr, ex = t[t["train"]], t[~t["train"]]
        S = [c for c in t.columns if c.startswith("s_")]
        A = [c for c in t.columns if c.startswith("a_")]
        M = [c for c in t.columns if c.startswith("m_")]
        r = {"people": int(t["id"].nunique()), "exam_nights": int(len(ex)),
             "sd_within_exam": round(float(np.sqrt((ex["yc"] ** 2).mean())), 2)}
        y_prev = (ex["yesterday"] - ex["base"]).fillna(0.0)
        r["yesterday"] = skill(t, y_prev)
        fits = {}
        Amot = ["a_" + c for c in MOTION] + ["a_weekend_next"]
        for name, cols in [("shared_state", S), ("shared_actions_only", A), ("shared_state_motion", S + Amot),
                           ("shared_state_actions", S + A), ("shared_state_actions_mood", S + A + M)]:
            m = model().fit(tr[cols], tr["yc"])
            fits[name] = m
            r[name] = skill(t, m.predict(ex[cols]), rng if name == "shared_state_actions" else None)
        # personal: each person's own model, own nights only
        cols = S + A
        pers = pd.Series(0.0, index=ex.index)
        both = pd.Series(0.0, index=ex.index)
        shared = fits["shared_state_actions"]
        for pid, e in ex.groupby("id"):
            own = tr[tr["id"] == pid]
            pers.loc[e.index] = model().fit(own[cols], own["yc"]).predict(e[cols])
            resid = own["yc"] - shared.predict(own[cols])
            fix = make_pipeline(StandardScaler(), RidgeCV(alphas=np.logspace(1, 5, 13))).fit(own[cols], resid)
            both.loc[e.index] = shared.predict(e[cols]) + fix.predict(e[cols])
        r["personal_state_actions"] = skill(t, pers)
        r["shared_then_personal"] = skill(t, both)
        # which actions matter, in units of the target per within-person SD of the action
        sc, rg = shared.named_steps["standardscaler"], shared.named_steps["ridgecv"]
        coef = dict(zip(cols, rg.coef_))
        top = sorted(coef, key=lambda c: -abs(coef[c]))[:5]
        r["largest_effects"] = {c: round(float(coef[c]), 3) for c in top}
        # mood rows only: does self-report add?
        em = ex[ex["has_mood"]]
        if len(em) > 200:
            tm = t[t["has_mood"]]
            a = model().fit(tm[tm["train"]][S + A], tm[tm["train"]]["yc"]).predict(em[S + A])
            b = model().fit(tm[tm["train"]][S + A + M], tm[tm["train"]]["yc"]).predict(em[S + A + M])
            base = (em["yc"] ** 2).sum()
            r["mood_nights"] = {"n": int(len(em)),
                                "without_mood": round(float(1 - ((em["yc"] - a) ** 2).sum() / base), 3),
                                "with_mood": round(float(1 - ((em["yc"] - b) ** 2).sum() / base), 3)}
        out[target] = r
    return out


# ---------------------------------------------------------------- D. a new person joins
def new_person_curve(d, ns=(1, 3, 7, 14, 28), hold=28, min_rows=45):
    out = {}
    cols_s = ["s_" + c for c in STATE]
    cols_a = ["a_" + c for c in ACTIONS] + ["a_weekend_next"]
    for target in ["resting_hr", "nremhr", "rmssd", "minutesAsleep"]:
        people = []
        for pid, x in d.groupby("id"):
            x = x.reset_index(drop=True)
            t = pd.DataFrame({"date": x["date"], "y": x[target].shift(-1), "yesterday": x[target]})
            for c in STATE:
                t["s_" + c] = x[c]
            for c in ACTIONS:
                t["a_" + c] = x[c]
            t["a_weekend_next"] = x["weekend_next"]
            keep = t["y"].notna()
            if keep.sum() < min_rows:
                continue
            people.append((pid, x, t[keep].reset_index(drop=True)))
        ids = np.array([p[0] for p in people])
        err = {k: [] for k in ["population_mean", "yesterday"]
               + [f"{m}_{n}d" for n in ns for m in ("personal_mean", "shared_plus_baseline")]
               + [f"personal_model_{n}d" for n in (14, 28)]}
        feats = cols_s + cols_a
        for fold, (a, b) in enumerate(GroupKFold(5).split(ids, groups=ids)):
            # shared model from the other people, each centred on their own full history
            tr = []
            for i in a:
                _, x, t = people[i]
                t = t.copy()
                t["yc"] = t["y"] - x[target].mean()
                for c in STATE:
                    t["s_" + c] -= x[c].mean()
                for c in ACTIONS:
                    t["a_" + c] -= x[c].mean()
                tr.append(t)
            tr = pd.concat(tr, ignore_index=True)
            tr[feats] = tr[feats].fillna(0.0)
            shared = model().fit(tr[feats], tr["yc"])
            pop = float(np.mean([people[i][1][target].mean() for i in a]))
            for i in b:
                _, x, t = people[i]
                ex = t.iloc[hold:]
                err["population_mean"].append(((ex["y"] - pop) ** 2).to_numpy())
                for n in ns:
                    until = t["date"].iloc[n - 1]
                    hist = x[x["date"] <= until]
                    base = t["y"].iloc[:n].mean()
                    err[f"personal_mean_{n}d"].append(((ex["y"] - base) ** 2).to_numpy())
                    f = ex[feats].copy()
                    for c in STATE:
                        f["s_" + c] -= hist[c].mean()
                    for c in ACTIONS:
                        f["a_" + c] -= hist[c].mean()
                    f = f.fillna(0.0)
                    err[f"shared_plus_baseline_{n}d"].append(((ex["y"] - base - shared.predict(f)) ** 2).to_numpy())
                    if n in (14, 28):
                        own = t.iloc[:n][feats].copy()
                        for c in STATE:
                            own["s_" + c] -= hist[c].mean()
                        for c in ACTIONS:
                            own["a_" + c] -= hist[c].mean()
                        own = own.fillna(0.0)
                        pm = model().fit(own, t["y"].iloc[:n] - base)
                        err[f"personal_model_{n}d"].append(((ex["y"] - base - pm.predict(f)) ** 2).to_numpy())
                    if n == ns[-1]:
                        prev = ex["yesterday"].fillna(base)
                        err["yesterday"].append(((ex["y"] - prev) ** 2).to_numpy())
        out[target] = {"people": len(people)}
        for k, v in err.items():
            out[target][k] = round(float(np.sqrt(np.concatenate(v).mean())), 2)
    return out


# ---------------------------------------------------------------- E. cheap streams standing in for expensive ones
TIERS = [("motion_band", MOTION + ["minutesAsleep", "sleep_efficiency"]),
         ("plus_heart_rate", ["nremhr", "resting_hr", "bpm", "calories"]),
         ("plus_beat_timing", ["rmssd", "full_sleep_breathing_rate", "sleep_deep_ratio", "sleep_rem_ratio"]),
         ("plus_skin_temperature", ["nightly_temperature"])]


def centred(d, cols):
    x = d[["id"] + cols].copy()
    x[cols] = x[cols] - x.groupby("id")[cols].transform("mean")
    return x


def cv_within(x, feats, target):
    """Out-of-person R2 for day-to-day change in `target` from same-day change in `feats`."""
    r = x[x[target].notna()]
    r = r[r.groupby("id")["id"].transform("size") >= 20]
    X = r[feats].fillna(0.0).to_numpy()
    y = r[target].to_numpy()
    pred = np.zeros(len(r))
    for a, b in GroupKFold(5).split(X, y, r["id"]):
        pred[b] = model().fit(X[a], y[a]).predict(X[b])
    return round(float(1 - ((y - pred) ** 2).sum() / (y ** 2).sum()), 3), int(len(r))


def stand_in(d):
    x = centred(d, STREAMS)
    out = {"from_all_other_streams": {}, "ladder": {}}
    for c in STREAMS:
        r2, n = cv_within(x, [f for f in STREAMS if f != c], c)
        out["from_all_other_streams"][c] = {"r2": r2, "days": n}
    have = []
    for i, (name, cols) in enumerate(TIERS[:-1]):
        have = have + cols
        later = [c for _, cs in TIERS[i + 1:] for c in cs]
        out["ladder"][name] = {c: cv_within(x, have, c)[0] for c in later}
    pairs = {}
    for a, b in [("resting_hr", "nremhr"), ("nremhr", "rmssd"), ("nremhr", "nightly_temperature"),
                 ("steps", "calories"), ("bpm", "steps")]:
        rs = []
        for _, g in x.groupby("id"):
            p = g[[a, b]].dropna()
            if len(p) >= 20 and p[a].std() > 0 and p[b].std() > 0:
                rs.append(np.corrcoef(p[a], p[b])[0, 1])
        pairs[f"{a}~{b}"] = {"people": len(rs), "median_r": round(float(np.median(rs)), 2),
                             "iqr": [round(float(np.percentile(rs, 25)), 2), round(float(np.percentile(rs, 75)), 2)]}
    out["within_person_pairs"] = pairs
    return out


# ---------------------------------------------------------------- F. does the watch know how you feel?
def self_report(d):
    x = centred(d, STREAMS)
    for c in MOOD:
        x[c] = d[c]
    x = x[x["TIRED"].notna()]
    x = x[x.groupby("id")["id"].transform("size") >= 20]
    feats_all = STREAMS
    feats_night = NIGHT_HEART + NIGHT_TEMP + SLEEP + ["resting_hr"]
    out = {"people": int(x["id"].nunique()), "days": int(len(x)), "labels": {}}
    for lab in ["TIRED", "RESTED/RELAXED", "TENSE/ANXIOUS", "HAPPY"]:
        y = (x[lab] > 0).astype(int).to_numpy()
        res = {"share_of_days": round(float(y.mean()), 2)}
        for name, feats in [("last_night_only", feats_night), ("night_and_day", feats_all)]:
            X = x[feats].fillna(0.0).to_numpy()
            p = np.zeros(len(x))
            for a, b in GroupKFold(5).split(X, y, x["id"]):
                m = make_pipeline(StandardScaler(), LogisticRegression(C=0.3, max_iter=2000))
                p[b] = m.fit(X[a], y[a]).predict_proba(X[b])[:, 1]
            aucs = []
            for _, idx in x.groupby("id").indices.items():
                if 5 <= y[idx].sum() <= len(idx) - 5:
                    aucs.append(roc_auc_score(y[idx], p[idx]))
            res[name] = {"within_person_auc": round(float(np.mean(aucs)), 3), "people": len(aucs),
                         "share_above_half": round(float(np.mean(np.array(aucs) > 0.5)), 2)}
        out["labels"][lab] = res
    return out


# ---------------------------------------------------------------- G. checks
def checks(d, rng):
    out = {}
    # 1. shuffle each action stream within person: any skill from actions should vanish
    s = d.copy()
    for c in ACTIONS:
        s[c] = s.groupby("id")[c].transform(lambda v: v.to_numpy()[rng.permutation(len(v))])
    f = forecast(s, None)
    out["shuffled_actions"] = {t: {k: f[t][k] for k in ("shared_state", "shared_actions_only")}
                               for t in ("nremhr", "rmssd")}
    # 2. HRV from sleeping heart rate: one slope for everyone, or one per person? Raw or log?
    x = d[["id", "nremhr", "rmssd"]].dropna()
    x = x[x.groupby("id")["id"].transform("size") >= 30]
    out["rmssd_from_nremhr"] = {"people": int(x["id"].nunique())}
    for name, fn in [("raw", lambda v: v), ("log", np.log)]:
        parts = []
        for _, g in x.groupby("id"):
            k = int(len(g) * 0.6)
            a, b = fn(g["nremhr"].to_numpy()), fn(g["rmssd"].to_numpy())
            parts.append((a[:k] - a[:k].mean(), b[:k] - b[:k].mean(), a[k:] - a[:k].mean(), b[k:] - b[:k].mean()))
        slope = sum((u * v).sum() for u, v, _, _ in parts) / sum((u * u).sum() for u, _, _, _ in parts)
        sh = pe = tot = 0.0
        for u, v, tu, tv in parts:
            own = (u * v).sum() / (u * u).sum()
            sh += ((tv - slope * tu) ** 2).sum()
            pe += ((tv - own * tu) ** 2).sum()
            tot += (tv ** 2).sum()
        out["rmssd_from_nremhr"][name] = {"shared_slope_skill": round(1 - sh / tot, 3),
                                          "personal_slope_skill": round(1 - pe / tot, 3)}
    # 3. is "how much tonight reacts to today's load" a stable property of a person?
    out["response_split_half"] = {}
    for load_ in ["calories", "steps", "day_bpm", "very_active_minutes"]:
        for tgt in ["nremhr", "rmssd"]:
            s1, s2 = [], []
            for _, g in d.groupby("id"):
                g = g.reset_index(drop=True)
                p = pd.DataFrame({"x": g[load_], "y": g[tgt].shift(-1)}).dropna()
                if len(p) < 40:
                    continue
                for half, store in ((p.iloc[::2], s1), (p.iloc[1::2], s2)):
                    store.append(np.cov(half["x"], half["y"])[0, 1] / half["x"].var())
            out["response_split_half"][f"{load_}->{tgt}"] = {"people": len(s1),
                                                             "r": round(float(np.corrcoef(s1, s2)[0, 1]), 2)}
    return out


def main(root, out_path):
    rng = np.random.default_rng(11)
    d = load(root)
    res = {"dataset": {"people": int(d["id"].nunique()),
                       "person_days": int(d[STREAMS].notna().any(axis=1).sum()),
                       "days_per_stream": {c: int(d[c].notna().sum()) for c in STREAMS}}}
    res["A_variance_split"] = variance_split(d)
    res["A_baseline_days"] = baseline_days(d)
    res["B_axes"] = axes(d, rng)
    res["C_forecast"] = forecast(d, rng)
    res["D_new_person"] = new_person_curve(d)
    res["E_stand_in"] = stand_in(d)
    res["F_self_report"] = self_report(d)
    res["G_checks"] = checks(d, rng)
    with open(out_path, "w") as f:
        json.dump(res, f, indent=1)
    print(json.dumps(res, indent=1))


if __name__ == "__main__":
    main(sys.argv[1], sys.argv[2])
