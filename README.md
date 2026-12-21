# Locus — gestion locative locale

Application locale (Windows) pour gérer plusieurs logements : loyers, quittances, charges, révision IRL, impôts, documents PDF, veille légale et assistant Meta Muse. Vos données sont **stockées sur votre PC** (`data/locus.db`) et ne quittent votre ordinateur que si vous connectez Muse (voir ci-dessous).

## Ce que fait Locus

- Suit plusieurs logements, locataires, baux et loyers dans une application qui tourne sur votre PC, sans cloud.
- Génère des avis d'échéance, des reçus et des quittances en PDF, et des brouillons d'e-mail (jamais envoyés automatiquement).
- Calcule la révision de loyer (IRL), la régularisation des charges (décret 87-713) et un comparatif fiscal (micro-foncier ou réel, LMNP).
- Affiche un compte à rebours des échéances et alerte sur les règles clés, par exemple le gel du loyer pour les DPE F et G.
- Se connecte à l'assistant Meta Muse, qui peut lire vos données et proposer des actions. Chaque écriture reste une proposition en attente : vous validez avant qu'elle soit enregistrée.

## Confidentialité : ce qui reste local, ce que Muse peut lire

- **Sans Muse** : tout reste sur votre PC. Rien n'est envoyé sur Internet.
- **Avec Muse connecté** : Muse interroge votre Locus à travers une adresse HTTPS protégée par votre jeton. Les informations qu'il demande (biens, loyers, échéances, locataires, documents, selon les outils) sont alors transmises à Muse (Meta) et soumises à ses conditions d'utilisation. Ne connectez Muse que si vous êtes à l'aise avec cela.
- **Contrôle** : Muse n'a accès qu'aux outils listés plus bas. Il fonctionne seulement quand Locus est ouvert sur votre PC ; fermez Locus ou désactivez le tunnel pour couper l'accès. Pour révoquer définitivement, changez `LOCUS_API_TOKEN` dans `.env`.

## Besoin d'aide ? Demandez à une IA

Vous pouvez coller le contenu de ce README (ou l'adresse de ce dépôt) dans l'assistant IA de votre choix et lui demander de vous guider pas à pas : installation, `.env`, connexion à Muse, dépannage. Ne lui donnez jamais votre jeton ni le contenu de votre `.env`.

## Pour l'utilisateur (1 clic)

1. Installez Python 3.12 ou plus récent depuis python.org (cochez « Add to PATH »).
2. Double-cliquez sur `scripts\lancer_locus.bat`. Au premier lancement, l'installation se fait seule (quelques minutes), puis le navigateur s'ouvre sur `http://127.0.0.1:8765/`.
3. Les logements marqués **[EXEMPLE]** sont fictifs : modifiez-les ou ajoutez les vôtres dans *Biens & Baux*.
4. Pour garder les données, laissez la fenêtre noire ouverte pendant l'utilisation.

**Ajouter un PDF** : sur l'Accueil, glissez le fichier dans « Déposer un PDF pour Muse ». Locus le lit, propose un classement et vous pose une question. Un document déjà déposé (même contenu) est ignoré.

**Comprendre les alertes**
- *J-3, J-2, J-1, Aujourd'hui, En retard* : compte à rebours des échéances.
- *Avis d'échéance* = avant paiement ; *Reçu* = paiement partiel ; *Quittance* = paiement complet uniquement.
- *Courrier papier requis* : le locataire n'a pas donné son accord écrit pour recevoir ses quittances par e-mail.
- *DPE F/G* : loyer gelé ; G interdit à la location depuis le 01/01/2025.
- Barre orange en haut : le serveur est éteint, relancez `lancer_locus.bat`.

**Sauvegarde** : une copie de la base est faite chaque nuit dans `data\backups`. `scripts\sauvegarde.bat` crée une archive ZIP (chiffrez-la avec 7-Zip avant tout envoi).

> Les calculs fiscaux sont une aide préparatoire : ils ne remplacent pas un conseil fiscal ni la télédéclaration sur impots.gouv.fr.

## Connecter Muse (chacun avec son propre jeton et sa propre adresse)

Aucun jeton ni adresse n'est fourni dans ce dépôt : chaque utilisateur crée les siens sur son PC. Suivez le guide pas à pas : [docs/CONNECTER_MUSE.md](docs/CONNECTER_MUSE.md).

En résumé :
1. `LOCUS_API_TOKEN` dans `.env` = votre jeton personnel (généré par `setup_windows.ps1`, ou `python -c "import secrets;print(secrets.token_urlsafe(48))"`). Ne le partagez jamais.
2. Obtenez une adresse HTTPS publique (Tailscale Funnel via `scripts\ACTIVER_MUSE.bat`, ou `scripts\tunnel_cloudflare.bat`) et mettez son nom dans `LOCUS_PUBLIC_HOST` (sans `https://`).
3. Redémarrez Locus, puis demandez à Muse de créer un connecteur personnalisé vers `https://VOTRE-ADRESSE/mcp/` avec un jeton Bearer saisi dans son coffre sécurisé.

Outils en lecture seule : `list_properties`, `get_calendar_countdown`, `list_rent_status`, `calculate_irl_revision`, `simulate_charge_regularization`, `get_tax_summary`, `search_documents`, `read_muse_memory`, `get_legal_watch_updates`, `export_context_bundle`.
Outils en écriture (file `pending_approval`, validation dans *Documents & Muse*) : `draft_receipt_email`, `prepare_unpaid_reminder`, `save_muse_memory`, `classify_document`, `create_reminder`, `propose_charge_entry`.

Mode local : `python -m app.mcp_server` (stdio), sans exposition Internet.

## Pour le développeur

```
app/            API FastAPI, modèles SQLAlchemy, planificateur, MCP
app/rules/      règles métier pures (testées) : quittances, charges 87-713, IRL/DPE, zonage, impôts, impayés, calendrier
app/services/   PDF (ReportLab), .eml, documents, veille, sauvegarde, pont locus.html <-> SQLite
frontend/       locus.html + api.js (couche API, fallback hors-ligne)
scripts/        lancer_locus.bat/.ps1, setup_windows.ps1, ACTIVER_MUSE.bat, tunnel_cloudflare.bat
tests/          pytest
```

```
python -m venv .venv && .venv\Scripts\activate
pip install -r requirements.txt
python -m pytest
python -m app.main            # http://127.0.0.1:8765  (docs : /docs, OpenAPI 3.1 : /openapi.json)
python -m app.mcp_server      # MCP en stdio (Claude Desktop / Muse Code)
python -m app.cli import-zones zones.csv   # annexe officielle décret 2013-392 modifié (insee,commune,status,source)
```

Le zonage n'est jamais codé en dur par commune : seule la table `zone_reference` fait foi, une commune absente est affichée « à vérifier ».

### Sécurité
Écoute sur 127.0.0.1 ; toute requête passant par un tunnel exige le jeton Bearer et est limitée en débit ; CORS restreint ; noms de fichiers nettoyés et chemins contrôlés ; logs sans IBAN ni jeton ; `.gitignore` exclut `.env`, `data/`, bases, uploads, sauvegardes et `.eml`. Les données de démonstration sont fictives.
