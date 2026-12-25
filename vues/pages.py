import io, os
import networkx as nx
import pandas as pd
import plotly.express as px
import plotly.graph_objects as go
import streamlit as st
from core.model import Cfg, Cruise
from core.scenarios import SCENARIOS, compare, run, run_scenario
from services.data_service import load_instance, read
from services.graph import neo4j_graph, snapshot_graph
from ui.theme import CYAN, TEAL, SAND, CORAL, PHOTO, CREDIT, chart, kpis

NOMS = {"carburant_t": "Carburant (t)", "co2_t": "CO₂ estimé (t)", "cout_keur": "Coût carburant (k€)",
        "duree_h": "Durée (h)", "risque": "Indice de risque", "satisfaction_pts": "Confort (points)"}
LIMITES = ["Itinéraire commercial fixé : ni escales ni routage optimisés.", "Houle figée issue d’un modèle, pas une prévision en temps réel.",
           "Parts PSSA (50 %, 80 %, 50 %) : hypothèses provisoires.", "CO₂ proportionnel au carburant.",
           "Risque et confort : indicateurs de modélisation.", "La conformité réglementaire ne peut pas être certifiée."]


def config():
    try:
        return dict(st.secrets["neo4j"])
    except (KeyError, FileNotFoundError):
        e = os.environ
        return {k: e[f"NEO4J_{k.upper()}"] for k in ("uri", "user", "password")} if e.get("NEO4J_URI") and e.get("NEO4J_PASSWORD") and e.get("NEO4J_USER") else None


@st.cache_data(ttl=600)
def data():
    return load_instance(config())


@st.cache_data
def table(src):
    return compare(data(), list(SCENARIOS))


@st.cache_data
def calcul(src, n):
    return run_scenario(data(), n)


FORMULES = pd.DataFrame([
    ("Consommation", "SFOC·10⁻⁶·[P_prop·(1+c·H²)·(v/v_ref)³ + P_hôtel]·T, plus SFOC·10⁻⁶·P_hôtel·durée à quai", "t", "parameters.csv", "Modèle ; puissances et SFOC à calibrer"),
    ("Durée", "arrivée finale − départ initial", "h", "Horaires du scénario", "Source à documenter"),
    ("CO₂", "3,206 × consommation", "t", "Facteur OMI MDO/MGO (MEPC.308(73)), à citer au rapport", "Estimation"),
    ("Risque", "Σ H_max² × T", "m²·h", "Open-Meteo Marine", "Indicateur de modélisation"),
    ("Confort", "Σ min(escale ; 12) − 0,5·Σ H·(v/21)²·T", "points", "Choix du projet", "Indicateur de modélisation"),
    ("Vitesse", "distance / T", "kn", "Distances SeaRoute", "Résultat du solveur")],
    columns=["Indicateur", "Formule", "Unité", "Source", "Statut"])


def pourquoi(o):
    with st.popover("Pourquoi cette décision ?"):
        r = o["result"]
        if not r: return st.error(o["message"])
        if o["weights"] is None: st.write("Référence non optimisée : 21 kn constants.")
        else:
            st.write("Pondérations : " + ", ".join(f"{dict(cost='coût', time='durée', risk='risque', sat='confort')[k]} {v:.0%}" for k, v in o["weights"].items()))
            st.dataframe(contraintes(o["params"], r), hide_index=True)
        st.caption("Données : distances estimées, horaires (source à documenter), houle figée. Seule la règle PSSA R3 peut contraindre la vitesse.")


def choix(cle="sc"):
    n = st.selectbox("Scénario", list(SCENARIOS), index=st.session_state.get("n", 2), key=cle,
                     format_func=lambda i: f"{i}. {SCENARIOS[i][0]}")
    st.session_state["n"] = n
    o = calcul(data()["source"], n); pourquoi(o)
    return n, o


