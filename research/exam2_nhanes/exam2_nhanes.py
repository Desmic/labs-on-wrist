"""Exam 2: the collapse map on NHANES 2011-2014.

For each lab value: how much is explained by demographics, then by cheap
examination measures, then by a week of wrist motion? And how much of each lab
is already contained in the other labs?

Data: public NHANES files from the CDC (DEMO, BMX, BPX, PAXHD, PAXDAY, PAXHR and
lab files, cycles G and H). NOT in this repository; download and pass the folder.

Run:  python3 -I exam2_nhanes.py /path/to/nhanes [results.json]

Survey weights are ignored: this is a prediction exercise, not a population
estimate. All R2 values are out-of-fold (5-fold cross-validation).
"""
import json
import sys

import numpy as np
import pandas as pd
from sklearn.decomposition import PCA
from sklearn.ensemble import HistGradientBoostingRegressor
from sklearn.model_selection import KFold, cross_val_predict

LAB_FILES = ["CBC", "BIOPRO", "GHB", "GLU", "INS", "HDL", "TCHOL", "TRIGLY", "ALB_CR", "VID", "TST", "VITB12"]
NAMES = {"LBXWBCSI": "White cells", "LBXLYPCT": "Lymphocyte %", "LBXMOPCT": "Monocyte %", "LBXNEPCT": "Neutrophil %",
         "LBXEOPCT": "Eosinophil %", "LBXBAPCT": "Basophil %", "LBXRBCSI": "Red cells", "LBXHGB": "Haemoglobin",
         "LBXHCT": "Haematocrit", "LBXMCVSI": "Red cell size (MCV)", "LBXMCHSI": "MCH", "LBXMC": "MCHC",
         "LBXRDW": "Red cell width (RDW)", "LBXPLTSI": "Platelets", "LBXMPSI": "Platelet size",
         "LBXSAL": "Albumin", "LBXSATSI": "ALT", "LBXSASSI": "AST", "LBXSAPSI": "Alkaline phosphatase",
         "LBXSBU": "Urea nitrogen", "LBXSCA": "Calcium", "LBXSCH": "Cholesterol (panel)", "LBXSC3SI": "Bicarbonate",
         "LBXSGTSI": "GGT", "LBXSGL": "Glucose (panel)", "LBXSIR": "Iron", "LBXSLDSI": "LDH", "LBXSPH": "Phosphorus",
         "LBXSTB": "Bilirubin", "LBXSTP": "Total protein", "LBXSTR": "Triglycerides (panel)", "LBXSUA": "Uric acid",
         "LBXSCR": "Creatinine", "LBXSNASI": "Sodium", "LBXSKSI": "Potassium", "LBXSCLSI": "Chloride",
         "LBXSOSSI": "Osmolality", "LBXSGB": "Globulin", "LBXSCK": "Creatine kinase", "LBXGH": "HbA1c",
         "LBXGLU": "Fasting glucose", "LBXIN": "Fasting insulin", "LBDHDD": "HDL cholesterol", "LBXTC": "Total cholesterol",
         "LBXTR": "Fasting triglycerides", "LBDLDL": "LDL cholesterol", "URXUMA": "Urine albumin",
         "URXUCR": "Urine creatinine", "LBXVIDMS": "Vitamin D", "LBXTST": "Testosterone", "LBXEST": "Estradiol",
         "LBXSHBG": "SHBG", "LBDB12": "Vitamin B12"}


def read(root, name):
    parts = []
    for cyc in ("G", "H"):
        try:
            d = pd.read_sas(f"{root}/{name}_{cyc}.xpt")
        except Exception:
            continue
        num = d.select_dtypes("number")
        d[num.columns] = num.mask(num.abs() < 1e-70, 0.0)        # SAS writes zero as 5.4e-79; keep missing as missing
        for c in d.select_dtypes("object"):
            d[c] = d[c].str.decode("ascii", errors="ignore").str.strip()
        parts.append(d)
    return pd.concat(parts, ignore_index=True)


