"""Growth harness v0: grow a model of a person, one piece at a time, and stop when the data stops paying.

The idea
  Nobody knows the right architecture for a whole-person health model. So do not pick one.
  Start from the emptiest model (each person is their own average) and let a loop add pieces.
  A piece stays only if it improves forecasts on data the loop did not fit, by more than noise.
  When no piece helps, a separate critic hunts for anything predictable left in the errors.
  The final exam uses days, and people, that the loop never saw.

What is fixed here and what is open
  Fixed: the task (forecast every stream one step ahead from the past and from actions),
         the splits, the acceptance rule, the checks.
  Open:  the list of pieces (COMPONENTS). Adding a new kind of piece is one function.
         A person or a language model can propose pieces; the harness is the judge.

Rules borrowed from work on self-improving systems (RRSI, Google Research, 2026), adapted:
  - search on one split, select on a second, examine on a third that is never reused
  - a noise floor: a gain must survive resampling of people
  - rent: every piece must pay a minimum gain to stay
  - pruning: pieces that stop paying are removed
  - a ledger keeps every attempt, including the failures
  - a leak check: no piece may see the future
Added here:
  - a placebo control: a personal piece must beat the same piece with the people swapped, so that
    extra capacity alone cannot pass as personalisation

World format (see worlds.py):  Y [people, days, streams], U [people, days, actions], week [people, days].
Y[t] is forecast from Y[<t] and U[<t]; U[t-1] is what the person did just before Y[t] was measured.
"""
import json
import warnings

import numpy as np
from sklearn.ensemble import HistGradientBoostingRegressor
from sklearn.linear_model import Ridge, RidgeCV
from sklearn.model_selection import GroupKFold

warnings.filterwarnings("ignore")
ALPHAS = np.logspace(-1, 4, 11)
MIN_GAIN = 0.002        # rent: skill a piece must add on the selection split
MIN_PROB = 0.90         # noise floor: share of people-resamples in which the gain is positive
N_BOOT = 400


# ------------------------------------------------------------------ causal building blocks
def lag(x, k):
    out = np.full_like(x, np.nan)
    out[:, k:] = x[:, :-k]
    return out


def ema(x, half):
    """Running average up to and including day t, skipping missing days."""
    a = 0.5 ** (1.0 / half)
    out = np.zeros_like(x)
    s = np.zeros(x[:, 0].shape)
    w = np.zeros(x[:, 0].shape)
    for t in range(x.shape[1]):
        v = x[:, t]
        ok = ~np.isnan(v)
        s = a * s + np.where(ok, v, 0.0)
        w = a * w + ok
        out[:, t] = np.where(w > 0, s / np.maximum(w, 1e-9), 0.0)
    return out


def z0(x):
    return np.nan_to_num(x, nan=0.0)


def others(x, j):
    return np.delete(x, j, axis=2)


# Each piece: (family, prerequisites, function(cache, j) -> features [people, days, columns] for stream j)
COMPONENTS = {
    "ar1":        ("own memory", [], lambda c, j: c["Z1"][:, :, j:j + 1]),
    "lag2":       ("own memory", [], lambda c, j: c["Z2"][:, :, j:j + 1]),
    "lag7":       ("own memory", [], lambda c, j: c["Z7"][:, :, j:j + 1]),
    "ema3":       ("own memory", [], lambda c, j: c["E3"][:, :, j:j + 1]),
    "ema14":      ("own memory", [], lambda c, j: c["E14"][:, :, j:j + 1]),
    "cross1":     ("coupling", [], lambda c, j: others(c["Z1"], j)),
    "cross_ema7": ("coupling", [], lambda c, j: others(c["E7"], j)),
    "act":        ("action", [], lambda c, j: c["U1"]),
    "act_lag2":   ("delayed action", [], lambda c, j: c["U2"]),
    "act_ema7":   ("delayed action", [], lambda c, j: c["UE7"]),
    "inter":      ("state-dependent response", ["act"], lambda c, j: c["Z1"][:, :, j:j + 1] * c["U1"]),
    "sq":         ("nonlinear", [], lambda c, j: np.concatenate([c["Z1"][:, :, j:j + 1] ** 2, c["U1"] ** 2], axis=2)),
    "week":       ("weekly rhythm", [], lambda c, j: c["W"]),
    "personal":   ("personal slopes", [], None),          # handled in fit(): each person's own correction
}
FAMILIES = sorted({v[0] for v in COMPONENTS.values()})


