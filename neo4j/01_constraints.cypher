// Contraintes (L3). À exécuter après `neo4j-admin database import full`, serveur démarré.

// @contrainte_player_hid
CREATE CONSTRAINT player_hid IF NOT EXISTS FOR (p:Player) REQUIRE p.hid IS UNIQUE;
