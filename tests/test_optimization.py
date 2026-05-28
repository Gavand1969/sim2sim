"""
Unit tests for the linear-programming and CPM/PERT solvers.

Until this file existed the optimisation module had no direct unit
coverage — only the API integration shape was exercised. These tests
pin numerical correctness against known textbook results.
"""
from __future__ import annotations

import math

import pytest

from src.models.optimization import solve_cpm, solve_lp


# ── Linear Programming ────────────────────────────────────────────────────────

class TestSolveLP:
    """Toy max-profit LP (Hillier & Lieberman §3.1, "Wyndor Glass" variant)."""

    def _wyndor(self):
        # max 3 x1 + 5 x2
        # s.t.  x1        <= 4
        #             2 x2 <= 12
        #       3 x1 + 2 x2 <= 18
        return dict(
            objective="maximize",
            c_obj=[3, 5],
            A_ub=[[1, 0], [0, 2], [3, 2]],
            b_ub=[4, 12, 18],
            variable_names=["x1", "x2"],
            constraint_names=["plant1", "plant2", "plant3"],
        )

    def test_optimal_value_36(self):
        r = solve_lp(**self._wyndor())
        assert r.status == "optimal"
        assert r.optimal_value == pytest.approx(36.0, rel=1e-6)

    def test_optimal_solution_2_6(self):
        r = solve_lp(**self._wyndor())
        assert r.variables["x1"] == pytest.approx(2.0, abs=1e-4)
        assert r.variables["x2"] == pytest.approx(6.0, abs=1e-4)

    def test_binding_constraints(self):
        """plant2 and plant3 are binding at the optimum; plant1 is not."""
        r = solve_lp(**self._wyndor())
        assert "plant2" in r.binding_constraints
        assert "plant3" in r.binding_constraints
        assert "plant1" not in r.binding_constraints

    def test_slack_on_plant1(self):
        r = solve_lp(**self._wyndor())
        # plant1 RHS = 4, x1* = 2, slack = 2
        assert r.slacks["plant1"] == pytest.approx(2.0, abs=1e-4)

    def test_minimisation(self):
        # min  x1 + 2 x2
        # s.t. -x1 -  x2 <= -4    (i.e. x1 + x2 >= 4)
        #       x1, x2 >= 0
        r = solve_lp(
            objective="minimize", c_obj=[1, 2],
            A_ub=[[-1, -1]], b_ub=[-4],
            variable_names=["x", "y"], constraint_names=["demand"],
        )
        assert r.status == "optimal"
        # Optimal puts everything on x1 (cheaper coefficient): x1=4, x2=0.
        assert r.optimal_value == pytest.approx(4.0, rel=1e-6)
        assert r.variables["x"] == pytest.approx(4.0, abs=1e-4)

    def test_infeasible(self):
        # x1 + x2 <= 1, -x1 - x2 <= -5   (sum must be both ≤1 and ≥5)
        r = solve_lp(
            objective="maximize", c_obj=[1, 1],
            A_ub=[[1, 1], [-1, -1]], b_ub=[1, -5],
        )
        assert r.status == "infeasible"
        assert r.optimal_value is None

    def test_unbounded(self):
        # max x; no upper bound
        r = solve_lp(
            objective="maximize", c_obj=[1],
            A_ub=[[-1]], b_ub=[0],
            variable_bounds=[(0, None)],
        )
        # SciPy's HiGHS returns status 3 for unbounded.
        assert r.status == "unbounded"


# ── CPM / PERT ────────────────────────────────────────────────────────────────

class TestSolveCPM:
    """Small project network — every textbook uses some variant of this."""

    def _network(self):
        # Activity-on-node DAG:
        #   A (3) ──► C (2) ──► E (4)
        #   B (2) ──► D (5) ────────► F (1)
        # Critical path is B → D → F, total = 8.
        return [
            {"name": "A", "duration": 3, "predecessors": []},
            {"name": "B", "duration": 2, "predecessors": []},
            {"name": "C", "duration": 2, "predecessors": ["A"]},
            {"name": "D", "duration": 5, "predecessors": ["B"]},
            {"name": "E", "duration": 4, "predecessors": ["C"]},
            {"name": "F", "duration": 1, "predecessors": ["D", "E"]},
        ]

    def test_project_duration(self):
        # Path A-C-E-F = 3+2+4+1 = 10. Path B-D-F = 2+5+1 = 8.
        # Critical path is A-C-E-F = 10.
        r = solve_cpm(self._network())
        assert r.project_duration == pytest.approx(10.0)

    def test_critical_path_identification(self):
        r = solve_cpm(self._network())
        assert r.critical_path == ["A", "C", "E", "F"]

    def test_float_on_non_critical(self):
        r = solve_cpm(self._network())
        # B and D have 10 - 8 = 2 slack
        assert r.tasks["B"]["float"] == pytest.approx(2.0)
        assert r.tasks["D"]["float"] == pytest.approx(2.0)
        # Critical activities have float = 0
        for n in ["A", "C", "E", "F"]:
            assert r.tasks[n]["float"] == pytest.approx(0.0)

    def test_pert_variance_on_critical_path_only(self):
        net = self._network()
        for t in net:
            t["variance"] = 1.0  # every task has variance 1
        r = solve_cpm(net)
        # Critical path has 4 tasks → variance = 4
        assert r.project_variance == pytest.approx(4.0)
        assert r.project_std == pytest.approx(2.0)

    def test_cycle_detected(self):
        cyclic = [
            {"name": "A", "duration": 1, "predecessors": ["B"]},
            {"name": "B", "duration": 1, "predecessors": ["A"]},
        ]
        with pytest.raises(ValueError, match="Cycle"):
            solve_cpm(cyclic)