def troncons(r):
    return r["legs"].rename(columns={"trajet": "Trajet", "distance_nm": "Distance (nm)", "duree_h": "Durée (h)", "vitesse_kn": "Vitesse (kn)",
                                     "hs_moy_m": "Houle moy. (m)", "hs_max_m": "Houle max. (m)", "carburant_t": "Carburant (t)"})[
        ["leg", "Trajet", "Distance (nm)", "Durée (h)", "Vitesse (kn)", "Houle moy. (m)", "Houle max. (m)", "Carburant (t)"]].round(2)


def contraintes(params, r, d=None):
    cfg = Cfg(**params); c = Cruise(d or data(), cfg); out = []
    for i, (l, Ts) in enumerate(zip(c.legs, r["segT"])):
        for g, t in zip(l["segs"], Ts):
            v = g["d"] / t
            if g["vlim"] and abs(v - g["vlim"]) < .02: out.append((l["id"], f"Limite PSSA atteinte ({g['vlim']:.0f} kn)"))
            if abs(v - c.s["v_min_kn"]) < .02: out.append((l["id"], "Vitesse minimale atteinte"))
            if abs(v - l["vmax_eff"]) < .02: out.append((l["id"], "Vitesse maximale sous houle atteinte"))
        if abs(r["arr"][i + 1] - l["arr"] - cfg.tol_h) < .01: out.append((l["id"], "Arrivée à la limite horaire"))
        if i and abs(r["stays"][i - 1] - cfg.min_stay_h) < .01: out.append((l["id"], "Escale précédente à la durée minimale"))
    return pd.DataFrame(out, columns=["Tronçon", "Contrainte active"])


def accueil():
    sh = data()["ship"]
    st.markdown(f'''<div class="hero" style="background-image:url('{PHOTO}')">
      <div class="hero-content"><div class="hero-kicker">Navigation maritime · Aide à la décision</div>
      <div class="hero-title">NÉRÉIDE</div><div class="hero-line"></div>
      <div class="hero-sub">Une plateforme intelligente pour analyser, comparer et optimiser les décisions de navigation du MSC Splendida.</div>
      </div></div><div class="sea"></div>''', unsafe_allow_html=True)
    st.markdown('<span class="section-tag">Le navire étudié</span>', unsafe_allow_html=True)
    kpis([("Navire", sh["name"], "MSC Cruises"), ("Longueur", f"{sh['length_m']} m", "Caractéristique technique"),
          ("Jauge brute", f"{sh['gt']} GT", "Gross tonnage"), ("Vitesse max. du modèle", f"{sh['v_max_kn']:.0f} kn", "Paramètre du modèle")])
    st.markdown("**Une plateforme d’aide à la décision** : le graphe de connaissances structure les données du voyage ; un solveur externe compare les vitesses et horaires selon plusieurs objectifs.")
    a,b=st.columns([1,2])
    with a:
        if st.button("Ouvrir le centre de contrôle  →",type="primary",use_container_width=True) and "cockpit" in st.session_state:
            st.switch_page(st.session_state["cockpit"])
    with b: st.caption(CREDIT)


