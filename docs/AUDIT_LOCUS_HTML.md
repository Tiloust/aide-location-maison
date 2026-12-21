# Audit des deux frontends et fusion

Base retenue : `locus_gestion_locative.html` (clé `locus_v3_state`, design papier/notarial, 8 vues). Repris de `locus_private_property_office.html` : accord exprès art. 21 avec date/preuve, numérotation avis/reçu/quittance (A-/R-/Q-), délai de clause résolutoire 6 semaines / 2 mois selon la date du bail, code INSEE, régime fiscal par bien, journal d'envoi, file de validation.

| Clé localStorage | Contenu | Tables SQLite |
|---|---|---|
| properties[] | id texte, adresse, loyer, charges, DPE, zone, locataire, diagnostics, contacts | properties, leases, tenants (+ `extra.front` conserve tout champ inconnu) |
| receipts[] | id, period AAAA-MM, rentHC, charges, paid, status, payDate | rent_calls, payments |
| chargeItems[] | libellé, catégorie, montant, kind recup/proprio | charges_owner, charges_recoverable (classification imposée par le décret 87-713) |
| ledger[] | date ISO, type, cat2044, montant | ledger_entries |
| reminders[] | date ISO, catégorie, done | reminders, calendar_events |
| museDocs / museChat / museMemory | boîte PDF, fil, mémoire | documents, muse_inbox_threads, muse_memory |
| watchAlerts / watchLogs / watchConfig | veille | legal_watch_items, audit_logs, kv |
| regPeriod, theme, view, mcpConfig… | préférences | kv (le jeton n'est jamais stocké) |

Formats : dates ISO `AAAA-MM-JJ` (affichage JJ/MM/AAAA), montants en euros décimaux, IDs texte conservés.
