"""A memory for whoever improves the harness: what was tried, why, what was predicted, what happened.

After "Self-Improvement Memory Enables Continual Recursive Self-Improvement" (Google, November 2026).
That paper keeps improving a harness across changing benchmarks by giving the optimiser a structured
record: entries grouped by a root-cause hypothesis, each holding attempts with the change, its
rationale, the outcome predicted BEFORE evaluation, the outcome observed, and where it happened. The
record travels with the harness to the next setting, where each past edit is kept, revised or dropped.

Here the "benchmarks" are worlds (LifeSnaps nights, CGMacros meals, Pulse volunteers, later Phase 1),
the "edits" are pieces of the model, and a root cause is a hypothesis about what the model is missing.

Rules
  - A prediction is written, and committed to git, before the run it is about.
  - Outcomes are filled in from the run's results file, never by hand. Failures are kept.
  - The memory may lower or raise how much evidence a piece needs in a new world (see priors),
    but it never lets a piece skip the test.

Two kinds of attempt are kept. A "family" attempt predicts whether a piece of the model will be grown
in a world. A "quantity" attempt predicts a number (a range) that an experiment will measure. A
proposal is a change suggested by a diagnosis and not yet tried (see improve.py).
"""
import datetime
import json
import os

PATH = os.path.join(os.path.dirname(os.path.abspath(__file__)), "memory.json")


def load(path=PATH):
    return json.load(open(path)) if os.path.exists(path) else {"entries": []}


def save(mem, path=PATH):
    json.dump(mem, open(path, "w"), indent=1)


def entry(mem, root_cause):
    for e in mem["entries"]:
        if e["root_cause"] == root_cause:
            return e
    e = {"root_cause": root_cause, "attempts": []}
    mem["entries"].append(e)
    return e


def predict(mem, root_cause, family, world, rationale, expect_grown, harness="v1"):
    """Register, before the run, whether a family of pieces is expected to be grown in a world."""
    entry(mem, root_cause)["attempts"].append({
        "family": family, "rationale": rationale,
        "predicted": {"grown": bool(expect_grown)}, "observed": None, "prediction_held": None,
        "provenance": {"world": world, "harness": harness,
                       "predicted_on": datetime.date.today().isoformat()}})


def predict_value(mem, root_cause, quantity, world, rationale, low=None, high=None, harness="experiment"):
    """Register, before the data is opened, the range a measured quantity is expected to fall in."""
    entry(mem, root_cause)["attempts"].append({
        "quantity": quantity, "rationale": rationale,
        "predicted": {"low": low, "high": high}, "observed": None, "prediction_held": None,
        "provenance": {"world": world, "harness": harness,
                       "predicted_on": datetime.date.today().isoformat()}})


def record_value(mem, world, quantity, value, interval=None, note=None):
    """Fill in a measured quantity. Held means the measured value lies inside the predicted range."""
    done = 0
    for e in mem["entries"]:
        for a in e["attempts"]:
            if a.get("quantity") != quantity or a["provenance"]["world"] != world or a["observed"] is not None:
                continue
            lo, hi = a["predicted"]["low"], a["predicted"]["high"]
            a["observed"] = {"value": value, "interval": interval, "note": note}
            a["prediction_held"] = None if value is None else bool((lo is None or value >= lo) and (hi is None or value <= hi))
            a["provenance"]["recorded_on"] = datetime.date.today().isoformat()
            done += 1
    return done


def propose(mem, root_cause, evidence, change, world, harness="v1"):
    """A change suggested by a diagnosis. It stays open until an attempt with a prediction is registered."""
    e = entry(mem, root_cause)
    for p in e.setdefault("proposals", []):
        if p["change"] == change and p["world"] == world:
            p["evidence"] = evidence
            return p
    p = {"change": change, "evidence": evidence, "world": world, "harness": harness, "status": "open",
         "proposed_on": datetime.date.today().isoformat()}
    e["proposals"].append(p)
    return p


def close(mem, root_cause, status, note, change=None):
    """Close open proposals under a root cause: adopted, refuted or dropped, with the reason."""
    for e in mem["entries"]:
        if e["root_cause"] != root_cause:
            continue
        for p in e.get("proposals", []):
            if p["status"] == "open" and (change is None or p["change"] == change):
                p["status"], p["note"], p["closed_on"] = status, note, datetime.date.today().isoformat()


def record(mem, world, results, note=None):
    """Fill in outcomes for a world from a results file written by run_events.py or run_lifesnaps.py."""
    freq = results["family_frequency"]
    runs = results["runs"]
    for e in mem["entries"]:
        for a in e["attempts"]:
            if "family" not in a or a["provenance"]["world"] != world or a["observed"] is not None:
                continue
            fam = a["family"]
            offers = [r["offers"][fam] for r in runs if fam in r.get("offers", {})]
            grown = freq.get(fam, 0.0) >= 2 / 3
            a["observed"] = {"grown_in_share_of_runs": freq.get(fam, 0.0), "grown": bool(grown),
                             "mean_gain_when_offered": round(sum(o["gain"] for o in offers) / len(offers), 4) if offers else None,
                             "people": results.get("people"), "note": note}
            a["prediction_held"] = bool(grown == a["predicted"]["grown"]) if a["predicted"] else None
            a["provenance"]["recorded_on"] = datetime.date.today().isoformat()


def priors(mem, exclude_world=None, base=0.90, easier=0.80, harder=0.95):
    """Evidence a piece needs in a new world, from its record elsewhere.
    A family grown in every world where it was tried (at least two) needs less; one never grown needs more."""
    seen = {}
    for e in mem["entries"]:
        for a in e["attempts"]:
            if "family" not in a or a["observed"] is None or "grown" not in a["observed"] or a["provenance"]["world"] == exclude_world:
                continue
            seen.setdefault(a["family"], []).append(a["observed"]["grown"])
    out = {}
    for fam, hist in seen.items():
        if len(hist) >= 2 and all(hist):
            out[fam] = easier
        elif len(hist) >= 2 and not any(hist):
            out[fam] = harder
        else:
            out[fam] = base
    return out


def report(mem):
    rows, held, judged = [], 0, 0
    for e in mem["entries"]:
        for a in e["attempts"]:
            o = a["observed"]
            if a["prediction_held"] is not None:
                judged += 1
                held += a["prediction_held"]
            if "quantity" in a:
                rows.append({"root_cause": e["root_cause"], "quantity": a["quantity"], "world": a["provenance"]["world"],
                             "predicted_range": [a["predicted"]["low"], a["predicted"]["high"]],
                             "observed": o["value"] if o else None, "held": a["prediction_held"]})
                continue
            rows.append({"root_cause": e["root_cause"], "family": a["family"], "world": a["provenance"]["world"],
                         "predicted_grown": a["predicted"]["grown"] if a["predicted"] else None,
                         "grown_in_share_of_runs": o.get("grown_in_share_of_runs") if o else None,
                         "held": a["prediction_held"]})
    open_props = [{"root_cause": e["root_cause"], **p} for e in mem["entries"] for p in e.get("proposals", [])
                  if p["status"] == "open"]
    return {"attempts": rows, "predictions_judged": judged, "predictions_held": held, "open_proposals": open_props}


if __name__ == "__main__":
    print(json.dumps(report(load()), indent=1))