def dashboard():
    d = data(); st.title("Centre de contrôle"); n, o = choix(); r = o["result"]; ref = calcul(d["source"], 0)["result"]
    P = read("ports").set_index("port_id"); L = d["legs"]; ids = [L.from_port.iloc[0], *L.to_port]
    lon, lat = list(P.loc[ids].lon), list(P.loc[ids].lat)
    pts = [(lon[i] + (lon[i+1] - lon[i]) * k / 10, lat[i] + (lat[i+1] - lat[i]) * k / 10) for i in range(6) for k in range(10)] + [(lon[-1], lat[-1])]
    ship = lambda q: go.Scattergeo(lon=[q[0]], lat=[q[1]], mode="markers", marker=dict(size=18, symbol="diamond", color=SAND), name="Navire (animation)")
    fig = go.Figure([ship(pts[0]), go.Scattergeo(lon=lon, lat=lat, mode="lines+markers+text", text=list(P.loc[ids].name), textposition="top center", line=dict(color=CYAN), name="Tracé indicatif")],
                    frames=[go.Frame(data=[ship(q)], traces=[0]) for q in pts])
    fig.update_layout(updatemenus=[dict(
        type="buttons", direction="left", x=0.02, y=1.08,
        showactive=False, active=-1,
        bgcolor="#F6C85F", bordercolor="#FFFFFF", borderwidth=2,
        pad=dict(r=10, t=7, b=7, l=10),
        font=dict(color="#040F22", size=14),
        buttons=[dict(
            label="▶  Animer / Pause", method="animate",
            args=[None, dict(frame=dict(duration=90, redraw=True), transition=dict(duration=60),
                             fromcurrent=True, mode="immediate")],
            args2=[[None], dict(frame=dict(duration=0, redraw=False), mode="immediate")])])])
    fig.update_geos(resolution=50, lonaxis_range=[-1, 18], lataxis_range=[33, 46], showland=True, landcolor="#123451", showocean=True, oceancolor="#05182F", bgcolor="rgba(0,0,0,0)")
    a, b = st.columns([3, 1])
    with a:
        chart(fig, 500)
    with b:
        for titre, k in [("Carburant (t)", "fuel_t"), ("Risque (m²·h)", "risk")]:
            chart(go.Figure(go.Indicator(mode="gauge+number", value=r[k], title=dict(text=titre), gauge=dict(axis=dict(range=[0, max(r[k], ref[k]) * 1.2]), bar=dict(color=CYAN), threshold=dict(value=ref[k], line=dict(color=SAND, width=3))))), 230)
        st.caption("Repère sable : référence à 21 kn.")
    kpis([("Durée", f"{r['time']:.0f} h", ""), ("CO₂ estimé", f"{r['emis']:.0f} t", ""), ("Confort", f"{r['sat_pts']:.1f} pts", ""), ("Source", d["source"], "")])
    chart(px.bar(r["legs"], x="leg", y="vitesse_kn", color="hs_max_m", title="Vitesse par tronçon (kn), couleur : houle maximale (m)", labels={"leg": "", "vitesse_kn": "kn", "hs_max_m": "m"}))

def navigation():
    d = data(); st.title("Navigation et itinéraire"); n, o = choix(); r = o["result"]
    P = read("ports").set_index("port_id"); legs = d["legs"].reset_index(drop=True)
    i = st.radio("Tronçon", range(6), horizontal=True, format_func=lambda k: legs.leg_id[k])
    fig = go.Figure()
    for k, l in legs.iterrows():
        a, b = P.loc[l.from_port], P.loc[l.to_port]
        fig.add_trace(go.Scattergeo(lon=[a.lon, b.lon], lat=[a.lat, b.lat], mode="lines+markers+text", text=[a["name"], b["name"]], textposition="top center",
                                    line=dict(width=6 if k == i else 2, color=SAND if k == i else CYAN, dash="dash" if l.leg_id in ("L1", "L5", "L6") else "solid"), name=l.leg_id + (" (PSSA, part supposée)" if l.leg_id in ("L1", "L5", "L6") else "")))
    fig.update_geos(resolution=50, lonaxis_range=[-1, 18], lataxis_range=[33, 46], showland=True, landcolor="#1B3654", showocean=True, oceancolor="#0A2440", bgcolor="rgba(0,0,0,0)")
    chart(fig, 500); st.caption("Tracés rectilignes indicatifs : ils ne représentent pas la route réellement suivie.")
    x = r["legs"].iloc[i]; kpis([("Trajet", x.leg, x.trajet), ("Distance", f"{x.distance_nm:.0f} nm", "estimation SeaRoute"),
        ("Vitesse", f"{x.vitesse_kn:.1f} kn", f"requise à l’horaire : {x.v_requise_kn:.1f}"), ("Durée", f"{x.duree_h:.1f} h", ""), ("Houle moyenne", f"{x.hs_moy_m:.2f} m", f"max. {x.hs_max_m:.2f} m")])
    z = read("leg_regzone").merge(read("regulatory_zones"), on="zone_id").query("leg_id == @x.leg")
    for q in z.itertuples(): st.write(f"• {q.name} : part {q.share:.0%} ({q.statut})")


