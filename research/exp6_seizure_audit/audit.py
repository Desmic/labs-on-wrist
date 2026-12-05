"""Experiment 6: seizure data feasibility audit. No forecasting performance is computed here.

Spec: research/specs/EXPERIMENTS_ROUND1.md (written before the data was opened).
Data: My Seizure Gauge Long-term Wearable Data (Zenodo record 17380899, CC BY 4.0). Not in this repository.

python3 -I audit.py /path/to/Mayo_XXXX.zip results.json

A participant archive holds one Empatica E4 export per recording session (a zip named <start>_<device>.zip)
and one text file of labelled seizure times. Counting rules, fixed in the spec:

  covered day        a UTC day in which the wristband recorded for at least 70% of the day
  lead seizure       a labelled seizure at least four hours after the previous one
  eligible           a lead seizure whose preceding 24 hours were recorded for at least 70%
  go                 the clock match is documented, at least 60 covered days, at least 10 eligible lead seizures

Sensor-off time and unlabelled time are unknown, not seizure-free. Only counts leave this script:
no timestamps are written out.
"""
import io
import json
import re
import sys
import zipfile

import numpy as np

DAY = 86400


def first_lines(z, name, n=2):
    with z.open(name) as f:
        return [f.readline().decode("utf-8", "replace").strip() for _ in range(n)]


def count_rows(z, name):
    with z.open(name) as f:
        return sum(chunk.count(b"\n") for chunk in iter(lambda: f.read(1 << 20), b""))


def session(data):
    """Start, sampling rate and length of every channel in one E4 export, plus seconds with a detected beat."""
    z = zipfile.ZipFile(io.BytesIO(data))
    names = {i.filename.split("/")[-1]: i for i in z.infolist()}
    out = {"members": sorted(names), "info": None}
    if "info.txt" in names:
        out["info"] = z.read(names["info.txt"].filename).decode("utf-8", "replace")
    for ch in ("HR", "EDA", "TEMP", "BVP", "ACC"):
        key = ch + ".csv"
        if key not in names or names[key].file_size < 20:
            continue
        a, b = first_lines(z, names[key].filename)
        try:
            start, rate = float(a.split(",")[0]), float(b.split(",")[0])
        except ValueError:
            continue
        if ch in ("HR", "EDA", "TEMP"):
            rows = count_rows(z, names[key].filename) - 2
        else:                                              # large files: rows from size and a sample of line lengths
            with z.open(names[key].filename) as f:
                sample = f.read(1 << 16)
            per = len(sample) / max(1, sample.count(b"\n"))
            rows = names[key].file_size / per - 2
        out[ch] = {"start": start, "rate": rate, "seconds": max(0.0, rows / rate) if rate > 0 else 0.0}
    out["beat_seconds"] = 0.0
    if "IBI.csv" in names and names["IBI.csv"].file_size > 20:
        with z.open(names["IBI.csv"].filename) as f:
            f.readline()
            tot = 0.0
            for line in f:
                p = line.decode("utf-8", "replace").strip().split(",")
                if len(p) >= 2:
                    try:
                        tot += float(p[1])
                    except ValueError:
                        pass
        out["beat_seconds"] = tot
    out["tags"] = count_rows(z, names["tags.csv"].filename) if "tags.csv" in names and names["tags.csv"].file_size else 0
    return out


def covered(mask_start, mask, a, b):
    """Share of the seconds from a to b that the mask marks as recorded."""
    i, j = int(a - mask_start), int(b - mask_start)
    if j <= 0 or i >= len(mask):
        return 0.0
    seg = mask[max(0, i):max(0, j)]
    return float(seg.sum() / (b - a))


