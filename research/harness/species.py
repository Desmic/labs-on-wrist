"""Other kinds of model, judged by the same exam as the grown one.

The growth loop searches one family (pieces added to a shared linear forecast). A different kind of
model may simply be better. Any function here takes an Arena and returns forecasts for every person
and day, using only group A's learning days. Add a species by adding a function to SPECIES.
"""
import numpy as np
from sklearn.neighbors import KNeighborsRegressor
from sklearn.preprocessing import StandardScaler


def memory(arena, k=50):
    """No equations: find the most similar past situations, from anyone, and average what followed."""
    pred = np.zeros((arena.P, arena.T, arena.M))
    for j in range(arena.M):
        X = arena.bank(j)
        rows = arena.L & arena.obs[:, :, j] & arena.groupA[:, None]
        sc = StandardScaler().fit(X[rows])
        m = KNeighborsRegressor(n_neighbors=min(k, int(rows.sum()) - 1), weights="distance")
        m.fit(sc.transform(X[rows]), arena.Z[:, :, j][rows])
        pred[:, :, j] = m.predict(sc.transform(X.reshape(-1, X.shape[2]))).reshape(arena.P, arena.T)
    return pred


def yesterday(arena):
    """Tonight will be like last night."""
    return arena.cache["Z1"].copy()


SPECIES = {"memory": memory, "yesterday": yesterday}