def graphe():
    st.title("Graphe de connaissances (Knowledge Graph)"); st.caption("Météo et réglementation sont reliées aux tronçons (Leg). L’optimisation est une couche externe au graphe."); cfg = config(); reel = False
    if cfg:
        try: N, E = neo4j_graph(cfg); reel = True
        except Exception as e: st.warning(f"Neo4j indisponible ({type(e).__name__}).")
    if reel: st.success("Graphe réel lu dans Neo4j (lecture seule).")
    else:
        N, E = snapshot_graph()
    kpis([("Nœuds", len(N), ""), ("Relations", len(E), ""), ("Labels", len({v[0] for v in N.values()}), ""), ("Types de relations", len({e[2] for e in E}), "")])
    types = sorted({v[0] for v in N.values()})
    vus = st.multiselect("Types de nœuds", types, default=[t for t in types if t != "Parameter"])
    ids = [i for i, v in N.items() if v[0] in vus]
    if not ids: return st.info("Choisissez au moins un type de nœud.")
    nom = lambda i: f"{N[i][0]} · {next((N[i][1][k] for k in ('name', 'leg_id', 'param_id', 'reg_id', 'route_id') if k in N[i][1]), i)}"
    sel = st.selectbox("Nœud à examiner", ids, format_func=nom)
    G = nx.DiGraph(); G.add_nodes_from(ids); G.add_edges_from((a, b) for a, b, *_ in E if a in G and b in G)
    pos = nx.spring_layout(G, seed=4, k=.8); voisins = set(G.successors(sel)) | set(G.predecessors(sel)) | {sel}
    fig = go.Figure()
    for hi in (False, True):
        ed = [(a, b) for a, b in G.edges if (sel in (a, b)) == hi]
        fig.add_scatter(x=[v for a, b in ed for v in (pos[a][0], pos[b][0], None)], y=[v for a, b in ed for v in (pos[a][1], pos[b][1], None)],
                        mode="lines", line=dict(color=SAND if hi else "#2B5A80", width=2 if hi else 1), showlegend=False, hoverinfo="skip")
    for t in vus:
        g = [i for i in ids if N[i][0] == t]
        fig.add_scatter(x=[pos[i][0] for i in g], y=[pos[i][1] for i in g], mode="markers+text", name=t, hovertext=[nom(i) for i in g], hoverinfo="text",
                        text=[nom(i).split(" · ")[1] if i in voisins else "" for i in g], textposition="top center", marker=dict(size=[22 if i == sel else 13 for i in g]))
    fig.update_xaxes(visible=False); fig.update_yaxes(visible=False); chart(fig, 600)
    a, b = st.columns(2); a.subheader("Propriétés"); a.json(N[sel][1])
    b.subheader("Relations"); b.dataframe([dict(Départ=nom(x), Relation=t, Arrivée=nom(y), Propriétés=str(p or "")) for x, y, t, p in E if sel in (x, y)], hide_index=True)