def build_cache(Z, U, week):
    """Everything a piece may look at. Entry t uses only days before t."""
    c = {"Z1": z0(lag(Z, 1)), "Z2": z0(lag(Z, 2)), "Z7": z0(lag(Z, 7)),
         "E3": z0(lag(ema(Z, 3), 1)), "E7": z0(lag(ema(Z, 7), 1)), "E14": z0(lag(ema(Z, 14), 1)),
         "U1": z0(lag(U, 1)), "U2": z0(lag(U, 2)), "UE7": z0(lag(ema(U, 7), 1))}
    W = np.zeros(week.shape + (6,))
    for d in range(6):
        W[:, :, d] = week == d                       # the day of the week is known in advance
    c["W"] = W
    return c


def leak_check(Z, U, week, rng):
    """Scramble everything from day t0 on. Features for days up to t0 must not change."""
    t0 = Z.shape[1] // 2
    Z2, U2 = Z.copy(), U.copy()
    Z2[:, t0:] = rng.normal(size=Z2[:, t0:].shape)
    U2[:, t0:] = rng.normal(size=U2[:, t0:].shape)
    a, b = build_cache(Z, U, week), build_cache(Z2, U2, week)
    bad = []
    for name, (_, _, fn) in COMPONENTS.items():
        if fn is None:
            continue
        for j in (0, Z.shape[2] - 1):
            if not np.allclose(fn(a, j)[:, :t0 + 1], fn(b, j)[:, :t0 + 1]):
                bad.append(name)
    return sorted(set(bad))


