import pytest
from streamlit.testing.v1 import AppTest
from core.scenarios import run
from services.data_service import load_snapshot
from services.graph import snapshot_graph


def test_graphe():
    N, E = snapshot_graph()
    assert (len(N), len(E), len({v[0] for v in N.values()}), len({e[2] for e in E})) == (44, 56, 8, 7)
    assert all(N[a][0] == "Leg" for a, b, t, _ in E if t == "CROSSES")


@pytest.mark.parametrize("v,delta", [(13, .65), (10, 2.5)])
def test_flexibilite_pssa(v, delta):
    o = run(load_snapshot(), {"cost": 1}, tol_h=0, cetaceans=True, v_pssa=v)
    assert o["status"] == "infeasible" and o["delta_min_h"] == pytest.approx(delta, abs=.02)


def page(nom):
    return AppTest.from_string(f"from vues.pages import {nom}\n{nom}()", default_timeout=60).run()


def test_sox_et_r3():
    at = page("meteo")
    assert "Non vérifiable" in at.error[0].value
    assert sum("oui" in m.value for m in at.markdown if "Contrainte du solveur" in m.value) == 1


def test_formules():
    assert any("Statut" in d.value.columns and len(d.value) == 6 for d in page("explication").dataframe)


def test_bouton_simulateur():
    at = page("simulateur"); at.slider[0].set_value(0.0); at.toggle[0].set_value(True)
    at.button[0].click().run()
    assert not at.exception and "infaisable" in at.error[0].value.lower()
