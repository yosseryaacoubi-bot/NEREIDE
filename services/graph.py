"""Graphe : lecture réelle Neo4j, sinon reconstitution depuis les CSV."""
from .data_service import read


def neo4j_graph(cfg):
    from neo4j import READ_ACCESS, GraphDatabase
    with GraphDatabase.driver(cfg["uri"], auth=(cfg["user"], cfg["password"]), connection_timeout=8) as d:
        with d.session(default_access_mode=READ_ACCESS) as s:
            N = {r["i"]: (r["l"][0], dict(r["p"])) for r in s.run(
                "MATCH (n) RETURN elementId(n) AS i, labels(n) AS l, properties(n) AS p")}
            E = [(r["a"], r["b"], r["t"], dict(r["p"])) for r in s.run(
                "MATCH (a)-[r]->(b) RETURN elementId(a) AS a, elementId(b) AS b, type(r) AS t, properties(r) AS p")]
    return N, E


def snapshot_graph():
    N, E = {}, []
    for label, table, key in [("Ship", "ship", "ship_id"), ("Port", "ports", "port_id"), ("Leg", "legs", "leg_id"),
                              ("WeatherZone", "weather_zones", "zone_id"), ("RegulatoryZone", "regulatory_zones", "zone_id"),
                              ("Regulation", "regulations", "reg_id"), ("Parameter", "parameters", "param_id")]:
        for r in read(table).to_dict("records"):
            N[r[key]] = (label, r)
    legs = read("legs")
    for r in legs.itertuples():
        N["route:" + r.route_id] = ("Route", {"route_id": r.route_id})
        E += [(r.leg_id, r.from_port, "DEPARTS_FROM", {}), (r.leg_id, r.to_port, "ARRIVES_AT", {}), (r.leg_id, "route:" + r.route_id, "PART_OF", {})]
    E += [("S1", "route:" + r, "OPERATES", {}) for r in legs.route_id.unique()]
    E += [("S1", p, "HAS_PARAMETER", {}) for p in read("parameters").param_id]
    for t in ("leg_zone", "leg_regzone"):
        E += [(r["leg_id"], r["zone_id"], "CROSSES", r) for r in read(t).to_dict("records")]
    E += [(r.zone_id, r.reg_id, "HAS_RULE", {}) for r in read("regzone_rule").itertuples()]
    return N, E
