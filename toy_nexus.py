"""Numerical mini-Nexus: emergent geometry from entanglement alone.

Companion to "The Nexus Principle" (Sec. 3). Pipeline:
  1. Exact ground state of a transverse-field Ising ring (N qubits).
  2. Pairwise mutual information I(i:j)  ->  informational distance
         d(i,j) = -xi * ln( I(i:j) / I0 )          (Def. 3.2 of the paper)
     computed from the state vector alone, with site labels scrambled:
     no spatial information enters the pipeline.
  3. Classical multidimensional scaling (MDS) of d recovers the ring.
  4. Check of Prop. 3.2 (locality): connected correlators lie below the
     Wolf-Verstraete-Hastings-Cirac bound and decay exponentially in d.
  5. Control: the same pipeline on a Haar-random state finds no geometry.

Run:  .venv/bin/python toy_nexus.py
"""

import numpy as np
import scipy.sparse as sp
from scipy.sparse.linalg import eigsh
import matplotlib

matplotlib.use("Agg")
import matplotlib.pyplot as plt

rng = np.random.default_rng(42)

# ----------------------------------------------------------------------
# 1. Ground state of the transverse-field Ising ring
#    H = -J sum Z_i Z_{i+1} - h sum X_i
# ----------------------------------------------------------------------
N = 12
J, h = 1.0, 1.5  # paramagnetic: clean exponential MI decay, finite everywhere

sx = sp.csr_matrix(np.array([[0.0, 1.0], [1.0, 0.0]]))
sz = sp.csr_matrix(np.array([[1.0, 0.0], [0.0, -1.0]]))
id2 = sp.identity(2, format="csr")


def op_at(op, i):
    mats = [id2] * N
    mats[i] = op
    out = mats[0]
    for m in mats[1:]:
        out = sp.kron(out, m, format="csr")
    return out


dim = 2**N
H = sp.csr_matrix((dim, dim))
for i in range(N):
    H = H - J * (op_at(sz, i) @ op_at(sz, (i + 1) % N)) - h * op_at(sx, i)

vals, vecs = eigsh(H, k=2, which="SA")
psi = vecs[:, 0]
print(f"N={N}, h/J={h/J}:  E0={vals[0]:.6f}, gap={vals[1]-vals[0]:.4f}")

# ----------------------------------------------------------------------
# 2. Mutual information and informational distance (Def. 3.2)
# ----------------------------------------------------------------------


def entropy(rho):
    w = np.linalg.eigvalsh(rho)
    w = w[w > 1e-14]
    return float(-(w * np.log(w)).sum())


def reduced(psi, sites):
    """rho on `sites` by partial trace of the pure state."""
    t = psi.reshape([2] * N)
    perm = list(sites) + [k for k in range(N) if k not in sites]
    m = np.transpose(t, perm).reshape(2 ** len(sites), -1)
    return m @ m.conj().T


def mi_matrix(psi):
    s1 = np.array([entropy(reduced(psi, [i])) for i in range(N)])
    mi = np.zeros((N, N))
    for i in range(N):
        for j in range(i + 1, N):
            s2 = entropy(reduced(psi, [i, j]))
            mi[i, j] = mi[j, i] = max(s1[i] + s1[j] - s2, 1e-15)
    return mi


def distance(mi, xi=1.0):
    i0 = mi[mi > 0].max()
    safe = np.where(mi > 0, mi, i0)
    d = -xi * np.log(safe / i0)
    np.fill_diagonal(d, 0.0)
    return d


mi = mi_matrix(psi)
d = distance(mi)

ring_dist = np.array([[min(abs(i - j), N - abs(i - j)) for j in range(N)] for i in range(N)])
mask = ~np.eye(N, dtype=bool)
corr_coef = np.corrcoef(d[mask], ring_dist[mask])[0, 1]
print(f"Pearson(d, true ring distance) = {corr_coef:.4f}")

# scrambled labels: prove that no ordering information is used
perm = rng.permutation(N)
mi_scrambled = mi[np.ix_(perm, perm)]
d_scrambled = distance(mi_scrambled)

# ----------------------------------------------------------------------
# 3. Classical MDS: embed the distance matrix in the plane
# ----------------------------------------------------------------------


def mds(D, dims=2):
    n = D.shape[0]
    Jc = np.eye(n) - np.ones((n, n)) / n
    B = -0.5 * Jc @ (D**2) @ Jc
    w, V = np.linalg.eigh(B)
    idx = np.argsort(w)[::-1][:dims]
    return V[:, idx] * np.sqrt(np.maximum(w[idx], 0.0))


xy = mds(d_scrambled)  # embedding computed on SCRAMBLED data
inv = np.argsort(perm)  # map back: row k of xy is original site perm[k]
xy_orig = xy[inv]