def optimisation():
    st.title("Optimisation et scénarios"); t = table(data()["source"])
    st.info("Consommer le moins n’est pas forcément le meilleur compromis : chaque résultat dépend des pondérations. Les scénarios 4 et 5 ne sont pas universellement optimaux.")
    st.latex(r"\min \sum_k w_k \frac{f_k}{f_k^{nadir}-f_k^{ideal}}")
    st.caption("Idéal et nadir : meilleure et pire valeur de chaque critère lorsque les quatre sont optimisés séparément. Le front ci-dessous est un export du notebook, non recalculé ici.")
    sel = st.multiselect("Scénarios à comparer", list(SCENARIOS), default=list(SCENARIOS), format_func=lambda i: f"{i}. {SCENARIOS[i][0]}")
    t = t[t.scenario.isin(sel)]
    cols = st.columns(2)
    for k, (col, titre) in enumerate(NOMS.items()):
        with cols[k % 2]: chart(px.bar(t, x="nom", y=col, title=titre, labels={"nom": "", col: ""}), 280)
    st.subheader("Front de Pareto : coût et confort (flexibilité 2 h)")
    chart(px.line(read("results/pareto"), x="cout_keur", y="satisfaction_pts", markers=True, labels={"cout_keur": "Coût (k€)", "satisfaction_pts": "Confort (points)"}))
    st.write("Ralentir économise du carburant mais allonge la navigation et, dans ce modèle, augmente l’exposition à la houle : le risque monte et le confort baisse.")
    st.dataframe(t.drop(columns="statut").rename(columns=NOMS | {"scenario": "N°", "nom": "Scénario"}).round(1), hide_index=True)


def simulateur():
    st.title("Simulateur de navigation"); d = data()
    f = st.form("sim"); a, b = f.columns(2)
    tol = a.slider("Flexibilité horaire ± (h)", 0.0, 4.0, 2.0, .05); vmax = a.slider("Vitesse maximale (kn)", 14.0, 23.0, 23.0, .5)
    cw = a.slider("Surconsommation liée à la houle (c)", 0.0, .10, .03, .005); pssa = a.toggle("Activer la mesure PSSA")
    vp = a.slider("Vitesse en zone PSSA (kn), si activée", 10.0, 13.0, 13.0, .5)
    b.write("Pondérations des objectifs")
    w = {k: b.slider(n, 0.0, 1.0, v, .05) for k, n, v in [("cost", "Coût", 1.0), ("time", "Durée", 0.0), ("risk", "Risque", 0.0), ("sat", "Confort", 0.0)]}
    f.form_submit_button("Lancer le solveur", type="primary")
    if not sum(w.values()): return st.error("Au moins une pondération doit être non nulle.")
    d2 = d | {"ship": d["ship"] | {"v_max_kn": vmax}}; p = dict(tol_h=tol, c_wave=cw, cetaceans=pssa, v_pssa=vp)
    o = run(d2, w, **p); r = o["result"]; st.caption("La flexibilité de 2 h est une hypothèse de travail.")
    if not r:
        st.error("Scénario infaisable. " + o["message"]); return st.dataframe(Cruise(d2, Cfg(**p)).feasibility().rename(columns={"leg": "Tronçon", "tmin_h": "Durée minimale (h)", "dispo_h": "Temps disponible (h)", "ok": "Faisable"}), hide_index=True)
    ref = run_scenario(d, 0)["result"]; st.success("Scénario faisable : solution optimale recalculée.")
    kpis([(n, f"{r[k]:.1f} {u}", f"{r[k] - ref[k]:+.1f} vs référence") for n, k, u in [("Carburant", "fuel_t", "t"), ("Durée", "time", "h"), ("Risque", "risk", ""), ("Confort", "sat_pts", "pts"), ("CO₂ estimé", "emis", "t")]])
    st.dataframe(troncons(r), hide_index=True); st.subheader("Contraintes actives"); st.dataframe(contraintes(p, r, d2), hide_index=True)


