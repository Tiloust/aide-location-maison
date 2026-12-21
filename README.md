# Locus — gestion locative locale

Application locale (Windows) pour gérer plusieurs logements : loyers, quittances, charges, révision IRL, impôts, documents PDF, veille légale et assistant Meta Muse. Vos données restent **sur votre PC** (`data/locus.db`).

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

## Pour le développeur

```
app/            API FastAPI, modèles SQLAlchemy, planificateur, MCP
app/rules/      règles métier pures (testées) : quittances, charges 87-713, IRL/DPE, zonage, impôts, impayés, calendrier
app/services/   PDF (ReportLab), .eml, documents, veille, sauvegarde, pont locus.html <-> SQLite
frontend/       locus.html + api.js (couche API, fallback hors-ligne)
scripts/        lancer_locus.bat/.ps1, setup_windows.ps1, tunnel_cloudflare.bat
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

### Brancher Muse (Custom Connector)

1. Dans `.env`, `LOCUS_API_TOKEN` doit contenir un jeton long (généré par `setup_windows.ps1`).
2. Lancez Locus puis `scripts\tunnel_cloudflare.bat` : notez l'URL `https://xxxx.trycloudflare.com`.
3. URL du connecteur MCP (Streamable HTTP) : `https://xxxx.trycloudflare.com/mcp/` — authentification Bearer ; collez le jeton uniquement dans le coffre sécurisé de Muse, jamais dans le chat.
4. Texte à coller dans un nouveau chat muse.ai :

> Crée un Custom Connector MCP nommé « Locus » avec l'URL `https://xxxx.trycloudflare.com/mcp/` et une authentification par jeton Bearer (je saisis le jeton dans ton coffre sécurisé). Puis liste les outils disponibles et appelle `list_properties` et `get_calendar_countdown` pour tester.

Outils en lecture seule : `list_properties`, `get_calendar_countdown`, `list_rent_status`, `calculate_irl_revision`, `simulate_charge_regularization`, `get_tax_summary`, `search_documents`, `read_muse_memory`, `get_legal_watch_updates`, `export_context_bundle`.
Outils en écriture (file `pending_approval`, validation dans *Documents & Muse*) : `draft_receipt_email`, `prepare_unpaid_reminder`, `save_muse_memory`, `classify_document`, `create_reminder`, `propose_charge_entry`.

Mode local : `python -m app.mcp_server` (stdio), sans exposition Internet.

### Sécurité
Écoute sur 127.0.0.1 ; toute requête passant par un tunnel exige le jeton Bearer et est limitée en débit ; CORS restreint ; noms de fichiers nettoyés et chemins contrôlés ; logs sans IBAN ni jeton ; `.gitignore` exclut `.env`, `data/`, bases, uploads, sauvegardes et `.eml`.
