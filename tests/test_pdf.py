from datetime import date
import pytest
from app.rules import charges, receipts
from app.services import pdfgen


def test_pdf_receipt_partial_and_refusal():
    pdf = pdfgen.rent_document("recu", "R-2026-11-001", "2026-11", {"address": "1 rue X", "postal": "31000", "city": "Toulouse"}, {"name": "T"}, 610, 60, 300)
    assert pdf.startswith(b"%PDF")
    with pytest.raises(receipts.ReceiptError):
        pdfgen.rent_document("quittance", "Q-1", "2026-11", {}, {}, 610, 60, 300)


def test_pdf_regularization_and_tax():
    res = charges.regularize([{"label": "Eau froide", "amount": 240}], 55, date(2026, 1, 1), date(2026, 12, 31))
    assert pdfgen.regularization_document({"name": "N"}, {"name": "T"}, res, "2026", "21/12/2026", charges.legal_deadlines(date(2026, 12, 21))).startswith(b"%PDF")
    assert pdfgen.tax_summary(2026, [["a", "b"]]).startswith(b"%PDF")