def explication():
    st.title("Explication des décisions"); d = data(); n, o = choix(); r = o["result"]; p = o["params"]
    if n == 0: st.info("La référence n’est pas optimisée : vitesse de service constante de 21 kn.")
    else:
        st.write("Poids des objectifs : " + ", ".join(f"{ {'cost':'coût','time':'durée','risk':'risque','sat':'confort'}[k]} {v:.0%}" for k, v in o["weights"].items()))
        st.write(f"Flexibilité ±{p['tol_h']:.0f} h · escale minimale {p['min_stay_h']:.0f} h · PSSA {'activée' if p['cetaceans'] else 'désactivée'}")
    act = contraintes(p, r)
    for x in r["legs"].itertuples():
        with st.expander(f"{x.leg} · {x.trajet} : {x.vitesse_kn:.1f} kn pendant {x.duree_h:.1f} h"):
            st.write(f"Distance {x.distance_nm:.0f} nm, houle moyenne {x.hs_moy_m:.2f} m, carburant {x.carburant_t:.1f} t. L’horaire publié exige {x.v_requise_kn:.1f} kn.")
            st.write("Contraintes actives : " + (", ".join(act[act["Tronçon"] == x.leg]["Contrainte active"]) or "aucune ; la vitesse résulte de l’arbitrage entre objectifs."))
    if n:
        st.subheader("Et sans une contrainte ?")
        quoi = st.radio("Comparer avec", ["Sans flexibilité horaire", "Avec flexibilité de 2 h", "PSSA inversée"], horizontal=True)
        chg = {"Sans flexibilité horaire": dict(tol_h=0.0), "Avec flexibilité de 2 h": dict(tol_h=2.0), "PSSA inversée": dict(cetaceans=not p["cetaceans"])}[quoi]
        alt = run(d, o["weights"], **(p | chg))
        if alt["result"]:
            kpis([(nom, f"{alt['result'][k]:.1f}", f"{alt['result'][k] - r[k]:+.1f} vs scénario {n}") for nom, k in [("Carburant (t)", "fuel_t"), ("Durée (h)", "time"), ("Risque", "risk"), ("Confort", "sat_pts")]])
        else: st.error(alt["message"])
    st.subheader("Indicateurs : formules, unités, statut"); st.dataframe(FORMULES, hide_index=True)
    st.subheader("Provenance des données"); st.dataframe(read("provenance"), hide_index=True)


def meteo():
    w = read("leg_zone").merge(read("weather_zones"), on="zone_id")
    fig = px.bar(w.groupby("leg_id", as_index=False)[["hs_mean_m", "hs_max_m"]].max().rename(columns={"hs_mean_m": "Moyenne", "hs_max_m": "Maximale"}),
                 x="leg_id", y=["Moyenne", "Maximale"], barmode="group", title="Houle par tronçon (m), données de modèle", labels={"leg_id": "", "value": "m", "variable": ""})
    fig.add_hline(y=1.5, line_dash="dot", annotation_text="Seuil de classement 1,5 m"); chart(fig)
    st.dataframe(w[["leg_id", "name", "hs_mean_m", "hs_max_m"]].rename(columns={"leg_id": "Tronçon", "name": "Zone", "hs_mean_m": "Houle moy. (m)", "hs_max_m": "Houle max. (m)"}), hide_index=True)
    for r in read("regulations").itertuples():
        with st.expander(f"{r.reg_id} · {'Obligatoire' if r.mandatory else 'Volontaire'} · {r.name[:70]}"):
            st.write(r.name); st.caption(f"Statut : {r.statut} · Source : {r.source}"); st.write("Contrainte du solveur : " + ("oui, si la mesure PSSA est activée (13 kn : contrainte de scénario)" if r.reg_id == "R3" else "non, information seulement"))



