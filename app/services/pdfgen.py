"""PDF A4 (ReportLab) : avis d'échéance, quittance, reçu, décompte, lettres, export fiscal."""
from __future__ import annotations
from decimal import Decimal
from io import BytesIO
from pathlib import Path
from reportlab.lib import colors
from reportlab.lib.pagesizes import A4
from reportlab.lib.styles import ParagraphStyle, getSampleStyleSheet
from reportlab.lib.units import mm
from reportlab.platypus import Paragraph, SimpleDocTemplate, Spacer, Table, TableStyle
from ..rules import receipts as rr
from ..rules.tax import DISCLAIMER

PINE = colors.HexColor("#1D4D3E")
INK = colors.HexColor("#1A1916")
MUTED = colors.HexColor("#666158")
LINE = colors.HexColor("#DFDAD0")
_ss = getSampleStyleSheet()
H1 = ParagraphStyle("h1", parent=_ss["Title"], fontName="Times-Bold", fontSize=20, textColor=INK, alignment=0, spaceAfter=4)
P = ParagraphStyle("p", parent=_ss["BodyText"], fontName="Helvetica", fontSize=10, leading=14, textColor=INK)
SMALL = ParagraphStyle("s", parent=P, fontSize=8, textColor=MUTED, leading=11)


def eur(v) -> str:
    return f"{Decimal(str(v or 0)):,.2f}".replace(",", " ").replace(".", ",") + " €"


def _table(rows, widths=(120 * mm, 50 * mm), bold_last=False):
    t = Table(rows, colWidths=widths)
    st = [("FONTNAME", (0, 0), (-1, -1), "Helvetica"), ("FONTSIZE", (0, 0), (-1, -1), 10),
          ("LINEBELOW", (0, 0), (-1, -1), 0.4, LINE), ("ALIGN", (-1, 0), (-1, -1), "RIGHT"),
          ("TOPPADDING", (0, 0), (-1, -1), 6), ("BOTTOMPADDING", (0, 0), (-1, -1), 6)]
    if bold_last:
        st.append(("FONTNAME", (0, -1), (-1, -1), "Helvetica-Bold"))
    t.setStyle(TableStyle(st))
    return t


def _build(story, footer: str = "") -> bytes:
    buf = BytesIO()

    def deco(c, d):
        c.saveState(); c.setStrokeColor(PINE); c.setLineWidth(1.2)
        c.line(18 * mm, 285 * mm, 192 * mm, 285 * mm)
        c.setFont("Helvetica", 7); c.setFillColor(MUTED)
        c.drawString(18 * mm, 10 * mm, footer or "Locus - gestion locative")
        c.drawRightString(192 * mm, 10 * mm, f"Page {d.page}")
        c.restoreState()

    SimpleDocTemplate(buf, pagesize=A4, leftMargin=18 * mm, rightMargin=18 * mm, topMargin=20 * mm, bottomMargin=18 * mm,
                      title="Locus", author="Locus").build(story, onFirstPage=deco, onLaterPages=deco)
    return buf.getvalue()


def rent_document(kind: str, number: str, period: str, prop: dict, tenant: dict, rent_hc, charges, paid, paid_on: str = "", electronic: bool = False) -> bytes:
    """kind in avis_echeance|quittance|recu. La quittance est refusée si le solde n'est pas nul."""
    total = rr.money(rent_hc) + rr.money(charges)
    rr.ensure_can_issue(kind, total, paid)
    story = [Paragraph(rr.LABEL[kind], H1), Paragraph(f"N° {number} - Période {period}", SMALL), Spacer(1, 8 * mm),
             Paragraph(f"<b>Bailleur</b> : {prop.get('owner', 'Le bailleur')}", P),
             Paragraph(f"<b>Logement</b> : {prop.get('address', '')}, {prop.get('postal', '')} {prop.get('city', '')}", P),
             Paragraph(f"<b>Locataire</b> : {tenant.get('name', '')}", P), Spacer(1, 6 * mm)]
    rows = [["Loyer principal (hors charges)", eur(rent_hc)], ["Provision / forfait de charges", eur(charges)], ["Total de la période", eur(total)]]
    if kind != "avis_echeance":
        rows.append(["Montant reçu" + (f" le {paid_on}" if paid_on else ""), eur(paid)])
    if kind == "recu":
        rows.append(["Reste dû", eur(total - rr.money(paid))])
    story.append(_table(rows, bold_last=True))
    story.append(Spacer(1, 6 * mm))
    if kind == "quittance":
        story.append(Paragraph("Le bailleur reconnaît avoir reçu la somme ci-dessus au titre du loyer et des charges de la période, "
                               "et lui en donne quittance, sous réserve de tous ses droits.", P))
    elif kind == "recu":
        story.append(Paragraph("Ce document est un <b>reçu</b> de paiement partiel : il ne vaut pas quittance et n'éteint pas la dette.", P))
    else:
        story.append(Paragraph("Avis d'échéance : somme à régler avant le terme du bail. Ce document ne vaut pas quittance.", P))
    story += [Spacer(1, 8 * mm), Paragraph(rr.FEES_NOTICE, SMALL)]
    if not electronic:
        story.append(Paragraph("Envoi dématérialisé non autorisé (pas d'accord exprès du locataire) : remise par courrier.", SMALL))
    return _build(story, f"{rr.LABEL[kind]} {number}")