def main(path, out_path):
    outer = zipfile.ZipFile(path)
    inner = [i for i in outer.infolist() if i.filename.endswith(".zip")]
    txt = [i for i in outer.infolist() if i.filename.endswith(".txt")]
    label_text = outer.read(txt[0].filename).decode("utf-8", "replace") if txt else ""
    seizures = np.array(sorted(float(x) for x in re.findall(r"\d+\.?\d*", label_text)))

    sessions, info_text, members, bad = [], None, {}, 0
    for i in inner:
        try:
            s = session(outer.read(i.filename))
        except Exception:
            bad += 1
            continue
        name_start = re.search(r"/(\d+)_", i.filename)
        s["name_start"] = float(name_start.group(1)) if name_start else None
        if s["info"] and info_text is None:
            info_text = s["info"]
        for m in s["members"]:
            members[m] = members.get(m, 0) + 1
        sessions.append(s)
    hr = [s for s in sessions if "HR" in s and s["HR"]["seconds"] > 0]
    t0 = min(s["HR"]["start"] for s in hr)
    t1 = max(s["HR"]["start"] + s["HR"]["seconds"] for s in hr)
    mask_start = int(t0 // DAY * DAY)
    mask = np.zeros(int(t1 - mask_start) + DAY, bool)
    beats = 0.0
    for s in hr:
        a = int(s["HR"]["start"] - mask_start)
        mask[a:a + int(s["HR"]["seconds"])] = True
        beats += s["beat_seconds"]
    days = mask[:len(mask) // DAY * DAY].reshape(-1, DAY).mean(1)
    span_days = (t1 - t0) / DAY

    inside = seizures[(seizures >= t0) & (seizures <= t1)]
    lead = inside[np.r_[True, np.diff(inside) >= 4 * 3600]] if len(inside) else inside
    before = np.array([covered(mask_start, mask, t - DAY, t) for t in lead])
    at = np.array([covered(mask_start, mask, t - 300, t + 300) for t in inside])

    def counts(th):
        return {"covered_days": int((days >= th).sum()), "eligible_lead_seizures": int((before >= th).sum())}

    # do file names and the first row of each file agree on the session start?
    diffs = np.array([s["HR"]["start"] - s["name_start"] for s in hr if s["name_start"]])
    res = {
        "archive": {"session_files": len(inner), "unreadable": bad, "sessions_with_heart_rate": len(hr),
                    "files_in_a_session": members,
                    "channels": {ch: {"sessions": sum(ch in s for s in sessions),
                                      "rate_hz": sorted({s[ch]["rate"] for s in sessions if ch in s}),
                                      "recorded_days_total": round(sum(s[ch]["seconds"] for s in sessions if ch in s) / DAY, 1)}
                                 for ch in ("HR", "BVP", "EDA", "TEMP", "ACC")},
                    "span_days": round(span_days, 1), "recorded_share_of_span": round(float(mask.sum() / (t1 - t0)), 3),
                    "median_session_hours": round(float(np.median([s["HR"]["seconds"] for s in hr]) / 3600), 1),
                    "share_of_recorded_time_with_detected_beats": round(beats / mask.sum(), 3),
                    "sessions_with_button_tags": sum(s["tags"] > 0 for s in sessions)},
        "clock": {"wristband": "documented" if info_text and "UTC" in info_text else "not documented",
                  "wristband_documentation": (info_text or "")[:900],
                  "seizure_file": {"lines": len([l for l in label_text.splitlines() if l.strip()]), "values": int(len(seizures)),
                                   "digits": sorted({len(str(int(v))) for v in seizures}),
                                   "header_or_text": bool(re.search(r"[A-Za-z]", label_text)),
                                   "documented_in_release": False},
                  "file_name_start_minus_first_row_seconds": {"median": float(np.median(diffs)), "max_abs": float(np.abs(diffs).max())} if len(diffs) else None},
        "seizures": {"labelled": int(len(seizures)), "inside_recording_span": int(len(inside)),
                     "while_wristband_recording_within_5_minutes": int((at >= 0.5).sum()),
                     "lead": int(len(lead)),
                     "median_recorded_share_of_24h_before_lead": round(float(np.median(before)), 3) if len(before) else None},
        "at_70_percent": counts(0.70), "at_50_percent": counts(0.50), "at_90_percent": counts(0.90),
    }
    c = res["at_70_percent"]
    res["criteria"] = {"at_least_60_covered_days": c["covered_days"] >= 60,
                       "at_least_10_eligible_lead_seizures": c["eligible_lead_seizures"] >= 10,
                       "at_least_5": c["eligible_lead_seizures"] >= 5, "at_least_20": c["eligible_lead_seizures"] >= 20,
                       "clock_match_documented_in_release": False}
    json.dump(res, open(out_path, "w"), indent=1)
    print(json.dumps(res, indent=1))


if __name__ == "__main__":
    main(sys.argv[1], sys.argv[2])