def methodologie():
    """Page de synthèse des hypothèses, sources, indicateurs et limites du modèle."""
    st.title("Méthodologie et traçabilité")
    st.markdown("Cette page documente le périmètre de l’étude, les données mobilisées et la manière dont les résultats sont construits.")

    st.subheader("Démarche de l’étude")
    etapes = [
        ("01 · Structurer", "Le graphe de connaissances organise les entités du voyage : navire, ports, tronçons, météo et réglementation."),
        ("02 · Extraire", "Les données utiles sont lues depuis Neo4j lorsque la connexion est configurée."),
        ("03 · Optimiser", "Le solveur OR-Tools compare les vitesses et horaires sur un itinéraire commercial fixé, sous contraintes de temps et de vitesse."),
        ("04 · Comparer", "Six scénarios permettent d’observer les compromis entre carburant, durée, risque modélisé et confort estimé."),
    ]
    cols = st.columns(4)
    for col, (titre, desc) in zip(cols, etapes):
        with col:
            st.markdown(f"**{titre}**")
            st.caption(desc)

    st.subheader("Sources et traçabilité des données")
    prov = read("provenance")
    if not prov.empty:
        st.dataframe(prov.rename(columns={"jeu":"Jeu de données", "source":"Source", "statut":"Statut", "date":"Période / date"}), hide_index=True, use_container_width=True)
    params = read("parameters")
    if not params.empty:
        st.markdown("**Paramètres du navire et du modèle**")
        cols_show = [c for c in ["name", "value", "unit", "statut", "source"] if c in params.columns]
        st.dataframe(params[cols_show].rename(columns={"name":"Paramètre", "value":"Valeur", "unit":"Unité", "statut":"Qualification", "source":"Origine / justification"}), hide_index=True, use_container_width=True)

    st.subheader("Indicateurs : définition et interprétation")
    st.dataframe(FORMULES.rename(columns={"Indicateur":"Indicateur", "Formule":"Définition dans le modèle", "Unité":"Unité", "Source":"Donnée mobilisée", "Statut":"Interprétation"}), hide_index=True, use_container_width=True)
    st.caption("Les indicateurs de risque et de confort sont des indicateurs internes au modèle ; ils ne constituent ni une certification de sécurité ni une mesure directe de satisfaction passagers.")

    st.subheader("Hypothèses de modélisation")
    hypotheses = [
        ("Itinéraire", "Les ports et l’ordre des escales sont fixés ; le modèle n’optimise pas le choix des ports ni le tracé géographique."),
        ("Flexibilité horaire", "La flexibilité de ±2 h utilisée dans plusieurs scénarios est une hypothèse de travail, et non une donnée officielle."),
        ("Houle", "Les valeurs de houle proviennent d’un jeu de données associé aux zones et à la période étudiée ; elles sont utilisées comme entrées de modèle, pas comme prévisions actualisées."),
        ("PSSA", "Les parts de tronçons en zone PSSA (50 %, 80 %, 50 %) sont des hypothèses du projet. La mesure à 13 kn est activée uniquement dans le scénario correspondant."),
        ("Propulsion", "La puissance de propulsion de référence, la puissance hôtelière et la consommation spécifique sont des paramètres de calibration à confirmer."),
        ("Émissions", "Le CO₂ est estimé par proportionnalité avec le carburant au moyen du facteur 3,206 tCO₂/t retenu dans le modèle."),
        ("Tarif", "Le prix du carburant est un paramètre économique de scénario ; le coût carbone est nul par défaut."),
    ]
    st.dataframe(pd.DataFrame(hypotheses, columns=["Élément", "Hypothèse retenue"]), hide_index=True, use_container_width=True)

    st.subheader("Périmètre et limites d’interprétation")
    limites = [
        "L’étude porte sur l’optimisation des vitesses et des horaires sur un itinéraire commercial prédéfini ; elle ne réalise pas de routage météo-optimal.",
        "Les horaires du scénario doivent encore être accompagnés d’une référence documentaire vérifiable.",
        "Les géométries précises des zones PSSA et ECA ne sont pas intégrées à la cartographie ; les tronçons concernés sont identifiés à partir des données tabulaires disponibles.",
        "La conformité SOx ne peut pas être évaluée sans information vérifiée sur la teneur en soufre du carburant effectivement utilisé.",
        "Les résultats dépendent des hypothèses et paramètres d’entrée ; ils constituent une aide à la comparaison de scénarios, pas une consigne opérationnelle de navigation.",
        "La disponibilité de Neo4j dépend de la configuration de connexion. La source de données active est indiquée dans la barre latérale de l’application.",
    ]
    for item in limites:
        st.markdown(f"- {item}")

    st.subheader("Pistes d’amélioration")
    st.markdown("Intégrer des horaires sourcés et actualisés, des géométries réglementaires validées, des données météo dynamiques, une caractérisation documentée du carburant et un modèle de routage permettant de comparer plusieurs itinéraires.")


