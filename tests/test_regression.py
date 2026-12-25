"""Non-régression avec OR-Tools / GLOP."""
from pathlib import Path
import pandas as pd
import pytest
from core.scenarios import run, run_scenario
from services.data_service import load_snapshot

REF = Path(__file__).parent / "reference"
SC = pd.read_csv(REF / "scenarios.csv")
LEGS = pd.read_csv(REF / "detail_troncons.csv")
COLS = dict(carburant_t="fuel_t", CO2_t="emis", cout_keur="cost", duree_h="time",
            risque="risk", satisfaction_pts="sat_pts")


@pytest.fixture(scope="module")
def data():
    return load_snapshot()


def test_glop_disponible():
    from ortools.linear_solver import pywraplp
    assert pywraplp.Solver.CreateSolver("GLOP") is not None


@pytest.mark.parametrize("n", range(6))
def test_scenario(data, n):
    out = run_scenario(data, n)
    assert out["status"] == "optimal"
    for col, key in COLS.items():
        assert out["result"][key] == pytest.approx(SC.loc[n, col], abs=0.05), col


@pytest.mark.parametrize("n", [1, 2, 3])
def test_vitesses(data, n):
    ref = LEGS[LEGS.scenario.str.startswith(f"{n}.")]
    got = run_scenario(data, n)["result"]["legs"]
    assert list(got.vitesse_kn) == pytest.approx(list(ref.vitesse_kn), abs=0.02)


def test_infaisable(data):
    out = run(data, {"cost": 1}, tol_h=0, cetaceans=True)
    assert out["status"] == "infeasible"
    assert out["delta_min_h"] == pytest.approx(0.65, abs=0.01)


def test_repli_neo4j():
    from services.data_service import load_instance
    out = load_instance({"uri": "neo4j://127.0.0.1:1", "user": "x", "password": "x"})
    assert out["source"] == "Instantané CSV" and out["warning"]
