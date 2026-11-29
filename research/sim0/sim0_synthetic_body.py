"""Simulation 0: a synthetic-body bench for the personal health world model.

Everything here is invented. The point is a world where the truth is known, so
we can ask what a study design or a model can and cannot recover before any
real data exists.

The synthetic person
--------------------
Hidden state z (4 axes), one value per day:
  axis 0  fast    (settles in about a day)
  axis 1  medium  (about 4 days)
  axis 2  illness (about 2 weeks, driven by rare events)
  axis 3  slow    (about 200 days, "fitness")
Actions u (3 per day): sleep deviation, exercise load, illness onset.
Dynamics:      z[t+1] = A z[t] + B_p u[t] + noise      (B_p differs by person)
Observations:  y[t] = C z[t] + person offset + sensor noise   (14 streams)

Run:  python3 sim0_synthetic_body.py
"""
import numpy as np

K, U, M = 4, 3, 14
AR = np.array([0.35, 0.78, 0.93, 0.995])          # per-axis persistence per day
B = np.array([[-0.8, 0.6, 0.0],                    # sleep, exercise, illness -> axis 0
              [-0.5, 0.4, 0.3],                    # -> axis 1
              [0.0, 0.0, 2.5],                     # -> axis 2
              [0.0, 0.03, 0.0]])                   # -> axis 3 (exercise slowly builds it)
Q = np.sqrt(1 - AR ** 2) * np.array([0.7, 0.7, 0.4, 1.0])   # process noise sd


def make_sensors(rng):
    """14 streams: each loads on one or two axes. Three noise tiers."""
    C = np.zeros((M, K))
    for m in range(M):
        main = m % K
        C[m, main] = rng.uniform(0.7, 1.2)
        if rng.random() < 0.5:
            C[m, rng.integers(K)] += rng.uniform(0.2, 0.5)
    noise = np.array([0.3] * 4 + [0.8] * 7 + [1.2] * 3)   # reference, consumer, self-report
    return C, noise


def simulate(rng, C, noise, n_people, n_days, het=0.3, offset_sd=1.0, burn=400):
    """Return y (people, days, M), u (people, days, U), z (people, days, K)."""
    Y, Uu, Z = [], [], []
    for _ in range(n_people):
        Bp = B * (1 + het * rng.standard_normal(B.shape))
        offset = offset_sd * rng.standard_normal(M)
        z = rng.standard_normal(K) * np.array([0.7, 0.7, 0.4, 1.0])
        T = burn + n_days
        u = np.zeros((T, U))
        u[:, 0] = rng.standard_normal(T)
        u[:, 1] = rng.standard_normal(T)
        u[:, 2] = (rng.random(T) < 0.02).astype(float)
        zs = np.zeros((T, K))
        for t in range(T):
            zs[t] = z
            z = AR * z + Bp @ u[t] + Q * rng.standard_normal(K)
        y = zs @ C.T + offset + noise * rng.standard_normal((T, M))
        Y.append(y[burn:]); Uu.append(u[burn:]); Z.append(zs[burn:])
    return np.array(Y), np.array(Uu), np.array(Z)


def n_axes(X, rng, n_perm=40):
    """Parallel analysis: count eigenvalues above the 95th percentile of shuffled data."""
    X = (X - X.mean(0)) / (X.std(0) + 1e-9)
    ev = np.linalg.eigvalsh(np.corrcoef(X.T))[::-1]
    null = np.zeros((n_perm, X.shape[1]))
    for i in range(n_perm):
        Xp = np.column_stack([rng.permutation(X[:, j]) for j in range(X.shape[1])])
        null[i] = np.linalg.eigvalsh(np.corrcoef(Xp.T))[::-1]
    return int((ev > np.percentile(null, 95, axis=0)).sum())


def ridge(X, Y, lam, prior=None):
    """Ridge regression, optionally shrunk toward a prior weight matrix."""
    d = X.shape[1]
    W0 = np.zeros((d, Y.shape[1])) if prior is None else prior
    return W0 + np.linalg.solve(X.T @ X + lam * np.eye(d), X.T @ (Y - X @ W0))


def exp_axes(rng, reps=20):
    print("\nEXPERIMENT 1: how many of the 4 true axes does the data reveal?")
    print("Within one person (each person centred on their own mean), 4 people:")
    for days in (14, 28, 84, 168, 365, 730):
        ks = []
        for _ in range(reps):
            C, noise = make_sensors(rng)
            Y, _, _ = simulate(rng, C, noise, 4, days)
            ks.append(n_axes(np.concatenate([y - y.mean(0) for y in Y]), rng))
        print(f"  {days:4d} days: axes found = {np.mean(ks):.1f}")
    print("Between people (300 people, 7-day average each):")
    for label, off in (("calibrated devices, no personal offset", 0.0),
                       ("uncalibrated, personal offsets left in", 1.0)):
        ks = []
        for _ in range(reps):
            C, noise = make_sensors(rng)
            Y, _, _ = simulate(rng, C, noise, 300, 7, offset_sd=off)
            ks.append(n_axes(Y.mean(1), rng))
        print(f"  {label}: axes found = {np.mean(ks):.1f}")


def exp_predict(rng, reps=15, n_people=8):
    """Next-day prediction. Skill = 1 - error / error of predicting the person's own mean.
    0 means no better than the personal mean; 1 would be perfect."""
    print("\nEXPERIMENT 2: next-day prediction skill on held-out days (0 = personal mean, 1 = perfect)")
    print("  days  het   yesterday  personal  personal+actions  pooled+actions  pooled-then-personal")
    for het in (0.2, 0.8):
        for days in (28, 84, 168, 365):
            out = np.zeros(5)
            for _ in range(reps):
                C, noise = make_sensors(rng)
                Y, Uu, _ = simulate(rng, C, noise, n_people, days, het=het)
                split = int(days * 0.75)
                feats, targs = [], []
                for p in range(n_people):
                    yc = Y[p] - Y[p, :split].mean(0)
                    feats.append(np.column_stack([yc[:-1], Uu[p, :-1], np.ones(days - 1)]))
                    targs.append(yc[1:])
                Wpool = ridge(np.concatenate([f[:split - 1] for f in feats]),
                              np.concatenate([t[:split - 1] for t in targs]), 5.0)
                res = np.zeros((n_people, 5))
                noact = np.r_[np.arange(M), M + U]                # drop the action columns
                for p in range(n_people):
                    X, T = feats[p], targs[p]
                    Xa, Ta, Xb, Tb = X[:split - 1], T[:split - 1], X[split - 1:], T[split - 1:]
                    base = (Tb ** 2).mean(0)                      # error of the personal mean
                    preds = [Xb[:, :M],                           # yesterday's value
                             Xb[:, noact] @ ridge(Xa[:, noact], Ta, 5.0),
                             Xb @ ridge(Xa, Ta, 5.0),
                             Xb @ Wpool,
                             Xb @ ridge(Xa, Ta, 20.0, prior=Wpool)]
                    res[p] = [(1 - ((Tb - P) ** 2).mean(0) / base).mean() for P in preds]
                out += res.mean(0)
            out /= reps
            print(f"  {days:4d}  {het:.1f}   {out[0]:9.2f}  {out[1]:8.2f}  {out[2]:16.2f}  {out[3]:14.2f}  {out[4]:19.2f}")


if __name__ == "__main__":
    rng = np.random.default_rng(7)
    exp_axes(rng)
    exp_predict(rng)
