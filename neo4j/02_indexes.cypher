// Index (L3). L'index sur PLAYED.t sert aux requêtes par fenêtre de temps (rafales, L4 et L5).

// @index_played_t
CREATE INDEX played_t IF NOT EXISTS FOR ()-[g:PLAYED]-() ON (g.t);

// @attente_index
CALL db.awaitIndexes(1800);
