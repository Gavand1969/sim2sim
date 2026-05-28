"""
End-to-end walkthrough: design an M/M/c call-centre using Sim2Sim's solvers.

Scenario
--------
A call centre receives 30 calls/hour. Each agent serves a call in an
average of 6 minutes (μ = 10 calls/hour/agent). Management asks:

  1. How many agents do we need to keep the probability of waiting
     below 30%?
  2. For that staffing level, what is the average customer wait?
  3. Does a discrete-event simulation confirm the analytical answer?

This script answers all three using only the public model functions —
no network or browser required. It is the recommended demo to read
before exploring the API.

Run it with:

    python -m examples.queue_design_walkthrough
"""
from __future__ import annotations

from src.models.queuing import solve_mmc
from src.models.simulation import run_simulation


LAM = 30.0           # arrivals per hour
MU = 10.0            # services per hour per agent
TARGET_PWAIT = 0.30  # we want P(wait) ≤ 30%


def find_min_agents() -> int:
    """Smallest c with stable system and P(wait) ≤ TARGET_PWAIT."""
    for c in range(1, 20):
        if LAM / (c * MU) >= 1.0:
            continue                        # unstable, need more agents
        r = solve_mmc(LAM, MU, c)
        if r.P_wait is not None and r.P_wait <= TARGET_PWAIT:
            return c
    raise RuntimeError("No feasible staffing level found.")


def main() -> None:
    c_star = find_min_agents()
    analytic = solve_mmc(LAM, MU, c_star)

    print(f"\n── Analytical M/M/{c_star} ──")
    print(f"  Utilisation ρ          = {analytic.utilization:.4f}")
    print(f"  P(arriving call waits) = {analytic.P_wait:.4f}  (target ≤ {TARGET_PWAIT})")
    print(f"  Mean wait Wq           = {analytic.Wq * 60:.2f} minutes")
    print(f"  Mean number in queue Lq = {analytic.Lq:.4f}")
    print(f"  Little's Law residual  = {analytic.little_law_check:.2e}  (≈ 0 means consistent)")

    sim = run_simulation(
        model="MMC", lam=LAM, mu=MU, c=c_star,
        n_customers=5_000, n_replications=15, seed=2026,
        analytical_W=analytic.W, analytical_Wq=analytic.Wq,
    )
    print(f"\n── Simulated M/M/{c_star} (15 replications × 5 000 calls) ──")
    print(f"  Empirical Wq           = {sim.Wq_mean * 60:.2f} ± {sim.Wq_ci_hw * 60:.2f} minutes (95% CI)")
    print(f"  Empirical utilisation  = {sim.utilization_mean:.4f}")
    print(f"  Analytical Wq inside CI? {abs(sim.Wq_mean - analytic.Wq) <= 2 * sim.Wq_ci_hw}")


if __name__ == "__main__":
    main()
