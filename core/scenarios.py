"""Six scénarios, comparaison et simulation What-if."""
from dataclasses import asdict
import pandas as pd
from .model import PRESETS, Cfg, Cruise

SCENARIOS = {
    0: ("Référence 21 kn", None, {}),
    1: ("Horaires publiés", {"cost": 1.0}, {}),
    2: ("Flexibilité 2 h", {"cost": 1.0}, {"tol_h": 2.0}),
    3: ("2 h + PSSA 13 kn", {"cost": 1.0}, {"tol_h": 2.0, "cetaceans": True}),
    4: ("Équilibré", PRESETS["Équilibré"], {"tol_h": 2.0}),
    5: ("Confort / sécurité", PRESETS["Confort"], {"tol_h": 2.0}),
}


def run(data, weights, **params):
    """Lance le solveur. weights=None calcule la référence à vitesse constante."""
    cfg = Cfg(**params)
    if not 10 <= cfg.v_pssa <= 13:
        raise ValueError("v_pssa doit être entre 10 et 13 kn")
    if min(cfg.tol_h, cfg.min_stay_h, cfg.fuel_price, cfg.carbon_price, cfg.c_wave, cfg.k_speedloss) < 0:
        raise ValueError("Les paramètres doivent être positifs")
    if weights is not None:
        total = sum(weights.values())
        if total <= 0 or min(weights.values()) < 0:
            raise ValueError("Poids positifs, dont au moins un non nul")
        weights = {k: v / total for k, v in weights.items()}
    cruise = Cruise(data, cfg)
    result = cruise.baseline_service() if weights is None else cruise.solve(weights)
    out = dict(status="optimal" if result else "infeasible", result=result,
               params=asdict(cfg), weights=weights, message=None, delta_min_h=None)
    if result is None:
        delta = cruise.tol_min()
        out["delta_min_h"] = delta
        out["message"] = (f"Infaisable : flexibilité minimale par tronçon {delta:.2f} h." if delta > cfg.tol_h
                          else "Infaisable ou non résolu : vérifiez escales et enchaînement des horaires.")
    return out


def run_scenario(data, number):
    _, weights, params = SCENARIOS[number]
    return run(data, weights, **params)


def compare(data, numbers):
    rows = []
    for n in numbers:
        out = run_scenario(data, n)
        r = out["result"] or {}
        rows.append(dict(scenario=n, nom=SCENARIOS[n][0], statut=out["status"],
                         carburant_t=r.get("fuel_t"), co2_t=r.get("emis"), cout_keur=r.get("cost"),
                         duree_h=r.get("time"), risque=r.get("risk"), satisfaction_pts=r.get("sat_pts")))
    return pd.DataFrame(rows)
