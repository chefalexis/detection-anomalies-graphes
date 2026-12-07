// Contrôles (L3), lecture seule. Exécutés par neo4j/checks.py, qui compare aux tables Parquet.

// @noeuds_player
MATCH (p:Player) RETURN count(p) AS n;

// @relations_played
MATCH ()-[g:PLAYED]->() RETURN count(g) AS n;

// @played_sans_plies
MATCH ()-[g:PLAYED]->() WHERE g.plies IS NULL RETURN count(g) AS n;

// @relations_pair
MATCH ()-[q:PAIR]->() RETURN count(q) AS n;

// @pair_mal_orientees
MATCH (u)-[q:PAIR]->(v) WHERE NOT u.hid < v.hid RETURN count(q) AS n;

// @etiquettes
CALL db.labels() YIELD label RETURN collect(label) AS valeurs;

// @types
CALL db.relationshipTypes() YIELD relationshipType RETURN collect(relationshipType) AS valeurs;

// @cles_existantes
CALL db.propertyKeys() YIELD propertyKey RETURN collect(propertyKey) AS valeurs;

// @cles_noeuds
MATCH (p) UNWIND labels(p) AS l UNWIND keys(p) AS k RETURN l AS entite, collect(DISTINCT k) AS cles;

// @cles_relations
MATCH ()-[r]->() UNWIND keys(r) AS k RETURN type(r) AS entite, collect(DISTINCT k) AS cles;

// @versions
CALL dbms.components() YIELD name, versions, edition RETURN name, versions[0] AS version, edition;

// @plugins
RETURN gds.version() AS gds, apoc.version() AS apoc;
