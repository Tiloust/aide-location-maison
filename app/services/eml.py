from __future__ import annotations
import smtplib
from email.message import EmailMessage
from email.utils import formatdate
from pathlib import Path
from ..config import get_settings


def build_eml(to: str, subject: str, body: str, attachment: bytes | None = None, attachment_name: str = "document.pdf") -> EmailMessage:
    s = get_settings()
    m = EmailMessage()
    m["To"] = to or "locataire@example.fr"
    m["From"] = s.smtp_from or "bailleur@locus.local"
    m["Subject"] = subject
    m["Date"] = formatdate(localtime=True)
    m["X-Unsent"] = "1"
    m.set_content(body)
    if attachment:
        m.add_attachment(attachment, maintype="application", subtype="pdf", filename=attachment_name)
    return m


def save_draft(msg: EmailMessage, name: str) -> Path:
    d = get_settings().data / "eml"
    d.mkdir(parents=True, exist_ok=True)
    p = d / name
    p.write_bytes(bytes(msg))
    return p


def send_smtp(msg: EmailMessage, approved: bool) -> None:
    """Envoi uniquement après validation manuelle explicite (approved=True depuis locus.html)."""
    s = get_settings()
    if not approved:
        raise PermissionError("Envoi refusé : validation manuelle requise.")
    if not s.smtp_host:
        raise RuntimeError("SMTP non configuré (.env).")
    with smtplib.SMTP(s.smtp_host, s.smtp_port, timeout=30) as c:
        c.starttls()
        if s.smtp_user:
            c.login(s.smtp_user, s.smtp_password)
        c.send_message(msg)
