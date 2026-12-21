"""Commandes : python -m app.cli init | seed-demo | backup | import-zones fichier.csv (colonnes insee,commune,status,source)"""
import csv, sys
from .db import init_db, session_scope
from .models import ZoneReference
from . import seed
from .services import backup


def main(argv):
    cmd = argv[1] if len(argv) > 1 else "init"
    init_db()
    with session_scope() as db:
        seed.seed_reference(db)
        if cmd == "seed-demo":
            print("Démo créée" if seed.seed_demo(db) else "Base déjà remplie")
        elif cmd == "import-zones":
            with open(argv[2], encoding="utf-8-sig") as f:
                n = 0
                for r in csv.DictReader(f):
                    db.merge(ZoneReference(insee=r["insee"].zfill(5), commune=r.get("commune", ""), status=r.get("status", "inconnu"), source=r.get("source", "")))
                    n += 1
            print(f"{n} communes importées")
    if cmd == "backup":
        print(backup.backup_zip())


if __name__ == "__main__":
    main(sys.argv)
