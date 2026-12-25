"""Requêtes du solveur, copiées du notebook."""
Q_LEGS = '''MATCH (a:Port)<-[:DEPARTS_FROM]-(l:Leg)-[:ARRIVES_AT]->(b:Port)
RETURN l.leg_id AS leg_id, a.port_id AS from_port, b.port_id AS to_port, l.distance_nm AS distance_nm,
       l.dep_h AS dep_h, l.arr_h AS arr_h ORDER BY l.dep_h'''
Q_WZ = '''MATCH (l:Leg)-[c:CROSSES]->(z:WeatherZone)
RETURN l.leg_id AS leg_id, z.name AS zone, c.hs_mean_m AS hs_mean_m, c.hs_max_m AS hs_max_m'''
Q_SPEED = '''MATCH (l:Leg)-[c:CROSSES]->(:RegulatoryZone)-[:HAS_RULE]->(g:Regulation {type:'vitesse'})
RETURN l.leg_id AS leg_id, c.share AS share, c.statut AS statut_part, g.reg_id AS reg_id,
       g.speed_limit AS speed_limit, g.speed_limit_min AS speed_limit_min, g.mandatory AS mandatory, g.min_gt AS min_gt'''

