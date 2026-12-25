"""Chargement de l'instance : Neo4j (lecture seule), sinon instantané CSV."""
from pathlib import Path
import pandas as pd
from .queries import Q_LEGS, Q_SPEED, Q_WZ

DATA = Path(__file__).resolve().parents[1] / "data"


def read(name):
    return pd.read_csv(DATA / f"{name}.csv")


def load_snapshot():
    zones = read("weather_zones")[["zone_id", "name"]].rename(columns={"name": "zone"})
    wz = read("leg_zone").merge(zones, on="zone_id")[["leg_id", "zone", "hs_mean_m", "hs_max_m"]]
    speed = (read("leg_regzone").rename(columns={"statut": "statut_part"})
             .merge(read("regzone_rule"), on="zone_id")
             .merge(read("regulations").drop(columns="statut"), on="reg_id")
             .query("type == 'vitesse'"))
    speed = speed[["leg_id", "share", "statut_part", "reg_id", "speed_limit",
                   "speed_limit_min", "mandatory", "min_gt"]]
    legs = read("legs")[["leg_id", "from_port", "to_port", "distance_nm", "dep_h", "arr_h"]]
    return dict(ship=read("ship").iloc[0].to_dict(), ports=read("ports")[["port_id", "name"]],
                legs=legs.sort_values("dep_h"), wz=wz, speed=speed,
                source="Instantané CSV", warning=None)


def load_neo4j(cfg):
    from neo4j import READ_ACCESS, GraphDatabase
    with GraphDatabase.driver(cfg["uri"], auth=(cfg["user"], cfg["password"]),
                              connection_timeout=8, max_transaction_retry_time=8) as driver:
        with driver.session(default_access_mode=READ_ACCESS) as session:
            def run(query):
                return pd.DataFrame([r.data() for r in session.run(query)])
            ship = run("MATCH (s:Ship {ship_id:'S1'}) RETURN properties(s) AS p")["p"].iloc[0]
            data = dict(ship=dict(ship),
                        ports=run("MATCH (p:Port) RETURN p.port_id AS port_id, p.name AS name"),
                        legs=run(Q_LEGS), wz=run(Q_WZ), speed=run(Q_SPEED),
                        source="Neo4j", warning=None)
    if len(data["legs"]) != 6 or len(data["wz"]) != 8:
        raise ValueError("Graphe incomplet")
    return data


def load_instance(neo4j_cfg=None):
    if neo4j_cfg:
        try:
            return load_neo4j(neo4j_cfg)
        except Exception as exc:  # repli volontaire, signalé à l'écran
            data = load_snapshot()
            data["warning"] = f"Neo4j indisponible ({type(exc).__name__}) : données de secours."
            return data
    return load_snapshot()
