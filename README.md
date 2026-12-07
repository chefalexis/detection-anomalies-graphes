# Détecter des anomalies à partir de la structure d'un graphe

Projet de groupe (Sujet 3). Le but est d'étudier **dans quelles conditions la structure d'un graphe aide à détecter des anomalies** que les propriétés des objets ne suffisent pas à révéler.

Exemple : une transaction au montant tout à fait normal peut faire partie d'un **cycle** d'argent (A → B → C → A). Ce cycle ne se voit que dans le graphe.

## Ce qu'on doit produire

1. **Choisir et préparer un jeu de données** dont les objets sont reliés entre eux (entités, attributs, relations).
2. **Construire le Property Graph dans Neo4j** : types de nœuds et de relations, propriétés, contraintes, index.
3. **Définir précisément ce qu'est une anomalie** pour notre problème.
4. **Écrire au moins 2 stratégies de détection** : une fondée sur les **propriétés**, une sur la **structure**, et éventuellement une qui **combine** les deux. Chaque stratégie produit un score ou un classement.
5. **Comparer ces stratégies** sur des anomalies connues ou injectées. On mesure le rappel, les faux positifs et les faux négatifs, la qualité du classement et le temps d'exécution.
6. **Faire varier le graphe** : taille, densité, distribution des degrés, communautés, proportion d'anomalies, bruit.
7. **Conclure** : quand la structure apporte-t-elle vraiment une information utile ?

## Organisation du dépôt

| Dossier / fichier | Contenu |
|---|---|
| [`data/`](data/) | Scripts de téléchargement ou de génération des données. **Pas de gros fichiers** (ils sont ignorés par Git). |
| [`neo4j/`](neo4j/) | Scripts Cypher : contraintes, index, import. |
| [`strategies/`](strategies/) | Une stratégie de détection par fichier (propriétés, structure, combinée). |
| [`experiments/`](experiments/) | Protocole expérimental, injection d'anomalies, mesures. |
| [`results/`](results/) | CSV de résultats et graphiques. |
| [`JOURNAL.md`](JOURNAL.md) | Journal de bord du groupe : avancées, décisions, blocages. |

Chaque dossier contient un `README.md` qui détaille ce qu'on y met.

**Données Lichess (branche `lichess`)** : les données ne sont pas sur GitHub. Chacun les régénère chez lui
avec le code du dépôt et le sel reçu en privé. Marche à suivre :
[`data/README.md` → Récupérer les données Lichess](data/README.md#récupérer-les-données-lichess).

## Démarrer

```bash
git clone <url-du-depot>
cd detection-anomalies-graphe

# Lancer Neo4j en local (Docker requis)
docker compose up -d
# Interface : http://localhost:7474  (identifiants : neo4j / password)

# Environnement Python
python -m venv .venv && source .venv/bin/activate   # Windows : .venv\Scripts\activate
pip install -r requirements.txt
```

## Règles de travail

- **Une branche par tâche** (`data/import-transactions`, `strategie/degre`…), puis une *pull request* relue par un autre membre avant de fusionner dans `main`.
- **Toute décision va dans le `JOURNAL.md`**, même si elle a été prise sur le canal de discussion.
- **Tout doit être reproductible** : on doit pouvoir régénérer les données, reconstruire la base Neo4j et relancer une expérience avec un script.
- Les résultats indiquent toujours **la graine aléatoire et les paramètres** utilisés.

## Membres

| Nom | Rôle principal |
|---|---|
| … | … |
| … | … |
| … | … |
