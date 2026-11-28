"""Numerical spot checks of the results stated in the report but not covered by
verification/m1_checks.py.

    python report/check_claims.py

Each check uses many random instances. Passing does not prove a theorem; the
proofs are in the report. A failure would show that a statement is wrong.
"""

from __future__ import annotations

import sys

import numpy as np

C = 90.0
results: list[tuple[str, bool]] = []


def check(name: str, passed: bool) -> None:
    results.append((name, bool(passed)))


def instance(rng, beta=None):
    q = rng.uniform(0, 50, 2)
    lam = rng.uniform(0.01, 0.4, 2)
    mu = rng.uniform(0.3, 1.0, 2)
    w = rng.uniform(0.2, 3.0, 2)
    beta = rng.uniform(0.01, 1.0) if beta is None else beta
    G = rng.uniform(40, 85)
    low, high = 10.0, G - 10.0
    return q, lam, mu, w, beta, G, low, high


def phi(g, q, lam, mu, w, beta, G):
    g = np.asarray(g, dtype=float)
    greens = np.stack([g, G - g], axis=-1)
    queue = np.maximum(0, q + lam * C - mu * greens)
    return (w * queue**2).sum(-1) + beta * (lam * (C - greens) ** 2).sum(-1)


def dphi(g, q, lam, mu, w, beta, G):
    """Equation (3.2)."""
    k = w * mu**2
    alpha = (q + lam * C) / mu
    return (-2 * k[0] * max(alpha[0] - g, 0) + 2 * k[1] * max(alpha[1] - G + g, 0)
            - 2 * beta * lam[0] * (C - g) + 2 * beta * lam[1] * (C - G + g))


def main() -> int:
    rng = np.random.default_rng(2026)

    worst = 0.0
    for _ in range(2000):
        q, lam, mu, w, beta, G, low, high = p = instance(rng)
        g, h = rng.uniform(low, high), 1e-6
        a = p[:6]
        numeric = (phi(g + h, *a) - phi(g - h, *a)) / (2 * h)
        worst = max(worst, abs(numeric - dphi(g, *a)) / max(1, abs(numeric)))
    check("equation (3.2) is the derivative of the reduced objective", worst < 1e-5)

    worst = 0.0
    for _ in range(2000):
        q, lam, mu, w, beta, G, low, high = p = instance(rng)
        a, k, alpha = p[:6], w * mu**2, (q + lam * C) / mu
        # Proposition 3.10: try the four activity patterns, keep the consistent one.
        for i1 in (0, 1):
            for i2 in (0, 1):
                hat = ((k[0] * i1 * alpha[0] + k[1] * i2 * (G - alpha[1])
                        + beta * lam[0] * C - beta * lam[1] * (C - G))
                       / (k[0] * i1 + k[1] * i2 + beta * lam.sum()))
                if abs(dphi(hat, *a)) < 1e-8:
                    solution = min(high, max(low, hat))
        grid = np.linspace(low, high, 20001)
        worst = max(worst, float(phi(solution, *a) - phi(grid, *a).min()))
    check("Proposition 3.10: closed-form solution is never worse than a fine grid", worst < 1e-8)

    good_a = good_b = True
    tried_a = tried_b = 0
    for _ in range(4000):
        q, lam, mu, w, _, G, low, high = p = instance(rng, beta=0.0)
        q = q * rng.choice([0.1, 1.0])
        lam = lam * rng.choice([0.2, 1.0])
        a = (q, lam, mu, w, 0.0, G)
        alpha = (q + lam * C) / mu
        left, right = max(low, alpha[0]), min(high, G - alpha[1])
        grid = np.linspace(low, high, 20001)
        values = phi(grid, *a)
        if left <= right:
            tried_a += 1
            inside = (grid >= left) & (grid <= right)
            good_a &= bool(np.all(values[inside] <= 1e-18))
            good_a &= bool(np.all(values[(grid < left - 1e-3) | (grid > right + 1e-3)] > 0))
        elif alpha.sum() > G:
            tried_b += 1
            x, y = np.sort(rng.uniform(low, high, 2))
            slope = dphi(y, *a) - dphi(x, *a)
            good_b &= slope * (y - x) >= 2 * (w * mu**2).min() * (y - x) ** 2 - 1e-9
    check(f"Proposition 3.5(a): flat minimiser set ({tried_a} instances)", good_a and tried_a > 100)
    check(f"Proposition 3.5(b): strong convexity ({tried_b} instances)", good_b and tried_b > 100)

    good = True
    for _ in range(2000):
        q, lam, mu, w, beta, G, low, high = p = instance(rng)
        a = p[:6]
        L = float(np.sum(2 * w * mu**2 + 2 * beta * lam))
        m = 2 * beta * lam.sum()
        t = rng.uniform(0.01, 1.99) / L
        theta = max(abs(1 - t * m), abs(1 - t * L))
        grid = np.linspace(low, high, 20001)
        lo, hi = low, high
        for _ in range(100):  # bisection for the minimiser
            mid = 0.5 * (lo + hi)
            lo, hi = (mid, hi) if dphi(mid, *a) < 0 else (lo, mid)
        best, g = 0.5 * (lo + hi), float(rng.choice(grid))
        step = min(high, max(low, g - t * dphi(g, *a)))
        good &= abs(step - best) <= theta * abs(g - best) + 1e-9
    check("Theorem 4.1: contraction factor of projected gradient", good)

    good = True
    for _ in range(5000):
        L, c, x = rng.uniform(0.01, 5), rng.uniform(1e-4, 0.5), rng.uniform(-10, 10)
        t = rng.uniform(1, 2) * (1 - c) / L  # accepted, while 2t is rejected
        accepted = 0.5 * L * (x * (1 - t * L)) ** 2 <= 0.5 * L * x**2 - c * t * (L * x) ** 2 + 1e-12
        good &= accepted and abs(1 - t * L) <= max(c, abs(1 - 2 * c)) + 1e-12
    check("Proposition 4.2: Armijo acceptance and error factor", good)

    gamma, e = 0.9, [1.0, 1.0]
    for _ in range(400):
        e.append(gamma * (e[-1] - e[-2]))
    envelope = np.abs(e[2:]) / gamma ** (np.arange(2, len(e)) / 2)
    check("Proposition 4.4: momentum error decays like gamma^(k/2)", envelope.max() < 10)

    d = np.array([0.54, 0.52])
    ratios = []
    for rho in (1e3, 1e5, 1e7):
        eig = np.linalg.eigvalsh(np.diag(d) + rho)
        ratios.append(eig[1] / eig[0] / (4 * rho / d.sum()))
    check("Proposition 5.4: condition number is asymptotic to 4 rho / (d1 + d2)",
          abs(ratios[-1] - 1) < 1e-5 and abs(ratios[-1] - 1) < abs(ratios[0] - 1))

    good = True
    for beta in (0.0, 0.1, 0.5, 1.0):
        grid = np.linspace(10, 70, 600001)
        values = phi(grid, np.array([20.0, 15.0]), np.array([0.2, 0.1]),
                     np.array([0.5, 0.5]), np.ones(2), beta, 80.0)
        good &= abs(grid[values.argmin()] - (54 + 34 * beta) / (1 + 0.6 * beta)) < 2e-4
    check("Example 3.12: formula for g*(beta)", good)

    for name, passed in results:
        print(f"{'PASS' if passed else 'FAIL'}  {name}")
    failed = sum(not passed for _, passed in results)
    print(f"\n{len(results) - failed}/{len(results)} passed")
    return 1 if failed else 0


if __name__ == "__main__":
    sys.exit(main())
