# Tests de non-régression — V5.6.3

GitHub Actions exécute `Quiz tests` à chaque push et pull request. Le déploiement Pages existant reste indépendant pour cette première étape. Vérifier le résultat avant de considérer une version validée.

Sur Windows (facultatif) :

```powershell
py -m pip install -r requirements-test.txt
py -m playwright install chromium
py -m unittest discover -s tests -v
```

Les tests utilisent un serveur HTTP local, un CSV fictif, un Atlas fictif et un WAV silencieux généré en mémoire. Aucun appel audio à Cornell. Les service workers sont désactivés dans cette première suite : le partage Android et les mises à jour PWA restent à tester manuellement. Les tests ne modifient pas atlas_codes.csv ni les données personnelles.

Première exécution dans l'environnement de création bloquée par la politique Chromium (ERR_BLOCKED_BY_ADMINISTRATOR sur localhost). La première exécution GitHub reste à valider.

Test 11 : fixture au format eBird, 86 sons et 59 espèces, identifiants, auteurs, dates, lieux et notes fictifs. Ne pas utiliser cette fixture pour écouter des sons réels.
