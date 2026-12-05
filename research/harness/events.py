"""Growth harness v1: event worlds, scored on honest uncertainty.

v0 forecast daily values. This version forecasts a person's RESPONSE to a known load (a meal, an
exercise bout) from the load itself, the state just before it, who the person is on paper, and
the person's own earlier responses. The loop is the same: start empty, offer every piece, keep the
best one that pays on data the loop did not fit, prune, call the critic, sit the exam once.

What changed from v0
  - The unit is an event, not a day. The empty model is the population average response, so the
    harness can say how much "being this person" is worth, and what can stand in for it.
  - The score is the Gaussian log score: a forecast is a mean AND a spread, and overconfidence is
    punished. Spreads are estimated on events held back from fitting, so a flexible piece cannot
    look sharper than it is. Two pieces model the spread itself.
  - Personal level can be full (one number per person per response channel) or low rank (a few
    traits shared across channels). If low rank wins, one system's responses inform another's.
  - A memory of past attempts can adjust how much evidence a piece needs (see memory.py).

World format (see worlds_events.py)
  person [n], order [n], Y [n, R] responses, blocks {"load", "context", "traits"} each [n, c].
"""
import json
import warnings

import numpy as np
from scipy.special import gammaln
from scipy.stats import t as student_t
from sklearn.ensemble import HistGradientBoostingRegressor
from sklearn.linear_model import Ridge, RidgeCV
from sklearn.model_selection import GroupKFold

warnings.filterwarnings("ignore")
ALPHAS = np.logspace(-1, 4, 11)
MIN_GAIN = 0.002        # rent, in nats per forecast on the selection events
MIN_PROB = 0.90         # share of people-resamples in which the gain must be positive
N_PLACEBO = 16          # meaningless pieces of each class offered at the start of a run to measure the noise floor
PERSON_CLASS = {"traits"}   # pieces whose columns are constant within a person; they get their own floor
TAIL_GRID = (2.5, 3.0, 4.0, 5.0, 7.0, 10.0, 15.0, 30.0)
N_BOOT = 400
LOG2PI = float(np.log(2 * np.pi))

# name -> (family, prerequisites, kind)
PIECES = {
    "load":            ("load", [], "linear"),
    "load_curve":      ("load curve", ["load"], "linear"),
    "context":         ("context", [], "linear"),
    "load_x_context":  ("state-dependent response", ["load"], "linear"),
    "traits":          ("traits", [], "linear"),
    "traits_x_load":   ("traits change response", ["load"], "linear"),
    "carry_own":       ("carry-over", [], "linear"),
    "carry_cross":     ("coupling", [], "linear"),
    "level_rank1":     ("personal level", [], "level"),
    "level_rank2":     ("personal level", [], "level"),
    "level_full":      ("personal level", [], "level"),
    "personal_gain":   ("personal gain", ["load"], "gain"),
    "var_person":      ("noise by person", [], "spread"),
    "var_load":        ("noise by load", [], "spread"),
    # round 2, proposed after the critic found structure left on CGMacros (see memory.json)
    "var_traits":      ("noise by traits", [], "spread"),
    # round 3, proposed after intervals were found too wide on CGMacros and honest on bell-curve worlds
    "tails":           ("heavy tails", [], "spread"),
    "remainder":       ("free-form remainder", [], "remainder"),
}
FAMILIES = sorted({v[0] for v in PIECES.values()})
LEVEL_ORDER = ["level_rank1", "level_rank2", "level_full"]


def t_logpdf(x, scale, nu):
    return (gammaln((nu + 1) / 2) - gammaln(nu / 2) - 0.5 * np.log(nu * np.pi) - np.log(scale)
            - (nu + 1) / 2 * np.log1p((x / scale) ** 2 / nu))


def products(a, b):
    return np.concatenate([a[:, i:i + 1] * b for i in range(a.shape[1])], axis=1) if a.shape[1] and b.shape[1] \
        else np.zeros((len(a), 0))