def motion_features(root):
    day = read(root, "PAXDAY")
    worn = day["PAXWWMD"] + day["PAXSWMD"]
    day = day[(day["PAXTMD"] == 1440) & (worn >= 1080)]          # full days, worn 18 hours or more
    ndays = day.groupby("SEQN").size()
    keep = ndays[ndays >= 4].index
    day = day[day.SEQN.isin(keep)]
    g = day.groupby("SEQN")
    f = pd.DataFrame({"mims_mean": g["PAXMTSD"].mean(), "mims_sd": g["PAXMTSD"].std(),
                      "wake_min": g["PAXWWMD"].mean(), "sleep_min": g["PAXSWMD"].mean(),
                      "sleep_min_sd": g["PAXSWMD"].std(), "nonwear_min": g["PAXNWMD"].mean(),
                      "light_log": np.log1p(g["PAXLXSD"].mean()), "valid_days": g.size()})
    f["mims_cv"] = f.mims_sd / f.mims_mean

    hd = read(root, "PAXHD")[["SEQN", "PAXFTIME"]].dropna()
    t = pd.to_datetime(hd["PAXFTIME"], format="%H:%M:%S", errors="coerce")
    hd["start_h"] = t.dt.hour + t.dt.minute / 60
    hr = read(root, "PAXHR")[["SEQN", "PAXDAYH", "PAXSSNHP", "PAXTMH", "PAXMTSH", "PAXSWMH"]]
    hr = hr.merge(hd[["SEQN", "start_h"]], on="SEQN")
    hr["day"] = hr["PAXDAYH"].astype(str)
    valid = set(zip(day.SEQN, day["PAXDAYD"].astype(str)))
    hr = hr[[k in valid for k in zip(hr.SEQN, hr.day)]]
    hr = hr[hr.PAXTMH == 60]
    hr["clock"] = np.floor((hr.start_h + hr.PAXSSNHP / 80 / 3600) % 24).astype(int)
    prof = hr.pivot_table(index="SEQN", columns="clock", values="PAXMTSH", aggfunc="mean").reindex(columns=range(24))
    sleep = hr.pivot_table(index="SEQN", columns="clock", values="PAXSWMH", aggfunc="mean").reindex(columns=range(24)).fillna(0)
    p = prof.interpolate(axis=1, limit_direction="both").values
    wrap = np.concatenate([p, p], axis=1)
    m10 = np.array([[wrap[i, s:s + 10].mean() for s in range(24)] for i in range(len(p))])
    l5 = np.array([[wrap[i, s:s + 5].mean() for s in range(24)] for i in range(len(p))])
    ang = 2 * np.pi * (np.arange(24) + 0.5) / 24
    h = pd.DataFrame({"m10": m10.max(1), "l5": l5.min(1), "m10_start": m10.argmax(1), "l5_start": l5.argmin(1),
                      "night_share": p[:, 0:6].sum(1) / p.sum(1), "peak_hour_mims": p.max(1),
                      "iv": (np.diff(p, axis=1) ** 2).mean(1) / p.var(1),
                      "sleep_mid_sin": (sleep.values * np.sin(ang)).sum(1) / (sleep.values.sum(1) + 1e-9),
                      "sleep_mid_cos": (sleep.values * np.cos(ang)).sum(1) / (sleep.values.sum(1) + 1e-9)}, index=prof.index)
    h["rel_amp"] = (h.m10 - h.l5) / (h.m10 + h.l5)
    hours = pd.DataFrame(p, index=prof.index, columns=[f"h{c:02d}" for c in range(24)])
    # day-to-day regularity of the hourly pattern (interdaily stability)
    tot = hr.groupby("SEQN")["PAXMTSH"].var()
    between = hr.groupby(["SEQN", "clock"])["PAXMTSH"].mean().groupby("SEQN").var()
    h["is"] = (between / tot).reindex(h.index)
    return f.join(h, how="inner").join(hours, how="inner")


def cv_r2(X, y, seed=0):
    ok = y.notna()
    X, y = X[ok], y[ok]
    lo, hi = y.quantile([0.005, 0.995])
    y = y.clip(lo, hi)
    if y.min() >= 0 and y.skew() > 2:
        y = np.log1p(y)
    m = HistGradientBoostingRegressor(max_iter=200, learning_rate=0.06, max_depth=4, random_state=seed)
    p = cross_val_predict(m, X, y, cv=KFold(5, shuffle=True, random_state=seed))
    return float(1 - ((y - p) ** 2).sum() / ((y - y.mean()) ** 2).sum()), int(ok.sum())


