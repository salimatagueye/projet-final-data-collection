# Projet final - Data Collection

Collecte, nettoyage et visualisation d'annonces de voitures au Sénégal, avec une application Streamlit.

## Liens
- Application déployée : _à compléter (lien Streamlit Cloud)_
- Vidéo de présentation : _à compléter_

## Sources de données
- Dakar-Auto : https://dakar-auto.com/senegal/voitures-4
- Gaaraas : https://www.gaaraas.com/fr/users/dakar-auto

## Contenu du dépôt
- `app.py` : application Streamlit avec quatre options : scraping avec Selenium, téléchargement des données brutes, dashboard des données nettoyées, formulaires d'évaluation
- `transport.db` : base de données SQLite (table `auto` pour Dakar-Auto et table `auto_garage` pour Gaaraas)
- `data/` : données brutes collectées avec l'extension Web Scraper, sans nettoyage
- Notebooks Selenium : scraping et nettoyage des deux sources
- `requirements.txt` et `packages.txt` : dépendances (bibliothèques Python et Chromium)
- `.streamlit/config.toml` : thème de l'application

## Méthodes de collecte
1. **Selenium (avec code)** : scraping et nettoyage des deux sources (prix, kilométrage et année convertis en nombres, doublons supprimés).
2. **Web Scraper (extension Chrome, sans code)** : données brutes, non nettoyées. Seul le titre est séparé en marque, modèle et année avec pandas.

## Variables collectées
- **Dakar-Auto** : marque, modèle, année, état, prix, kilométrage, transmission, carburant, vendeur, URL de l'image, catégorie du véhicule.
- **Gaaraas** : marque, modèle, année, prix, kilométrage, boîte de vitesses, région de vente.

## Limites
- **Dakar-Auto** : 1000 pages scrapées avec Selenium (environ 20 000 annonces) sur environ 2780 pages du site, en raison de limites techniques.
- **Gaaraas** : seules 13 pages contiennent des annonces (245 voitures) ; les pages suivantes sont vides.
- Le scraping Selenium depuis l'application déployée peut être limité par l'environnement du serveur.

## Lancer l'application en local
```
pip install -r requirements.txt
streamlit run app.py
```
Google Chrome doit être installé pour utiliser l'option de scraping.

## Évaluation de l'application
Deux formulaires d'évaluation (Kobo et Google Forms) sont accessibles depuis l'option **Evaluate the App**.