class EventArena:
    def __init__(self, world, seed=0, frac_people=0.75, prior=None):
        rng = np.random.default_rng(seed)
        order = np.lexsort((world["order"], world["person"]))
        self.person = np.asarray(world["person"])[order]
        Y = np.asarray(world["Y"], float)[order]
        self.channels = list(world["channels"])
        self.n, self.R = Y.shape
        ids, self.pidx = np.unique(self.person, return_inverse=True)
        self.P = len(ids)
        count = np.bincount(self.pidx)
        first = np.r_[0, np.cumsum(count)[:-1]]
        pos = np.arange(self.n) - first[self.pidx]
        frac = pos / count[self.pidx]
        ok = count[self.pidx] >= 8
        self.L = ok & (frac < 0.5)                  # learn
        self.L1 = ok & (frac < 0.35)                # the part of learn used when spreads are estimated
        self.C = self.L & ~self.L1                  # held back from that fit: calibration events
        self.S = ok & (frac >= 0.5) & (frac < 0.75) # select
        self.E = ok & (frac >= 0.75)                # exam
        A = np.zeros(self.P, bool)
        A[rng.permutation(self.P)[:int(round(self.P * frac_people))]] = True
        self.groupA, self.A = A, A[self.pidx]       # the loop only ever sees group A
        ref = self.L & self.A
        mu, sd = np.nanmean(Y[ref], axis=0), np.nanstd(Y[ref], axis=0)
        self.Z = (Y - mu) / sd
        self.obs = ~np.isnan(self.Z)
        self.Z0 = np.nan_to_num(self.Z)
        self.B = {}
        for name in ("load", "context", "traits"):
            X = np.asarray(world["blocks"].get(name, np.zeros((len(order), 0))), float)[order]
            m, s = np.nanmean(X[ref], axis=0), np.nanstd(X[ref], axis=0)
            self.B[name] = np.nan_to_num((X - m) / np.where(s > 0, s, 1.0))
        self.prev, self.ema = self.carry(self.Z)
        self.leaks = self.leak_check(rng)
        self.prior = prior or {}
        self.rng = rng
        self.ledger = []
        self.cache = {}
        self.extra = None                            # a placebo block, only while the noise floor is measured
        self.floor = self.noise_floor(np.random.default_rng(seed + 1000))

    # ------------------------------------------------------------ causal memory of own responses
    def carry(self, Z, half=3.0):
        """For each event: the previous response, and a running average of all earlier ones."""
        a = 0.5 ** (1 / half)
        prev, ema = np.zeros_like(Z), np.zeros_like(Z)
        s = w = last = None
        for i in range(self.n):
            if i == 0 or self.pidx[i] != self.pidx[i - 1]:
                s, w, last = np.zeros(self.R), np.zeros(self.R), np.zeros(self.R)
            prev[i] = last
            ema[i] = np.where(w > 0, s / np.maximum(w, 1e-9), 0.0)
            ok = ~np.isnan(Z[i])
            s = a * s + np.where(ok, Z[i], 0.0)
            w = a * w + ok
            last = np.where(ok, Z[i], 0.0)
        return prev, ema

    def leak_check(self, rng):
        """Scramble every person's responses from their middle event on. Earlier features must not move."""
        Z2 = self.Z.copy()
        late = ~self.L
        Z2[late] = rng.normal(size=Z2[late].shape)
        p2, e2 = self.carry(Z2)
        early = self.L                               # the first event after learn uses only learn responses
        bad = []
        if not np.allclose(self.prev[early], p2[early]) or not np.allclose(self.ema[early], e2[early]):
            bad.append("carry")
        return bad

    # ------------------------------------------------------------ one model
    def linear(self, comps, j):
        ld, cx, tr = self.B["load"], self.B["context"], self.B["traits"]
        other = [k for k in range(self.R) if k != j]
        make = {"load": lambda: ld, "load_curve": lambda: ld ** 2 - 1, "context": lambda: cx,
                "load_x_context": lambda: products(ld, cx), "traits": lambda: tr,
                "traits_x_load": lambda: products(tr, ld),
                "carry_own": lambda: np.column_stack([self.prev[:, j], self.ema[:, j]]),
                "carry_cross": lambda: np.column_stack([self.prev[:, other], self.ema[:, other]])}
        blocks = [make[c]() for c in comps if PIECES[c][2] == "linear"]
        return np.concatenate(blocks, axis=1) if blocks else np.zeros((self.n, 0))

    def mean_model(self, comps, fit, placebo=False):
        """Forecast means for every event, from shared weights (group A) and personal pieces (own events),
        using only the events flagged in `fit`."""
        mu = np.zeros((self.n, self.R))
        for j in range(self.R):
            rows = fit & self.obs[:, j] & self.A
            X = self.linear(comps, j)
            if self.extra is not None:
                X = np.column_stack([X, self.extra])
            if X.shape[1]:
                mu[:, j] = RidgeCV(alphas=ALPHAS).fit(X[rows], self.Z[rows, j]).predict(X)
            else:
                mu[:, j] = self.Z[rows, j].mean()
        if "remainder" in comps:
            mu += self.remainder(mu, fit)
        level = [c for c in LEVEL_ORDER if c in comps]
        if level:
            mu += self.level(level[-1], mu, fit)[self.pidx]
        if "personal_gain" in comps:
            mu += self.gain(mu, fit, placebo)
        return mu

    def remainder(self, mu, fit):
        """Boosted trees on what the named shared pieces leave. A last resort: it says that load, state
        and traits combine in some way the named pieces cannot express, without saying how."""
        out = np.zeros((self.n, self.R))
        for j in range(self.R):
            rows = fit & self.obs[:, j] & self.A
            X = self.bank(j)
            m = HistGradientBoostingRegressor(max_iter=100, learning_rate=0.05, max_depth=3, min_samples_leaf=20,
                                              random_state=0).fit(X[rows], self.Z[rows, j] - mu[rows, j])
            out[:, j] = m.predict(X)
        return out

    def level(self, kind, mu, fit, shrink=2.0):
        """Each person's average leftover per channel, shrunk toward zero; optionally squeezed
        through one or two traits shared by all channels."""
        use = (fit[:, None] & self.obs).astype(float)
        resid = (self.Z0 - mu) * use
        tot = np.zeros((self.P, self.R))
        cnt = np.zeros((self.P, self.R))
        np.add.at(tot, self.pidx, resid)
        np.add.at(cnt, self.pidx, use)
        D = tot / (cnt + shrink)
        if kind != "level_full":
            k = 1 if kind == "level_rank1" else 2
            _, _, vt = np.linalg.svd(D[self.groupA], full_matrices=False)
            D = D @ vt[:k].T @ vt[:k]
        return D

    def gain(self, mu, fit, placebo):
        """Each person's own slopes on the load, on top of everything shared. No constant."""
        X = self.B["load"]
        out = np.zeros((self.n, self.R))
        if X.shape[1] == 0:
            return out
        for j in range(self.R):
            resid = self.Z0[:, j] - mu[:, j]
            people = []
            for p in range(self.P):
                t = np.where((self.pidx == p) & fit & self.obs[:, j])[0]
                if len(t) >= 6:
                    people.append((p, t))
            if not people:
                continue
            best, best_err = 30.0, np.inf
            for alpha in (3.0, 10.0, 30.0, 100.0, 300.0):
                err = 0.0
                for p, t in people:
                    k = max(3, int(len(t) * 0.7))
                    if k >= len(t):
                        continue
                    m = Ridge(alpha=alpha, fit_intercept=False).fit(X[t[:k]], resid[t[:k]])
                    err += ((resid[t[k:]] - m.predict(X[t[k:]])) ** 2).sum()
                if err < best_err:
                    best, best_err = alpha, err
            for i, (p, t) in enumerate(people):
                m = Ridge(alpha=best, fit_intercept=False).fit(X[t], resid[t])
                target = people[(i + 1 + len(people) // 2) % len(people)][0] if placebo else p
                rows = self.pidx == target
                out[rows, j] = m.predict(X[rows])
        return out

    def forecast(self, comps, placebo=False):
        """Means from all learning events. Spreads from a second fit that never saw the calibration events."""
        key = (tuple(sorted(comps)), placebo)
        if self.extra is None and key in self.cache:
            return self.cache[key]
        mean_comps = [c for c in comps if PIECES[c][2] != "spread"]
        mu = self.mean_model(mean_comps, self.L, placebo)
        r = self.Z0 - self.mean_model(mean_comps, self.L1, placebo)
        cal = self.C[:, None] & self.obs
        calA = cal & self.A[:, None]
        base = np.sqrt((np.where(calA, r ** 2, 0.0).sum(0) / np.maximum(calA.sum(0), 1)))
        base = np.maximum(base, 1e-3)
        q = (r / base) ** 2                                   # squared error in units of the usual spread
        mult = np.ones((self.n, self.R))
        for piece, block in (("var_load", "load"), ("var_traits", "traits")):
            if piece in comps and self.B[block].shape[1]:
                rows = calA.any(axis=1)
                tgt = np.log(np.where(calA, q, np.nan) + 0.05)
                m = Ridge(alpha=10.0).fit(self.B[block][rows], np.nanmean(tgt[rows], axis=1))
                f = np.exp(m.predict(self.B[block]))
                f = f / np.mean(f[rows])
                mult *= f[:, None]
        if "var_person" in comps:
            num = np.zeros(self.P)
            den = np.zeros(self.P)
            np.add.at(num, self.pidx, np.where(cal, q / mult, 0.0).sum(1))
            np.add.at(den, self.pidx, cal.sum(1))
            mult *= ((num + 6.0) / (den + 6.0))[self.pidx][:, None]
        scale = np.where(calA, q / mult, 0.0).sum() / max(calA.sum(), 1)   # keep the average spread honest
        sigma = base[None, :] * np.sqrt(mult * scale)
        nu = np.full(self.R, np.inf)
        if "tails" in comps:
            # per channel: the weight of the tails and a matching scale, by likelihood on calibration events
            factor = np.ones(self.R)
            for j in range(self.R):
                u = (r[:, j] / sigma[:, j])[calA[:, j]]
                if len(u) < 30:
                    continue
                best = (-0.5 * (LOG2PI + u ** 2)).mean()       # the bell curve as it stands
                for v in TAIL_GRID:
                    for c in np.exp(np.linspace(-0.9, 0.2, 23)):
                        ll = t_logpdf(u, c, v).mean()
                        if ll > best + 1e-9:
                            best, nu[j], factor[j] = ll, v, c
            sigma = sigma * factor[None, :]
        if self.extra is None:
            self.cache[key] = (mu, sigma, nu)
        return mu, sigma, nu

    def noise_floor(self, rng):
        """How much can a meaningless piece gain by luck? Real columns with their rows shuffled are offered
        to the empty model and scored on the selection events, as any piece would be. After the regularised
        self-improvement paper: the acceptance threshold comes from measurement, not from a chosen number.
        Two classes are measured apart. Event-level placebos shuffle rows. Person-level placebos give each
        person another person's traits: they stay constant within a person, so where people differ in level
        they can gain by luck far more than an event-level column can."""
        base = self.forecast([])
        out = {}
        for cls in ("event", "person"):
            blocks = [b for k, b in self.B.items() if b.shape[1] and ((k == "traits") == (cls == "person"))]
            gains = []
            for i in range(N_PLACEBO if blocks else 0):
                b = blocks[i % len(blocks)]
                if cls == "person":
                    self.extra = b[np.searchsorted(self.pidx, np.arange(self.P))][rng.permutation(self.P)][self.pidx]
                else:
                    self.extra = b[rng.permutation(self.n)]
                fc = self.forecast([])
                self.extra = None
                gains.append(self.compare(fc, base, self.S, self.groupA, boot=False)[0])
            g = np.array(gains) if gains else np.zeros(1)
            out[cls] = {"placebo_pieces": len(gains), "gain_95": round(float(np.percentile(g, 95)), 5),
                        "gain_max": round(float(g.max()), 5), "gain_median": round(float(np.median(g)), 5)}
        return out

    def rent(self, *names):
        """What a piece must gain: the fixed rent, or the measured noise floor of its class if that is higher."""
        cls = "person" if any(n in PERSON_CLASS for n in names) else "event"
        return max(MIN_GAIN, self.floor[cls]["gain_95"])

    # ------------------------------------------------------------ scoring
    def per_person(self, fc, mask, people):
        mu, sigma, nu = fc
        use = mask[:, None] & self.obs & people[self.pidx][:, None]
        err = self.Z0 - mu
        point = 0.5 * (LOG2PI + 2 * np.log(sigma) + (err / sigma) ** 2)
        heavy = np.isfinite(nu)
        if heavy.any():
            point[:, heavy] = -t_logpdf(err[:, heavy], sigma[:, heavy], nu[heavy][None, :])
        nll = np.where(use, point, 0.0).sum(1)
        out = np.zeros((4, self.P))
        np.add.at(out[0], self.pidx, nll)
        np.add.at(out[1], self.pidx, use.sum(1))
        np.add.at(out[2], self.pidx, np.where(use, err ** 2, 0.0).sum(1))
        np.add.at(out[3], self.pidx, np.where(use, self.Z0 ** 2, 0.0).sum(1))
        return out

    def compare(self, new, old, mask, people, boot=True):
        """Gain of new over old in nats per forecast, and how often it is positive when people are resampled."""
        a, b = self.per_person(new, mask, people), self.per_person(old, mask, people)
        idx = np.where(a[1] > 0)[0]
        gain = float((b[0, idx].sum() - a[0, idx].sum()) / a[1, idx].sum())
        if not boot:
            return gain, None
        d = self.rng.integers(0, len(idx), (N_BOOT, len(idx)))
        g = (b[0, idx][d].sum(1) - a[0, idx][d].sum(1)) / a[1, idx][d].sum(1)
        return gain, float((g > 0).mean())

    def scores(self, fc, mask, people):
        s = self.per_person(fc, mask, people)
        null = self.per_person(self.forecast([]), mask, people)
        n = max(s[1].sum(), 1)
        return {"nats_gained": round(float((null[0].sum() - s[0].sum()) / n), 4),
                "skill": round(float(1 - s[2].sum() / max(s[3].sum(), 1e-9)), 4), "forecasts": int(n)}

    # ------------------------------------------------------------ the growth loop
    def need(self, name):
        return self.prior.get(name, MIN_PROB)

    def grow(self, max_rounds=20, verbose=False):
        A = self.groupA
        champion = []
        for rnd in range(1, max_rounds + 1):
            cur = self.forecast(champion)
            trials = []
            for name, (_, needs, kind) in PIECES.items():
                if name in champion or any(n not in champion for n in needs) or kind == "remainder":
                    continue
                cand = self.forecast(champion + [name])
                gain, prob = self.compare(cand, cur, self.S, A)
                ok = gain >= self.rent(name) and prob >= self.need(name)
                if ok and kind == "gain":
                    g2, p2 = self.compare(cand, self.forecast(champion + [name], placebo=True), self.S, A)
                    self.ledger.append({"round": rnd, "move": "placebo test", "pieces": [name], "gain": round(g2, 4),
                                        "prob": round(p2, 3), "accepted": bool(g2 >= self.rent(name) and p2 >= MIN_PROB)})
                    ok = g2 >= self.rent(name) and p2 >= MIN_PROB
                trials.append((gain, prob, ok, [name]))
                self.ledger.append({"round": rnd, "move": "add", "pieces": [name], "gain": round(gain, 4),
                                    "prob": round(prob, 3), "accepted": False})
            admissible = [t for t in trials if t[2]]
            if not admissible and "remainder" not in champion:
                # no named piece pays: only now is the free-form remainder offered
                gain, prob = self.compare(self.forecast(champion + ["remainder"]), cur, self.S, A)
                ok = gain >= self.rent("remainder") and prob >= self.need("remainder")
                self.ledger.append({"round": rnd, "move": "add", "pieces": ["remainder"], "gain": round(gain, 4),
                                    "prob": round(prob, 3), "accepted": False})
                if ok:
                    admissible.append((gain, prob, ok, ["remainder"]))
            if not admissible:
                near = sorted(trials, key=lambda t: -t[0])[:5]
                for i in range(len(near)):
                    for k in range(i + 1, len(near)):
                        pair = near[i][3] + near[k][3]
                        gain, prob = self.compare(self.forecast(champion + pair), cur, self.S, A)
                        ok = gain >= 2 * self.rent(*pair) and prob >= max(MIN_PROB, 0.95)
                        self.ledger.append({"round": rnd, "move": "add pair", "pieces": pair, "gain": round(gain, 4),
                                            "prob": round(prob, 3), "accepted": False})
                        if ok:
                            admissible.append((gain, prob, ok, pair))
                if not admissible:
                    break
            gain, prob, _, pieces = max(admissible, key=lambda t: t[0])
            champion = champion + pieces
            for row in reversed(self.ledger):
                if row["round"] == rnd and row["pieces"] == pieces and row["move"].startswith("add"):
                    row["accepted"] = True
                    break
            if verbose:
                print(f"  round {rnd}: + {pieces}  gain {gain:.4f} nats  prob {prob:.2f}")
        changed = True
        while changed and champion:
            changed = False
            for name in list(champion):
                if any(name in PIECES[c][1] for c in champion):
                    continue
                rest = [c for c in champion if c != name]
                gain, prob = self.compare(self.forecast(champion), self.forecast(rest), self.S, A)
                keep = gain >= self.rent(name) and prob >= MIN_PROB
                self.ledger.append({"round": "prune", "move": "remove", "pieces": [name], "gain": round(gain, 4),
                                    "prob": round(prob, 3), "accepted": not keep})
                if not keep:
                    champion, changed = rest, True
                    if verbose:
                        print(f"  prune: - {name}  (its gain was {gain:.4f}, prob {prob:.2f})")
                    break
        return champion

    # ------------------------------------------------------------ after the loop
    def bank(self, j):
        every = [c for c, v in PIECES.items() if v[2] == "linear"]
        return self.linear(every, j)

    def critic(self, champion):
        """Can a flexible model predict the champion's standardised errors from everything on the bench?"""
        mu, sigma, _ = self.forecast(champion)
        num = den = 0.0
        for j in range(self.R):
            rows = (self.L | self.S) & self.obs[:, j] & self.A
            X, r, g = self.bank(j)[rows], ((self.Z0 - mu) / sigma)[rows, j], self.pidx[rows]
            out = np.zeros(len(r))
            for a, b in GroupKFold(4).split(X, r, g):
                out[b] = HistGradientBoostingRegressor(max_iter=120, learning_rate=0.05, max_depth=3,
                                                       min_samples_leaf=20, random_state=0).fit(X[a], r[a]).predict(X[b])
            num += ((r - out) ** 2).sum()
            den += ((r - r.mean()) ** 2).sum()
        return round(float(1 - num / den), 4)

    def free_form(self):
        """Another species: boosted trees on the whole bench, with a per-channel spread."""
        mu = np.zeros((self.n, self.R))
        sig = np.ones((self.n, self.R))
        for j in range(self.R):
            X = self.bank(j)
            fit = lambda rows: HistGradientBoostingRegressor(max_iter=200, learning_rate=0.05, max_depth=3,
                                                             min_samples_leaf=20, random_state=0).fit(X[rows], self.Z[rows, j])
            mu[:, j] = fit(self.L & self.obs[:, j] & self.A).predict(X)
            cal = self.C & self.obs[:, j] & self.A
            sig[:, j] = max(np.sqrt(np.mean((self.Z[cal, j] - fit(self.L1 & self.obs[:, j] & self.A).predict(X[cal])) ** 2)), 1e-3)
        return mu, sig, np.full(self.R, np.inf)

    def coverage(self, fc, people, level=0.80):
        mu, sigma, nu = fc
        use = self.E[:, None] & self.obs & people[self.pidx][:, None]
        width = np.where(np.isfinite(nu), student_t.ppf(0.5 + level / 2, np.where(np.isfinite(nu), nu, 5.0)), 1.2816 if level == 0.80 else
                         float(student_t.ppf(0.5 + level / 2, 1e9)))
        return round(float((np.abs(self.Z0 - mu) <= width[None, :] * sigma)[use].mean()), 3) if use.any() else None

    def level_table(self, champion):
        """Same champion with the personal level forced to each form: how many shared traits are enough?"""
        base = [c for c in champion if c not in LEVEL_ORDER]
        out = {}
        for name, extra in (("none", []), ("one shared trait", ["level_rank1"]),
                            ("two shared traits", ["level_rank2"]), ("one number per channel", ["level_full"])):
            fc = self.forecast(base + extra)
            out[name] = {"select": self.scores(fc, self.S, self.groupA)["nats_gained"],
                         "exam": self.scores(fc, self.E, self.groupA)["nats_gained"]}
        return out

    def run(self, verbose=False):
        champion = self.grow(verbose=verbose)
        A, Bp = self.groupA, ~self.groupA
        fc = self.forecast(champion)
        per = {}
        for j, ch in enumerate(self.channels):
            use = self.E & self.obs[:, j] & self.A
            e, b = ((self.Z0[use, j] - fc[0][use, j]) ** 2).sum(), (self.Z0[use, j] ** 2).sum()
            per[ch] = round(float(1 - e / b), 3) if b > 0 else None
        free = self.free_form()
        return {"champion": champion, "families": sorted({PIECES[c][0] for c in champion}),
                "leaks_found": self.leaks,
                "selection": self.scores(fc, self.S, A),
                "exam_seen_people": self.scores(fc, self.E, A),
                "exam_new_people": self.scores(fc, self.E, Bp) if Bp.any() else None,
                "exam_free_form": self.scores(free, self.E, A),
                "exam_skill_per_channel": per,
                "coverage_80": self.coverage(fc, A), "coverage_50": self.coverage(fc, A, 0.50),
                "coverage_95": self.coverage(fc, A, 0.95),
                "tail_weight": [None if not np.isfinite(v) else float(v) for v in fc[2]],
                "noise_floor": self.floor,
                "rent_charged": {"event-level pieces": round(float(self.rent("load")), 5),
                                 "person-level pieces": round(float(self.rent("traits")), 5)},
                "critic_leftover": self.critic(champion),
                "personal_level_forms": self.level_table(champion),
                "people": [int(A.sum()), int(Bp.sum())], "events": int(self.n),
                "ledger": self.ledger}


def summary(res):
    return {k: v for k, v in res.items() if k != "ledger"}


if __name__ == "__main__":
    print(json.dumps({k: v[0] for k, v in PIECES.items()}, indent=1))