# ----------------------------------------------------------------------
# 4. Locality check (Prop. 3.2): correlators vs. WVHC bound
# ----------------------------------------------------------------------
zz_c, dd, bound = [], [], []
for i in range(N):
    for j in range(i + 1, N):
        rho2 = reduced(psi, [i, j])
        zi = np.real(np.trace(reduced(psi, [i]) @ sz.toarray()))
        zj = np.real(np.trace(reduced(psi, [j]) @ sz.toarray()))
        zzop = np.kron(sz.toarray(), sz.toarray())
        c = np.real(np.trace(rho2 @ zzop)) - zi * zj
        zz_c.append(abs(c))
        dd.append(d[i, j])
        bound.append(np.sqrt(2.0 * mi[i, j]))  # WVHC: |<OO>_c| <= sqrt(2 I)
zz_c, dd, bound = map(np.array, (zz_c, dd, bound))
print(f"WVHC bound satisfied for all pairs: {np.all(zz_c <= bound + 1e-12)}")

# ----------------------------------------------------------------------
# 5. Control: Haar-random state has no geometry
# ----------------------------------------------------------------------
psi_rand = rng.normal(size=dim) + 1j * rng.normal(size=dim)
psi_rand /= np.linalg.norm(psi_rand)
mi_rand = mi_matrix(psi_rand)
d_rand = distance(mi_rand)
xy_rand = mds(d_rand)
print(f"random state: MI range [{mi_rand[mask].min():.2e}, {mi_rand[mask].max():.2e}]")

# ----------------------------------------------------------------------
# 6. Figure
# ----------------------------------------------------------------------
fig, axs = plt.subplots(2, 2, figsize=(9.5, 8.6))
colors = plt.cm.hsv(np.arange(N) / N)

ax = axs[0, 0]
im = ax.imshow(mi_scrambled, cmap="viridis")
ax.set_title("(a) Input: mutual information,\nsite labels scrambled", fontsize=10)
ax.set_xlabel("site label (scrambled)")
ax.set_ylabel("site label (scrambled)")
fig.colorbar(im, ax=ax, fraction=0.046, label=r"$I(x{:}y)$")

ax = axs[0, 1]
loop = list(range(N)) + [0]
ax.plot(xy_orig[loop, 0], xy_orig[loop, 1], "-", color="0.75", lw=1.2, zorder=1)
ax.scatter(xy_orig[:, 0], xy_orig[:, 1], c=colors, s=130, zorder=2, edgecolors="k", linewidths=0.6)
for i in range(N):
    ax.annotate(str(i), xy_orig[i], ha="center", va="center", fontsize=7, zorder=3)
ax.set_title("(b) MDS embedding of $d=-\\xi\\ln(I/I_0)$:\nthe ring emerges", fontsize=10)
ax.set_aspect("equal")
ax.set_xlabel("MDS-1")
ax.set_ylabel("MDS-2")

ax = axs[1, 0]
order = np.argsort(dd)
ax.semilogy(dd[order], bound[order], "-", color="tab:red", lw=1.5, label=r"WVHC bound $\sqrt{2I}=\sqrt{2I_0}\,e^{-d/2\xi}$")
ax.semilogy(dd, zz_c, "o", ms=5, color="tab:blue", alpha=0.8, label=r"$|\langle Z_xZ_y\rangle_c|$")
ax.set_title("(c) Locality (Prop. 3.2): exponential\nclustering in informational distance", fontsize=10)
ax.set_xlabel(r"informational distance $d(x,y)$")
ax.set_ylabel("connected correlation")
ax.legend(fontsize=8)

ax = axs[1, 1]
ax.scatter(xy_rand[:, 0], xy_rand[:, 1], c=colors, s=130, edgecolors="k", linewidths=0.6)
ax.set_title("(d) Control: Haar-random state\n— no geometry emerges", fontsize=10)
ax.set_aspect("equal")
ax.set_xlabel("MDS-1")
ax.set_ylabel("MDS-2")

fig.suptitle(
    f"A numerical mini-Nexus: geometry from entanglement alone\n"
    f"(transverse-field Ising ring, $N={N}$, $h/J={h/J}$, exact ground state)",
    fontsize=12,
)
fig.tight_layout(rect=[0, 0, 1, 0.93])

import pathlib

out = pathlib.Path(__file__).parent / "figs"
out.mkdir(exist_ok=True)
fig.savefig(out / "fig1_emergent_geometry.png", dpi=200)
fig.savefig(out / "fig1_emergent_geometry.pdf")
print(f"saved -> {out}/fig1_emergent_geometry.(png|pdf)")
