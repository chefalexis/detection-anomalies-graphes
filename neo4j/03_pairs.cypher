// Agrégats de paires : une relation (u)-[:PAIR]->(v) par paire non orientée {u, v}, avec u.hid < v.hid.
// Définitions du préenregistrement, section 2 (valeurs vues du côté de u) :
//   n        nombre de parties de la paire
//   s_u      part des points de u
//   a        |2 s_u − 1|
//   d_u      somme des rd de u contre v (rd NULL compté comme 0 : w_rd et b_rd valent 0 et rd_absent = true)
//   burst24  nombre maximal de parties sur une fenêtre glissante [t ; t + 24 h], bornes incluses
//   E        moyenne de e = 1 / (1 + 10^((Elo_v − Elo_u)/400)), Elo du moment . forlule de l elo
//   z        (s_u − E) / sqrt(max(E(1 − E), 10⁻⁴) / n)
// Les relations PAIR existantes sont d'abord supprimées : le fichier peut être relancé.

// @suppression_pair
MATCH ()-[q:PAIR]->()
CALL (q) { DELETE q } IN TRANSACTIONS OF 50000 ROWS;

// @creation_pair
MATCH (u:Player)
CALL (u) {
  MATCH (u)-[g:PLAYED]-(v:Player)
  WHERE u.hid < v.hid
  WITH v, g, startNode(g) = u AS u_blancs
  WITH v, g,
       CASE WHEN u_blancs THEN g.res ELSE 1.0 - g.res END AS pts,
       CASE WHEN u_blancs THEN g.w_rd ELSE g.b_rd END AS rd,
       CASE WHEN u_blancs THEN g.w_elo ELSE g.b_elo END AS elo_u,
       CASE WHEN u_blancs THEN g.b_elo ELSE g.w_elo END AS elo_v
  WITH v, count(*) AS n, sum(pts) AS points, sum(rd) AS d_u,
       sum(1.0 / (1.0 + 10.0 ^ ((elo_v - elo_u) / 400.0))) AS somme_e,
       collect(g.t.epochSeconds) AS ts
  CALL (ts) {
    UNWIND ts AS t0
    RETURN max(size([t IN ts WHERE t >= t0 AND t <= t0 + 86400])) AS burst24
  }
  WITH v, n, points / n AS s_u, d_u, somme_e / n AS E, burst24
  CREATE (u)-[:PAIR {
    n: n, s_u: s_u, a: abs(2 * s_u - 1), d_u: d_u, burst24: burst24, E: E,
    z: (s_u - E) / sqrt((CASE WHEN E * (1 - E) < 1.0e-4 THEN 1.0e-4 ELSE E * (1 - E) END) / n)
  }]->(v)
} IN TRANSACTIONS OF 1000 ROWS;
