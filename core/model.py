"""Modèle copié à l'identique du notebook scientifique. Ne pas modifier sans relancer les tests."""
from dataclasses import dataclass
import numpy as np
import pandas as pd
from ortools.linear_solver import pywraplp

CO2 = 3.206
OBJ = ["cost", "time", "risk", "sat"]
PRESETS = {"Économe": dict(cost=.65, time=.05, risk=.10, sat=.20), "Équilibré": dict(cost=.25, time=.25, risk=.25, sat=.25),
           "Confort": dict(cost=.10, time=.10, risk=.30, sat=.50), "Rapide": dict(cost=.10, time=.55, risk=.10, sat=.25)}

@dataclass
class Cfg:
    fuel_price: float = 700.0     # €/t MGO (hypothèse)
    carbon_price: float = 0.0     # €/tCO2 (ETS non pris en compte par défaut)
    tol_h: float = 0.0            # flexibilité horaire ± (h)
    min_stay_h: float = 6.0
    stay_cap_h: float = 12.0
    cetaceans: bool = False       # mesure PSSA volontaire activée (cétacés détectés / signalés)
    v_pssa: float = 13.0          # kn (recommandation : 10-13 kn)
    c_wave: float = 0.03          # surconsommation 1 + c*Hs^2 (hypothèse)
    k_speedloss: float = 0.05     # perte de vitesse par mètre de Hs (hypothèse)
    k_comfort: float = 0.5