def regularization_document(prop: dict, tenant: dict, res: dict, period: str, sent_on: str, deadlines: dict) -> bytes:
    story = [Paragraph("DÉCOMPTE DE RÉGULARISATION DES CHARGES", H1),
             Paragraph(f"{prop.get('name','')} - Période {period} - Locataire : {tenant.get('name','')}", SMALL), Spacer(1, 6 * mm)]
    rows = [["Poste", "Montant payé", "Part récupérable"]]
    for d in res["detail"]:
        rows.append([d["label"], eur(d["amount"]), eur(d["recoverable_amount"])])
    t = Table(rows, colWidths=(90 * mm, 40 * mm, 40 * mm))
    t.setStyle(TableStyle([("FONTSIZE", (0, 0), (-1, -1), 9), ("LINEBELOW", (0, 0), (-1, -1), 0.4, LINE),
                           ("FONTNAME", (0, 0), (-1, 0), "Helvetica-Bold"), ("ALIGN", (1, 0), (-1, -1), "RIGHT")]))
    story += [t, Spacer(1, 5 * mm)]
    story.append(_table([
        ["Jours d'occupation (prorata temporis)", f"{res['occupation_days']} / {res['period_days']}"],
        ["Charges récupérables - part locataire", eur(res["recoverable_tenant_share"])],
        ["Provisions versées", eur(res["provisions_paid"])],
        ["Solde " + ("à payer par le locataire" if res["balance"] > 0 else "à rembourser au locataire"), eur(abs(res["balance"]))],
        ["Nouvelle provision mensuelle conseillée", eur(res["new_monthly_provision"])]], bold_last=False))
    story += [Spacer(1, 6 * mm),
              Paragraph(f"Décompte envoyé le {sent_on}. {deadlines['communication_prealable']}", P),
              Paragraph(f"Justificatifs tenus à disposition pendant 6 mois (jusqu'au {deadlines['justificatifs_6_mois_jusqu_au']}). {deadlines['prescription']}", P),
              Spacer(1, 4 * mm), Paragraph(rr.FEES_NOTICE, SMALL)]
    return _build(story, "Décompte de régularisation - décret n° 87-713")


def letter(title: str, prop: dict, tenant: dict, body: str, amount_due=None) -> bytes:
    story = [Paragraph(title.upper(), H1), Spacer(1, 6 * mm), Paragraph(f"À l'attention de <b>{tenant.get('name','')}</b>", P),
             Paragraph(f"{prop.get('address','')}, {prop.get('postal','')} {prop.get('city','')}", P), Spacer(1, 6 * mm)]
    if amount_due is not None:
        story.append(Paragraph(f"Solde restant dû : <b>{eur(amount_due)}</b>", P))
    story += [Spacer(1, 3 * mm), Paragraph(body.replace("\n", "<br/>"), P), Spacer(1, 6 * mm),
              Paragraph("Aucun frais de relance ou de gestion n'est facturé au locataire (art. 4 p loi 89-462).", SMALL)]
    return _build(story, title)


def tax_summary(year: int, rows: list[list[str]], disclaimer: str = DISCLAIMER) -> bytes:
    t = Table([["Rubrique", "Valeur"]] + rows, colWidths=(110 * mm, 60 * mm))
    t.setStyle(TableStyle([("FONTSIZE", (0, 0), (-1, -1), 9), ("LINEBELOW", (0, 0), (-1, -1), 0.4, LINE),
                           ("FONTNAME", (0, 0), (-1, 0), "Helvetica-Bold"), ("ALIGN", (1, 0), (1, -1), "RIGHT")]))
    return _build([Paragraph(f"RÉCAPITULATIF FISCAL - REVENUS {year}", H1), Spacer(1, 6 * mm), t, Spacer(1, 6 * mm), Paragraph(disclaimer, P)], disclaimer)


def save(data: bytes, directory: Path, name: str) -> Path:
    directory.mkdir(parents=True, exist_ok=True)
    p = directory / name
    p.write_bytes(data)
    return p
