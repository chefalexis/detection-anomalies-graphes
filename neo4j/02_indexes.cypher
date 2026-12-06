//  L'index sur PLAYED.t sert aux requêtes par fenêtre de temps

// @index_played_t
CREATE INDEX played_t IF NOT EXISTS FOR ()-[g:PLAYED]-() ON (g.t);

// @attente_index
CALL db.awaitIndexes(1800);
