# Connecter Locus à Muse (pas à pas)

Locus tourne sur ton PC. Muse (cloud) ne peut le joindre que par une adresse HTTPS publique protégée par un jeton. Tailscale Funnel fournit cette adresse gratuitement.

## Avant de commencer
- Locus installé (`INSTALLER_LOCUS.bat`) et lancé avec le raccourci du Bureau.
- Un compte Tailscale gratuit (connexion Google, Microsoft, Apple ou GitHub).
- Le PC doit rester allumé avec Locus ouvert pour que Muse puisse répondre.

## Étape 1 - Activer l'adresse publique
1. Clic droit sur `scripts\ACTIVER_MUSE.bat` puis **Exécuter en tant qu'administrateur**.
2. Si Tailscale affiche « Logged out », clique sur son icône près de l'horloge, **Log in**, puis connecte-toi.
3. Si un lien `https://login.tailscale.com/f/funnel...` apparaît, ouvre-le, accepte d'activer **Funnel**, puis relance le script.
4. Le script affiche une adresse `https://NOM.tailXXXX.ts.net` et un jeton secret. Il les enregistre dans `data\muse_infos.txt`.

## Étape 2 - Renseigner `.env`
Ouvre le fichier `.env` (à la racine ; copie `.env.example` si absent) et vérifie ces deux lignes :

```
LOCUS_API_TOKEN=le_jeton_affiche_par_le_script
LOCUS_PUBLIC_HOST=NOM.tailXXXX.ts.net
```

Pour `LOCUS_PUBLIC_HOST`, mets l'adresse sans `https://` et sans `/mcp/`.

## Étape 3 - Redémarrer Locus
1. Ferme toutes les fenêtres noires de Locus.
2. Si besoin, dans PowerShell : `taskkill /F /IM python.exe`.
3. Relance Locus avec le raccourci du Bureau.

## Étape 4 - Connecter Muse
Envoie ce message à Muse (remplace l'adresse) :

```
Crée un connecteur personnalisé nommé Locus.
Transport : Streamable HTTP distant.
URL : https://NOM.tailXXXX.ts.net/mcp/
Authentification : jeton Bearer. Demande-moi le jeton via l'invite sécurisée d'identifiants, pas dans ce chat.
Liste tous les outils du serveur, teste list_properties et get_calendar_countdown, puis enregistre le connecteur comme compétence réutilisable.
```

Colle le jeton uniquement dans l'invite sécurisée de Muse, jamais dans le chat.

## Dépannage
| Message | Cause | Solution |
|---|---|---|
| 421 Invalid Host header | Le nom public n'est pas autorisé ou Locus n'a pas redémarré | Vérifie `LOCUS_PUBLIC_HOST` dans `.env`, ferme tout, relance |
| 401 Unauthorized | Jeton absent ou faux | Recopie le jeton de `.env` sans espace |
| Muse ne joint pas le serveur | Locus fermé ou PC éteint | Ouvre Locus ; teste `https://NOM.tailXXXX.ts.net/api/health` |

## Sécurité
- Ne publie jamais `.env`, `data\` ni ton jeton. Si le jeton a été partagé, remplace-le dans `.env` et relance Locus.
- Les outils d'écriture de Muse créent des propositions en attente de validation humaine. Aucun e-mail n'est envoyé automatiquement.
