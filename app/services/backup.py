from __future__ import annotations
import shutil, sqlite3, zipfile
from datetime import datetime
from pathlib import Path
from ..config import get_settings


def backup_db(keep: int = 30) -> Path:
    s = get_settings()
    dst = s.data / "backups" / f"locus-{datetime.now():%Y%m%d-%H%M%S}.db"
    src_path = s.data / "locus.db"
    if not src_path.exists():
        raise FileNotFoundError("Base absente")
    src = sqlite3.connect(src_path)
    out = sqlite3.connect(dst)
    with out:
        src.backup(out)
    src.close(); out.close()
    files = sorted((s.data / "backups").glob("locus-*.db"))
    for old in files[:-keep]:
        old.unlink(missing_ok=True)
    return dst


def backup_zip(include_uploads: bool = True) -> Path:
    s = get_settings()
    db = backup_db()
    z = s.data / "backups" / f"locus-archive-{datetime.now():%Y%m%d-%H%M%S}.zip"
    with zipfile.ZipFile(z, "w", zipfile.ZIP_DEFLATED) as zf:
        zf.write(db, "locus.db")
        if include_uploads:
            for f in (s.data / "uploads").rglob("*"):
                if f.is_file():
                    zf.write(f, f"uploads/{f.relative_to(s.data / 'uploads').as_posix()}")
    return z
