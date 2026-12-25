# NÉRÉIDE
## Lancer sous Windows (Python 3.12, PowerShell)
    py -3.12 -m venv .venv
    .venv\Scripts\python -m pip install -r requirements-dev.txt
    .venv\Scripts\python -m streamlit run app.py
Tests : `.venv\Scripts\python -m pytest`

## Neo4j (facultatif)
Copier `.streamlit/secrets.toml.example` en `.streamlit/secrets.toml` (jamais sur GitHub), ou définir NEO4J_URI, NEO4J_USER, NEO4J_PASSWORD. Sans connexion, les CSV sont utilisés.

## Obtenir le lien public
1. Créer un dépôt GitHub et y envoyer le contenu de ce dossier (`app.py` à la racine).
2. Sur https://share.streamlit.io : Create app, choisir le dépôt, fichier `app.py`, puis Python 3.12 dans Advanced settings.
3. Pour Neo4j : coller le contenu de secrets.toml dans Secrets.
4. Deploy, puis copier l’adresse en `.streamlit.app` et la tester en navigation privée.

## Terminé
Dix modules, six scénarios, simulateur relançant le solveur, exports PDF et CSV, page finale « Méthodologie et traçabilité », repli CSV.
## Limites
Neo4j réel non testé ; application non publiée. Itinéraire fixé, houle figée, parts PSSA hypothétiques. Carte et graphe de secours indicatifs. Les figures PNG du notebook sont remplacées par des graphiques interactifs.
