# Connecter Muse — guide simple

## Principe
Muse vit dans le cloud : il ne voit pas ton PC. Locus ouvre donc une porte sécurisée (adresse HTTPS gratuite via Tailscale Funnel) et protégée par un jeton secret. Cette adresse **ne change plus** après la configuration.

- Quand Locus est ouvert sur le PC (raccourci du Bureau), Muse peut lire les biens, loyers, échéances, calculs IRL/charges/impôts.
- Quand le PC est éteint ou Locus fermé, Muse ne peut plus y accéder (la porte ne répond pas).
- Muse ne peut rien envoyer ni modifier seul : ses actions arrivent dans *Documents & Muse > Validations en attente* et il faut cliquer sur Valider.

## Une seule fois, sur le PC qui fait tourner Locus
1. Installer Locus (`INSTALLER_LOCUS.bat`), puis lancer une fois le raccourci Locus.
2. Double-cliquer `scripts\ACTIVER_MUSE.bat`, accepter l'autorisation administrateur.
3. Se connecter au compte Tailscale (gratuit, personnel) quand la page web s'ouvre, accepter « Funnel » si demandé.
4. Le script affiche l'adresse `https://nom-du-pc.xxxx.ts.net` et le jeton (aussi dans `data\muse_infos.txt`).

## Dans Muse (une seule fois)
Créer un connecteur personnalisé MCP :
- URL : `https://nom-du-pc.xxxx.ts.net/mcp/` (avec la barre finale)
- Authentification : jeton Bearer → coller le jeton dans le champ sécurisé du connecteur.

Puis dans un chat : « Liste les outils du connecteur Locus et appelle `list_properties` et `get_calendar_countdown`. »

## Limites connues
- Gratuit, mais nécessite un compte Tailscale (usage personnel) et un PC allumé.
- Muse ne se « lance » pas tout seul : on ouvre Muse sur le téléphone, il se reconnecte au connecteur déjà configuré.
- Ce que Muse mémorise de son côté dépend de Muse, pas de Locus.