# ------------------------------------------------------------------ data preparation
class Arena:
    def __init__(self, world, seed=0, frac_people=0.75):
        rng = np.random.default_rng(seed)
        Y, U = world["Y"].astype(float), world["U"].astype(float)
        P, T, M = Y.shape
        self.names, self.P, self.T, self.M = world["streams"], P, T, M
        L, S, E = (np.zeros((P, T), bool) for _ in range(3))
        for p in range(P):
            seen = np.where(~np.isnan(Y[p]).all(axis=1))[0]
            if len(seen) < 20:
                continue
            a, b = seen[0], seen[-1] + 1
            n = b - a
            L[p, a:a + n // 2] = True
            S[p, a + n // 2:a + (3 * n) // 4] = True
            E[p, a + (3 * n) // 4:b] = True
        self.L, self.S, self.E = L, S, E
        Yl = np.where(L[:, :, None], Y, np.nan)
        enough = (~np.isnan(Yl)).sum(axis=1) >= 8            # a baseline needs at least 8 learning days
        with np.errstate(all="ignore"):
            mu = np.where(enough, np.nanmean(Yl, axis=1), np.nan)
        sd = np.sqrt(np.nanmean((Yl - mu[:, None, :]) ** 2, axis=(0, 1)))
        self.Z = (Y - mu[:, None, :]) / sd
        Ul = np.where(L[:, :, None], U, np.nan)
        with np.errstate(all="ignore"):
            umu = np.nan_to_num(np.nanmean(Ul, axis=1), nan=0.0)
        usd = np.sqrt(np.nanmean((Ul - umu[:, None, :]) ** 2, axis=(0, 1)))
        self.Uz = (U - umu[:, None, :]) / np.where(usd > 0, usd, 1.0)
        self.week = world["week"]
        self.cache = build_cache(self.Z, self.Uz, self.week)
        self.obs = ~np.isnan(self.Z)
        order = rng.permutation(P)
        self.groupA = np.zeros(P, bool)
        self.groupA[order[:int(round(P * frac_people))]] = True   # the loop only ever sees group A
        self.leaks = leak_check(self.Z, self.Uz, self.week, rng)
        self.rng = rng
        self.ledger = []

    # -------------------------------------------------------------- one model
    def design(self, comps, j):
        blocks = [COMPONENTS[c][2](self.cache, j) for c in comps if COMPONENTS[c][2] is not None]
        if not blocks:
            return np.zeros((self.P, self.T, 0))
        return np.concatenate(blocks, axis=2)

    def fit(self, comps, placebo=False):
        """Shared weights from group A's learning days. Returns forecasts for every person and day.
        placebo=True gives each person someone else's personal correction (see grow)."""
        pred = np.zeros((self.P, self.T, self.M))
        for j in range(self.M):
            X = self.design(comps, j)
            if X.shape[2] == 0:
                continue
            rows = self.L & self.obs[:, :, j] & self.groupA[:, None]
            m = RidgeCV(alphas=ALPHAS).fit(X[rows], self.Z[:, :, j][rows])
            pred[:, :, j] = m.predict(X.reshape(-1, X.shape[2])).reshape(self.P, self.T)
            pred[:, :, j] += self.recentre(pred[:, :, j], j)
            if "personal" in comps:
                pred[:, :, j] += self.personal(X, j, pred[:, :, j], placebo=placebo)
        return pred

    def recentre(self, shared, j):
        """Part of the personal baseline: over a person's learning days the forecast must average to
        their own average. Found by the known-answer test, where this constant passed as 'personal slopes'."""
        rows = self.L & self.obs[:, :, j]
        resid = np.where(rows, self.Z[:, :, j] - shared, 0.0)
        n = rows.sum(axis=1)
        return (np.where(n >= 8, resid.sum(axis=1) / np.maximum(n, 1), 0.0))[:, None] * np.ones((1, self.T))

    def personal(self, X, j, shared, placebo=False):
        """Each person's own correction to the shared forecast, from their own learning days.
        The placebo version applies another person's correction: the same extra capacity, nothing personal."""
        resid = self.Z[:, :, j] - shared
        people = []
        for p in range(self.P):
            t = np.where(self.L[p] & self.obs[p, :, j])[0]
            if len(t) >= 20:
                people.append((p, t))
        best, best_err = None, np.inf
        for alpha in (10.0, 30.0, 100.0, 300.0, 1000.0):       # one strength for everyone, chosen inside learning days
            err = 0.0
            for p, t in people:
                k = int(len(t) * 0.7)
                m = Ridge(alpha=alpha, fit_intercept=False).fit(X[p, t[:k]], resid[p, t[:k]])
                err += ((resid[p, t[k:]] - m.predict(X[p, t[k:]])) ** 2).sum()
            if err < best_err:
                best, best_err = alpha, err
        out = np.zeros((self.P, self.T))
        for i, (p, t) in enumerate(people):
            m = Ridge(alpha=best, fit_intercept=False).fit(X[p, t], resid[p, t])
            target = people[(i + 1 + len(people) // 2) % len(people)][0] if placebo else p
            out[target] = m.predict(X[target])
        return out

    # -------------------------------------------------------------- scoring
    def errors(self, pred, mask, people):
        """Per person: squared error of the forecast, and of the person's own average."""
        use = mask[:, :, None] & self.obs & people[:, None, None]
        e = np.where(use, (z0(self.Z) - pred) ** 2, 0.0).sum(axis=(1, 2))
        b = np.where(use, z0(self.Z) ** 2, 0.0).sum(axis=(1, 2))
        return e, b

    def skill(self, pred, mask, people):
        e, b = self.errors(pred, mask, people)
        return float(1 - e.sum() / b.sum())

    def compare(self, pred_new, pred_old, mask, people):
        """Gain of new over old, and how often the gain is positive when people are resampled."""
        en, b = self.errors(pred_new, mask, people)
        eo, _ = self.errors(pred_old, mask, people)
        idx = np.where(b > 0)[0]
        gain = float((eo[idx].sum() - en[idx].sum()) / b[idx].sum())
        draws = self.rng.integers(0, len(idx), (N_BOOT, len(idx)))
        g = (eo[idx][draws].sum(1) - en[idx][draws].sum(1)) / b[idx][draws].sum(1)
        return gain, float((g > 0).mean())

    # -------------------------------------------------------------- the growth loop
    def grow(self, max_rounds=20, verbose=False):
        A = self.groupA
        champion, pred = [], np.zeros((self.P, self.T, self.M))
        for rnd in range(1, max_rounds + 1):
            trials = []
            for name, (_, needs, _) in COMPONENTS.items():
                if name in champion or any(n not in champion for n in needs):
                    continue
                cand = self.fit(champion + [name])
                gain, prob = self.compare(cand, pred, self.S, A)
                ok = gain >= MIN_GAIN and prob >= MIN_PROB
                if ok and name == "personal":
                    # placebo control: the piece must beat the same piece with the people swapped
                    g2, p2 = self.compare(cand, self.fit(champion + [name], placebo=True), self.S, A)
                    self.ledger.append({"round": rnd, "move": "placebo test", "pieces": [name], "gain": round(g2, 4),
                                        "prob": round(p2, 3), "accepted": bool(g2 >= MIN_GAIN and p2 >= MIN_PROB)})
                    ok = g2 >= MIN_GAIN and p2 >= MIN_PROB
                trials.append((gain, prob, ok, [name], cand))
                self.ledger.append({"round": rnd, "move": "add", "pieces": [name], "gain": round(gain, 4),
                                    "prob": round(prob, 3), "accepted": False})
            admissible = [t for t in trials if t[2]]
            if not admissible:
                # stalled: allow one coordinated move of two pieces that nearly made it alone
                near = sorted(trials, key=lambda t: -t[0])[:5]
                for a in range(len(near)):
                    for b in range(a + 1, len(near)):
                        pair = near[a][3] + near[b][3]
                        cand = self.fit(champion + pair)
                        gain, prob = self.compare(cand, pred, self.S, A)
                        ok = gain >= 2 * MIN_GAIN and prob >= MIN_PROB
                        self.ledger.append({"round": rnd, "move": "add pair", "pieces": pair, "gain": round(gain, 4),
                                            "prob": round(prob, 3), "accepted": False})
                        if ok:
                            admissible.append((gain, prob, ok, pair, cand))
                if not admissible:
                    break
            gain, prob, _, pieces, cand = max(admissible, key=lambda t: t[0])
            champion, pred = champion + pieces, cand
            for row in reversed(self.ledger):
                if row["round"] == rnd and row["pieces"] == pieces:
                    row["accepted"] = True
                    break
            if verbose:
                print(f"  round {rnd}: + {pieces}  gain {gain:.4f}  prob {prob:.2f}  skill {self.skill(pred, self.S, A):.4f}")
        # pruning: a piece that no longer pays rent is removed
        changed = True
        while changed and champion:
            changed = False
            for name in list(champion):
                if any(name in COMPONENTS[c][1] for c in champion):
                    continue                                   # something else depends on it
                rest = [c for c in champion if c != name]
                without = self.fit(rest)
                gain, prob = self.compare(pred, without, self.S, A)
                keep = gain >= MIN_GAIN and prob >= MIN_PROB
                self.ledger.append({"round": "prune", "move": "remove", "pieces": [name], "gain": round(gain, 4),
                                    "prob": round(prob, 3), "accepted": not keep})
                if not keep:
                    champion, pred, changed = rest, without, True
                    if verbose:
                        print(f"  prune: - {name}  (its gain was {gain:.4f}, prob {prob:.2f})")
                    break
        return champion, pred

    # -------------------------------------------------------------- after the loop
    def axes_needed(self, pred):
        """Squeeze the forecast through k directions. How small can k be before skill drops?"""
        A = self.groupA
        rows = (self.L & A[:, None]).reshape(-1)
        flat = pred.reshape(-1, self.M)
        if not np.any(flat[rows]):
            return 0, []
        _, _, vt = np.linalg.svd(flat[rows] - flat[rows].mean(0), full_matrices=False)
        full = self.skill(pred, self.S, A)
        curve = []
        for k in range(1, self.M + 1):
            proj = (flat @ vt[:k].T @ vt[:k]).reshape(pred.shape)
            curve.append(round(self.skill(proj, self.S, A), 4))
        k = next(i + 1 for i, s in enumerate(curve) if s >= full - MIN_GAIN)
        return k, curve

    def bank(self, j):
        blocks = [fn(self.cache, j) for _, _, fn in COMPONENTS.values() if fn is not None]
        blocks += [z0(lag(self.Z, k))[:, :, j:j + 1] for k in (3, 4, 5, 6)]
        return np.concatenate(blocks, axis=2)

    def critic(self, pred):
        """A flexible model tries to predict the champion's errors from everything on the bench.
        Near zero means nothing visible is left. Clearly above zero means a piece is missing."""
        A = self.groupA
        num = den = 0.0
        per = {}
        for j in range(self.M):
            rows = (self.L | self.S) & self.obs[:, :, j] & A[:, None]
            X = self.bank(j)[rows]
            r = (self.Z[:, :, j] - pred[:, :, j])[rows]
            g = np.broadcast_to(np.arange(self.P)[:, None], (self.P, self.T))[rows]
            out = np.zeros(len(r))
            for a, b in GroupKFold(4).split(X, r, g):
                m = HistGradientBoostingRegressor(max_iter=120, learning_rate=0.05, max_depth=3,
                                                  min_samples_leaf=40, random_state=0).fit(X[a], r[a])
                out[b] = m.predict(X[b])
            e, v = ((r - out) ** 2).sum(), ((r - r.mean()) ** 2).sum()
            per[self.names[j]] = round(float(1 - e / v), 4)
            num, den = num + e, den + v
        return round(float(1 - num / den), 4), per

    def free_form(self):
        """A different species for comparison: boosted trees on the whole bench, no structure imposed."""
        pred = np.zeros((self.P, self.T, self.M))
        for j in range(self.M):
            X = self.bank(j)
            rows = self.L & self.obs[:, :, j] & self.groupA[:, None]
            m = HistGradientBoostingRegressor(max_iter=200, learning_rate=0.05, max_depth=3,
                                              min_samples_leaf=40, random_state=0).fit(X[rows], self.Z[:, :, j][rows])
            pred[:, :, j] = m.predict(X.reshape(-1, X.shape[2])).reshape(self.P, self.T)
        return pred

    def coverage(self, pred, people):
        """Honest uncertainty: do 80% intervals built on learning days hold 80% of exam days?"""
        hit = n = 0
        for j in range(self.M):
            rows = self.L & self.obs[:, :, j] & self.groupA[:, None]
            sd = np.std((self.Z[:, :, j] - pred[:, :, j])[rows])
            ex = self.E & self.obs[:, :, j] & people[:, None]
            hit += (np.abs((self.Z[:, :, j] - pred[:, :, j])[ex]) <= 1.2816 * sd).sum()
            n += ex.sum()
        return round(float(hit / max(n, 1)), 3)

    def run(self, verbose=False):
        champion, pred = self.grow(verbose=verbose)
        A, B = self.groupA, ~self.groupA
        k, curve = self.axes_needed(pred)
        left, left_per = self.critic(pred)
        free = self.free_form()
        per_stream = {}
        for j, n in enumerate(self.names):
            use = self.E[:, :, None] & self.obs & A[:, None, None]
            use[:, :, [i for i in range(self.M) if i != j]] = False
            e = np.where(use, (z0(self.Z) - pred) ** 2, 0.0).sum()
            b = np.where(use, z0(self.Z) ** 2, 0.0).sum()
            per_stream[n] = round(float(1 - e / b), 3) if b > 0 else None
        return {
            "champion": champion,
            "families": sorted({COMPONENTS[c][0] for c in champion}),
            "leaks_found": self.leaks,
            "selection_skill": round(self.skill(pred, self.S, A), 4),
            "exam_skill_seen_people": round(self.skill(pred, self.E, A), 4),
            "exam_skill_new_people": round(self.skill(pred, self.E, B), 4) if B.any() else None,
            "exam_skill_free_form": round(self.skill(free, self.E, A), 4),
            "exam_skill_per_stream": per_stream,
            "axes_needed": k, "skill_by_axes": curve,
            "critic_leftover": left, "critic_leftover_per_stream": left_per,
            "coverage_80": self.coverage(pred, A),
            "people": [int(A.sum()), int(B.sum())],
            "ledger": self.ledger,
        }


def summary(res):
    keep = ("champion", "families", "selection_skill", "exam_skill_seen_people", "exam_skill_new_people",
            "exam_skill_free_form", "axes_needed", "critic_leftover", "coverage_80", "leaks_found", "people")
    return {k: res[k] for k in keep}


if __name__ == "__main__":
    print(json.dumps({"pieces": {k: v[0] for k, v in COMPONENTS.items()}}, indent=1))