class Cruise:
    def __init__(self, D, cfg):
        self.cfg, s = cfg, D["ship"]; self.s = s
        self.A = s["p_prop_ref_kw"] / s["v_ref_kn"] ** 3        # kW / kn^3
        self.kf = s["sfoc_g_kwh"] * 1e-6                          # t / kWh
        self.names = D["ports"].set_index("port_id")["name"].to_dict()
        self.legs, self.inactive = [], []
        for r in D["legs"].sort_values("dep_h").itertuples():
            z = D["wz"][D["wz"].leg_id == r.leg_id]
            hs, hsmax = float(z.hs_mean_m.mean()), float(z.hs_max_m.max())
            d, dp, vlim = float(r.distance_nm), 0.0, None
            sp = D["speed"][D["speed"].leg_id == r.leg_id]
            if len(sp):
                rule = sp.iloc[0]
                applicable = pd.isna(rule.min_gt) or s["gt"] >= rule.min_gt
                if applicable and (bool(rule.mandatory) or cfg.cetaceans):
                    lo = rule.speed_limit_min if pd.notna(rule.speed_limit_min) else 0.0
                    vlim, dp = min(max(cfg.v_pssa, lo), float(rule.speed_limit)), float(rule.share) * d
                else:
                    self.inactive.append(r.leg_id)
            vmax_eff = s["v_max_kn"] * (1 - cfg.k_speedloss * hs)
            segs = [dict(d=d - dp, vlim=None)] + ([dict(d=dp, vlim=vlim)] if dp > 0 else [])
            for g in segs:
                g["tmin"] = g["d"] / min(vmax_eff, g["vlim"] or 1e9); g["tmax"] = max(g["d"] / s["v_min_kn"], g["tmin"] * 1.05)
            self.legs.append(dict(id=r.leg_id, a=r.from_port, b=r.to_port, d=d, dep=float(r.dep_h), arr=float(r.arr_h), hs=hs,
                                  hsmax=hsmax, wf=1 + cfg.c_wave * hs ** 2, vmax_eff=vmax_eff, segs=segs, pssa=dp > 0,
                                  v_req=d / (r.arr_h - r.dep_h)))
        self.seq = [self.legs[0]["a"]] + [l["b"] for l in self.legs]

    def feasibility(self):
        return pd.DataFrame([dict(leg=l["id"], tmin_h=sum(g["tmin"] for g in l["segs"]),
                                  dispo_h=(l["arr"] - l["dep"]) + 2 * self.cfg.tol_h) for l in self.legs]).assign(
            ok=lambda x: x.tmin_h <= x.dispo_h + 1e-9)

    def tol_min(self):
        # flexibilité horaire minimale pour que tous les tronçons soient faisables
        f = self.feasibility()
        return max(0.0, float(((f.tmin_h - (f.dispo_h - 2 * self.cfg.tol_h)) / 2).max()))

    def evaluate(self, segT, stays, arr, dep, detail=False):
        c, s = self.cfg, self.s; cp = c.carbon_price * CO2
        fuel = risk = disc = 0.0; rows = []
        for l, Ts in zip(self.legs, segT):
            f = r = dsc = T = 0.0
            for g, t in zip(l["segs"], Ts):
                v = g["d"] / t
                f += self.kf * (self.A * l["wf"] * v ** 3 + s["p_hotel_kw"]) * t
                r += l["hsmax"] ** 2 * t; dsc += l["hs"] * (v / s["v_service_kn"]) ** 2 * t; T += t
            fuel += f; risk += r; disc += dsc
            rows.append(dict(leg=l["id"], trajet=f"{self.names[l['a']]} → {self.names[l['b']]}", distance_nm=l["d"], duree_h=T,
                             vitesse_kn=l["d"] / T, v_requise_kn=l["v_req"], hs_moy_m=l["hs"], hs_max_m=l["hsmax"],
                             carburant_t=f, co2_t=CO2 * f))
        sat = sum(min(x, c.stay_cap_h) for x in stays); fuel += self.kf * s["p_hotel_kw"] * sum(stays)
        out = dict(cost=fuel * (c.fuel_price + cp) / 1e3, emis=CO2 * fuel, time=arr[-1] - dep[0], risk=risk, sat=-(sat - c.k_comfort * disc))
        if detail:
            out.update(sat_pts=sat - c.k_comfort * disc, fuel_t=fuel, legs=pd.DataFrame(rows), stays=stays, segT=segT, arr=arr, dep=dep)
        return out

    def solve(self, weights=None, n_cuts=24):
        c, s, L = self.cfg, self.s, self.legs; n = len(L)
        sv = pywraplp.Solver.CreateSolver("GLOP")
        arr = [sv.NumVar(-1e3, 1e4, f"a{i}") for i in range(n + 1)]; dep = [sv.NumVar(-1e3, 1e4, f"d{i}") for i in range(n + 1)]
        sv.Add(dep[0] >= L[0]["dep"] - c.tol_h); sv.Add(dep[0] <= L[0]["dep"] + c.tol_h); sv.Add(arr[0] == dep[0])
        for i in range(1, n + 1):
            sv.Add(arr[i] <= L[i - 1]["arr"] + c.tol_h)
            if i < n:
                sv.Add(dep[i] >= L[i]["dep"] - c.tol_h); sv.Add(dep[i] <= L[i]["dep"] + c.tol_h); sv.Add(dep[i] >= arr[i] + c.min_stay_h)
        hot = self.kf * s["p_hotel_kw"]; cp = c.carbon_price * CO2
        segv, fuel, disc, risk = [], [], [], []
        for k, l in enumerate(L):
            Ts = []
            for g in l["segs"]:
                t = sv.NumVar(g["tmin"], g["tmax"], "T"); Ts.append(t)
                cc = self.kf * self.A * l["wf"] * g["d"] ** 3; cd = l["hs"] * g["d"] ** 2 / s["v_service_kn"] ** 2
                f, q = sv.NumVar(0, 1e6, "f"), sv.NumVar(0, 1e6, "q")
                for t0 in np.linspace(g["tmin"], g["tmax"], n_cuts):
                    sv.Add(f >= cc / t0 ** 2 + hot * t0 + (-2 * cc / t0 ** 3 + hot) * (t - t0))
                    sv.Add(q >= cd / t0 - cd / t0 ** 2 * (t - t0))
                fuel.append(f); disc.append(q); risk.append(l["hsmax"] ** 2 * t)
            sv.Add(sum(Ts) == arr[k + 1] - dep[k]); segv.append(Ts)
        stay = {i: dep[i] - arr[i] for i in range(1, n)}
        u = {i: sv.NumVar(0, c.stay_cap_h, f"u{i}") for i in stay}
        for i in stay: sv.Add(u[i] <= stay[i])
        fa = sum(fuel) + hot * sum(stay.values())
        expr = {"cost": (c.fuel_price + cp) * fa / 1e3, "time": arr[n] - dep[0], "risk": sum(risk), "sat": -sum(u.values()) + c.k_comfort * sum(disc)}
        def run(w):
            sv.Minimize(sum(w[o] * expr[o] for o in OBJ if w.get(o, 0) > 0)); return sv.Solve() == pywraplp.Solver.OPTIMAL
        def read():
            a = [x.solution_value() for x in arr]; d = [x.solution_value() for x in dep]
            return [[t.solution_value() for t in Ts] for Ts in segv], [d[i] - a[i] for i in range(1, n)], a, d
        pay = {}
        for o in OBJ:
            if not run({o: 1.0}): return None
            pay[o] = self.evaluate(*read())
        ideal = {o: min(pay[q][o] for q in OBJ) for o in OBJ}; nadir = {o: max(pay[q][o] for q in OBJ) for o in OBJ}
        w = weights or PRESETS["Équilibré"]
        if not run({o: w.get(o, 0) / max(nadir[o] - ideal[o], 1e-9) for o in OBJ}): return None
        res = self.evaluate(*read(), detail=True); res.update(weights=w); return res

    def baseline_service(self):
        # Référence : vitesse de service constante, arrivée anticipée puis attente à quai
        s, c = self.s, self.cfg; segT, arr, dep, stays = [], [], [self.legs[0]["dep"]], []
        arr = [dep[0]]
        for k, l in enumerate(self.legs):
            Ts = [g["d"] / min(s["v_service_kn"], l["vmax_eff"], g["vlim"] or 1e9) for g in l["segs"]]; segT.append(Ts)
            a = dep[k] + sum(Ts); arr.append(a)
            if k < len(self.legs) - 1:
                dep.append(max(self.legs[k + 1]["dep"], a + c.min_stay_h)); stays.append(dep[k + 1] - a)
        dep.append(arr[-1]); return self.evaluate(segT, stays, arr, dep, detail=True)