def main(root, out=None):
    demo = read(root, "DEMO")[["SEQN", "RIAGENDR", "RIDAGEYR", "RIDRETH3", "RIDEXPRG"]]
    bmx = read(root, "BMX")[["SEQN", "BMXBMI", "BMXWAIST", "BMXHT", "BMXWT"]]
    bpx = read(root, "BPX")
    bpx["sbp"] = bpx[["BPXSY1", "BPXSY2", "BPXSY3"]].mean(1)
    bpx["dbp"] = bpx[["BPXDI1", "BPXDI2", "BPXDI3"]].mean(1)
    df = demo.merge(bmx, on="SEQN", how="left").merge(bpx[["SEQN", "sbp", "dbp", "BPXPLS"]], on="SEQN", how="left")
    df = df[(df.RIDAGEYR >= 20) & (df.RIDEXPRG != 1)]
    mot = motion_features(root)
    df = df.merge(mot, left_on="SEQN", right_index=True, how="inner")
    labs = []
    for name in LAB_FILES:
        d = read(root, name)
        cols = [c for c in d.columns if c in NAMES]
        d = d[["SEQN"] + cols].groupby("SEQN").first().reset_index()
        new = [c for c in cols if c not in df.columns]
        df = df.merge(d[["SEQN"] + new], on="SEQN", how="left")
        labs += new
    labs = [c for c in labs if df[c].notna().sum() >= 1500]
    print(f"{len(df)} adults with 4+ valid days of wrist motion; {len(labs)} lab values")

    eth = pd.get_dummies(df.RIDRETH3.astype(int), prefix="eth").astype(float)
    D = pd.concat([df[["RIDAGEYR", "RIAGENDR"]], eth], axis=1)
    E = df[["BMXBMI", "BMXWAIST", "BMXHT", "BMXWT", "sbp", "dbp", "BPXPLS"]]
    M = df[mot.columns.drop("valid_days")]
    rows = []
    for c in labs:
        r_d, n = cv_r2(D, df[c])
        r_de, _ = cv_r2(pd.concat([D, E], axis=1), df[c])
        r_dm, _ = cv_r2(pd.concat([D, M], axis=1), df[c])
        r_dem, _ = cv_r2(pd.concat([D, E, M], axis=1), df[c])
        rows.append(dict(lab=NAMES[c], code=c, n=n, demographics=round(r_d, 3), plus_exam=round(r_de, 3),
                         plus_motion_only=round(r_dm, 3), plus_exam_and_motion=round(r_dem, 3),
                         motion_gain=round(r_dem - r_de, 3), motion_gain_no_exam=round(r_dm - r_d, 3)))
    tab = pd.DataFrame(rows).sort_values("motion_gain_no_exam", ascending=False)
    pd.set_option("display.width", 220)
    print("\nA. Collapse map: R2 for each lab (sorted by what motion adds to demographics)")
    print(tab.drop(columns="code").to_string(index=False))

    print("\nB. Redundancy inside the routine panel: each lab predicted from all the other labs + age and sex")
    panel = [c for c in labs if df[c].notna().mean() > 0.85]
    cc = df.dropna(subset=panel)
    red = []
    for c in panel:
        others = cc[[x for x in panel if x != c] + ["RIDAGEYR", "RIAGENDR"]]
        r, _ = cv_r2(others, cc[c])
        red.append(dict(lab=NAMES[c], from_other_labs=round(r, 3)))
    red = pd.DataFrame(red).sort_values("from_other_labs", ascending=False)
    print(red.to_string(index=False))
    z = (cc[panel] - cc[panel].mean()) / cc[panel].std()
    z = z.clip(-5, 5)
    ev = np.cumsum(PCA().fit(z).explained_variance_ratio_)
    pcs = {f"components_for_{int(q * 100)}pct": int(np.searchsorted(ev, q) + 1) for q in (0.5, 0.8, 0.9)}
    print(f"  {len(panel)} labs, {len(cc)} people with all of them; principal components needed: {pcs}")
    if out:
        json.dump(dict(n_people=int(len(df)), collapse_map=tab.to_dict("records"), redundancy=red.to_dict("records"),
                       panel_size=len(panel), panel_complete_cases=int(len(cc)), **pcs), open(out, "w"), indent=1)


if __name__ == "__main__":
    main(sys.argv[1], sys.argv[2] if len(sys.argv) > 2 else None)