def pdf(n, o, act):
    from reportlab.lib import colors
    from reportlab.lib.styles import getSampleStyleSheet
    from reportlab.platypus import Paragraph, SimpleDocTemplate, Table, TableStyle
    S = getSampleStyleSheet(); b = io.BytesIO(); r = o["result"]; s = data()["ship"]
    txt = lambda x: str(x).replace("→", "-").replace("₂", "2").replace("δ", "d")
    P = lambda x, k="BodyText": Paragraph(txt(x), S[k])
    def T(df):
        t = Table([[P(c) for c in df.columns]] + [[P(v) for v in row] for row in df.values], repeatRows=1)
        t.setStyle(TableStyle([("GRID", (0, 0), (-1, -1), .3, colors.grey), ("BACKGROUND", (0, 0), (-1, 0), colors.HexColor("#CDEDF0"))])); return t
    ref = run_scenario(data(), 0)["result"]
    comp = pd.DataFrame([[nom, f"{r[k]:.1f}", f"{ref[k]:.1f}"] for nom, k in [("Carburant (t)", "fuel_t"), ("CO2 estimé (t)", "emis"), ("Durée (h)", "time"), ("Risque", "risk"), ("Confort (pts)", "sat_pts")]], columns=["Indicateur", "Scénario", "Référence"])
    hs = [f"{x.leg} : houle maximale {x.hs_max_m:.2f} m" for x in r["legs"].query("hs_max_m > 1.5").itertuples()]
    story = [P("NÉRÉIDE : rapport de voyage", "Title"), P(f"Navire : {s['name']}, {s['length_m']} m, {s['gt']} GT. Source des données : {data()['source']}."),
             P(f"Scénario {n} : {SCENARIOS[n][0]}", "Heading2"), T(comp), P("Itinéraire et résultats par tronçon", "Heading2"), T(troncons(r)),
             P("Contraintes actives", "Heading2"), T(act) if len(act) else P("Aucune."), P("Alertes", "Heading2"), *[P(x) for x in hs or ["Aucune alerte de houle."]],
             P("Limites scientifiques", "Heading2"), *[P("• " + x) for x in LIMITES]]
    SimpleDocTemplate(b, title="Rapport de voyage").build(story); return b.getvalue()


def rapports():
    st.title("Rapports et exports"); n, o = choix(); act = contraintes(o["params"], o["result"])
    st.dataframe(troncons(o["result"]), hide_index=True)
    st.download_button("Télécharger le rapport PDF", pdf(n, o, act), f"rapport_scenario_{n}.pdf", "application/pdf")
    st.download_button("Télécharger les tronçons en CSV", troncons(o["result"]).to_csv(index=False).encode("utf-8-sig"), f"troncons_{n}.csv", "text/csv")
    st.download_button("Télécharger les six scénarios en CSV", table(data()["source"]).rename(columns=NOMS).to_csv(index=False).encode("utf-8-sig"), "scenarios.csv", "text/csv")


PAGES = [(accueil, "Accueil"), (dashboard, "Centre de contrôle"), (navigation, "Navigation et itinéraire"), (graphe, "Graphe de connaissances"),
         (optimisation, "Optimisation et scénarios"), (simulateur, "Simulateur de navigation"), (explication, "Explication des décisions"),
         (meteo, "Météo et réglementation"), (rapports, "Rapports et exports"),
         (methodologie, "Méthodologie et traçabilité")]
