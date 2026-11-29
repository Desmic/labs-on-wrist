"""Worlds for the growth harness.

Known-answer worlds: invented bodies in which we decide which mechanisms exist. The harness passes
this test if it grows the mechanisms that were planted and none of the ones that were not.

Real world: LifeSnaps nights (see ../exam3_lifesnaps).
"""
import numpy as np

# name -> (knobs, families that must be found, families that must not be found)
KNOWN = {
    "W0 nothing but noise": (dict(kind="noise"), [],
                             ["own memory", "coupling", "action", "delayed action", "state-dependent response",
                              "nonlinear", "weekly rhythm", "personal slopes"]),
    "W1 separate streams": (dict(kind="separate"), ["own memory"],
                            ["coupling", "action", "delayed action", "state-dependent response", "nonlinear",
                             "weekly rhythm", "personal slopes"]),
    "W2 coupled, actions": (dict(kind="coupled"), ["coupling", "action"],
                            ["state-dependent response", "nonlinear", "weekly rhythm", "personal slopes"]),
    "W3 + slow, delay, weekly": (dict(kind="coupled", slow=True, delay=True, weekly=True),
                                 ["coupling", "action", "delayed action", "weekly rhythm"],
                                 ["state-dependent response", "nonlinear", "personal slopes"]),
    "W4 + state-dependent, personal": (dict(kind="coupled", state_dep=True, personal=True),
                                       ["coupling", "action", "state-dependent response", "personal slopes"],
                                       ["nonlinear", "weekly rhythm"]),
}


def make(knobs, seed, P=60, T=240, M=8, A=3, missing=0.10):
    rng = np.random.default_rng(seed)
    kind = knobs["kind"]
    base = rng.normal(0, 2.0, (P, 1, M))                      # people differ in level; the harness removes this
    U = rng.normal(size=(P, T, A))
    week = np.broadcast_to(np.arange(T) % 7, (P, T)).copy()
    if kind == "noise":
        Y = base + rng.normal(size=(P, T, M))
    elif kind == "separate":                                   # every stream has its own memory, nothing else
        ar = rng.uniform(0.4, 0.7, M)
        X = np.zeros((P, T, M))
        for t in range(1, T):
            X[:, t] = ar * X[:, t - 1] + np.sqrt(1 - ar ** 2) * rng.normal(size=(P, M))
        Y = base + X
    else:
        ar = np.array([0.3, 0.7] + ([0.97] if knobs.get("slow") else []))
        K = len(ar)
        C = np.zeros((M, K))                                   # sensors are noisy views of a few shared axes
        for m in range(M):
            ks = rng.choice(K, size=rng.integers(1, 3), replace=False)
            C[m, ks] = rng.uniform(0.6, 1.0, len(ks)) * rng.choice([-1, 1], len(ks))
        B = np.zeros((K, A))
        for k in range(K):
            B[k, rng.integers(0, A)] = rng.uniform(0.4, 0.6) * rng.choice([-1, 1])
        B[1, 0] = 0.6                                          # action 0 always drives axis 1
        gain = 1 + (1.0 * rng.normal(size=(P, K, A)) if knobs.get("personal") else 0.0)
        Bp = B[None] * gain                                    # personal: each person has their own response
        B2 = np.zeros((K, A))
        if knobs.get("delay"):
            B2[0, 1] = 0.7                                     # action 1 also acts two days later
        X = np.zeros((P, T, K))
        for t in range(1, T):
            drive = np.einsum("pka,pa->pk", Bp, U[:, t - 1])
            if knobs.get("state_dep"):                         # the response is weaker when axis 1 is already high
                drive[:, 1] = Bp[:, 1, 0] * U[:, t - 1, 0] * (1 - 0.7 * np.tanh(X[:, t - 1, 1]))
            if t >= 2:
                drive += U[:, t - 2] @ B2.T
            X[:, t] = ar * X[:, t - 1] + drive + np.sqrt(1 - ar ** 2) * rng.normal(size=(P, K))
        Y = base + X @ C.T + 0.5 * rng.normal(size=(P, T, M))
        if knobs.get("weekly"):
            w = rng.normal(0, 0.5, (7, M))
            Y = Y + w[week]
    Y[rng.random(Y.shape) < missing] = np.nan                  # some readings are missing
    return {"Y": Y, "U": U, "week": week, "streams": [f"s{m}" for m in range(M)],
            "actions": [f"a{a}" for a in range(A)]}


NIGHT = ["nremhr", "rmssd", "full_sleep_breathing_rate", "nightly_temperature", "minutesAsleep", "sleep_efficiency"]
DAY = ["steps", "very_active_minutes", "moderately_active_minutes", "lightly_active_minutes",
       "sedentary_minutes", "day_bpm", "calories"]


def lifesnaps(root, min_nights=40):
    """Night streams as Y, the day before as U. Row d of Y is the night that ends on day d,
    so U is shifted to keep the harness convention: U[t-1] precedes Y[t]."""
    import os
    import sys
    sys.path.insert(0, os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", "exam3_lifesnaps"))
    from exam3_lifesnaps import load
    d = load(root)
    d["rmssd"] = np.log(d["rmssd"])                            # Exam 3: variability behaves better on a log scale
    people = [g for _, g in d.groupby("id") if g[NIGHT[:2]].notna().all(axis=1).sum() >= min_nights]
    T = max(len(g) for g in people)
    Y = np.full((len(people), T, len(NIGHT)), np.nan)
    U = np.full((len(people), T, len(DAY)), np.nan)
    week = np.zeros((len(people), T), int)
    for i, g in enumerate(people):
        n = len(g)
        Y[i, :n] = g[NIGHT].to_numpy()
        U[i, :n] = g[DAY].to_numpy()                           # day d sits at index d; Y[d+1] is the night after it
        week[i, :n] = g["date"].dt.dayofweek.to_numpy()
    return {"Y": Y, "U": U, "week": week, "streams": NIGHT, "actions": DAY}
