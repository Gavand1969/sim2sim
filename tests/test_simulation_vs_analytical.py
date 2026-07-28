"""
Cross-validation: discrete-event simulation vs analytical closed-form.

These tests are the centrepiece of the project's correctness story:
if the simulator and the analytical solver disagree, *something is wrong*.

Because each replication produces a random estimate, we use Monte-Carlo
statistical tests, not bit-exact equality:

  - For M/M/1 and M/M/c we check that the analytical W_q is inside the
    95% CI of the simulated mean W_q across replications.
  - We use a generous slack on top of the CI (1.5x) to keep the test
    robust against the small CI half-widths produced by short replications.
  - Seeds are pinned so failures are reproducible.

References
----------
- Law, A. & Kelton, D. (2000). Simulation Modeling and Analysis, ch. 9.
- Banks, J. et al. (2010). Discrete-Event System Simulation, ch. 12.
"""
from __future__ import annotations

import pytest

from src.models.queuing import solve_mm1, solve_mmc
from src.models.simulation import run_simulation


# ── Helpers ───────────────────────────────────────────────────────────────────

def _within_ci(empirical: float, ci_hw: float, analytical: float, slack: float = 1.5) -> bool:
    """True if `analytical` lies within ±slack·ci_hw of `empirical`."""
    return abs(empirical - analytical) <= slack * ci_hw


# ── M/M/1 ─────────────────────────────────────────────────────────────────────

class TestSimVsAnalytical_MM1:
    @pytest.mark.parametrize("lam,mu", [(2.0, 5.0), (4.0, 6.0), (6.0, 8.0)])
    def test_wq_within_ci(self, lam, mu):
        analytic = solve_mm1(lam, mu)
        sim = run_simulation(
            model="MM1", lam=lam, mu=mu, c=1,
            n_customers=3000, n_replications=15, seed=12345,
        )
        assert _within_ci(sim.Wq_mean, sim.Wq_ci_hw, analytic.Wq), (
            f"Sim Wq={sim.Wq_mean:.4f} ± {sim.Wq_ci_hw:.4f}, "
            f"analytical Wq={analytic.Wq:.4f}"
        )

    def test_utilization_close(self):
        sim = run_simulation(
            model="MM1", lam=3.0, mu=5.0, c=1,
            n_customers=3000, n_replications=10, seed=7,
        )
        # Empirical utilisation should be within 5% of the theoretical 0.6
        assert abs(sim.utilization_mean - 0.6) < 0.05

    def test_ci_shrinks_with_more_replications(self):
        sim_small = run_simulation(
            model="MM1", lam=3.0, mu=5.0, c=1,
            n_customers=1000, n_replications=3, seed=1,
        )
        sim_large = run_simulation(
            model="MM1", lam=3.0, mu=5.0, c=1,
            n_customers=1000, n_replications=20, seed=1,
        )
        # More replications → tighter CI (basic statistical sanity)
        assert sim_large.Wq_ci_hw < sim_small.Wq_ci_hw


# ── M/M/c ─────────────────────────────────────────────────────────────────────

class TestSimVsAnalytical_MMC:
    @pytest.mark.parametrize("lam,mu,c", [(8.0, 5.0, 2), (10.0, 4.0, 3)])
    def test_wq_within_ci(self, lam, mu, c):
        analytic = solve_mmc(lam, mu, c)
        sim = run_simulation(
            model="MMC", lam=lam, mu=mu, c=c,
            n_customers=3000, n_replications=15, seed=2024,
        )
        assert _within_ci(sim.Wq_mean, sim.Wq_ci_hw, analytic.Wq), (
            f"Sim Wq={sim.Wq_mean:.4f} ± {sim.Wq_ci_hw:.4f}, "
            f"analytical Wq={analytic.Wq:.4f}"
        )


# ── M/D/1 — deterministic service ─────────────────────────────────────────────

class TestSimVsAnalytical_MD1:
    def test_md1_wq_below_mm1_wq(self):
        """M/D/1 should produce shorter empirical waits than M/M/1 at same load."""
        sim_md1 = run_simulation(
            model="MD1", lam=4.0, mu=6.0, c=1,
            n_customers=3000, n_replications=10, seed=42,
        )
        sim_mm1 = run_simulation(
            model="MM1", lam=4.0, mu=6.0, c=1,
            n_customers=3000, n_replications=10, seed=42,
        )
        assert sim_md1.Wq_mean < sim_mm1.Wq_mean
