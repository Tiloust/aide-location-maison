"""Aide à la déclaration - revenus 2025, barèmes 2026. Document préparatoire."""
from __future__ import annotations
from decimal import Decimal
from .receipts import money

DISCLAIMER = "Document d'aide préparatoire — ne remplace pas un conseil fiscal ni la télédéclaration officielle sur impots.gouv.fr."
MICRO_FONCIER_LIMIT = Decimal(15000)
DEFICIT_CAP = Decimal(10700)
DEFICIT_CAP_ENERGY = Decimal(21400)
MICRO_BIC_CLASSIC = (Decimal(77700), Decimal("0.50"))
MICRO_BIC_TOURISM_UNCLASSIFIED = (Decimal(15000), Decimal("0.30"))
MICRO_BIC_TOURISM_CLASSIFIED = (Decimal(77700), Decimal("0.50"))


def compare_foncier(gross_rents, charges_excl_interest, interest=0, energy_renovation: bool = False, tmi_pct=30, ps_pct="17.2") -> dict:
    rents, ch, intr = money(gross_rents), money(charges_excl_interest), money(interest)
    micro_eligible = rents <= MICRO_FONCIER_LIMIT
    micro_base = money(rents * Decimal("0.70"))
    real_result = rents - ch - intr
    result_before_interest = rents - ch
    cap = DEFICIT_CAP_ENERGY if energy_renovation else DEFICIT_CAP
    global_deficit = carry = Decimal(0)
    if real_result < 0:
        owner_deficit = -result_before_interest if result_before_interest < 0 else Decimal(0)
        global_deficit = min(owner_deficit, cap)
        carry = -real_result - global_deficit
        real_base = Decimal(0)
    else:
        real_base = real_result
    rate = (Decimal(str(tmi_pct)) + Decimal(str(ps_pct))) / 100
    tax_micro = money(micro_base * rate)
    tax_real = money(real_base * rate - global_deficit * Decimal(str(tmi_pct)) / 100)
    better = "reel_2044" if (not micro_eligible or real_base < micro_base) else "micro_foncier"
    return {
        "micro_foncier": {"eligible": micro_eligible, "taxable_base": micro_base, "abattement_pct": 30, "ligne_2042": "4BE", "estimated_tax": tax_micro},
        "reel_2044": {"taxable_base": money(real_base), "deficit_imputable_revenu_global": money(global_deficit),
                      "deficit_reportable_foncier": money(carry), "plafond_deficit": cap, "option_irrevocable_ans": 3, "estimated_tax": tax_real},
        "recommended": better, "disclaimer": DISCLAIMER,
    }


def compare_lmnp(gross_rents, charges=0, interest=0, tourism: str = "none") -> dict:
    """tourism: 'none' (meublé classique), 'classe', 'non_classe'."""
    rents = money(gross_rents)
    limit, rate = {"none": MICRO_BIC_CLASSIC, "classe": MICRO_BIC_TOURISM_CLASSIFIED, "non_classe": MICRO_BIC_TOURISM_UNCLASSIFIED}[tourism]
    eligible = rents <= limit
    micro_base = money(rents * (1 - rate))
    real = money(rents - money(charges) - money(interest))
    return {
        "micro_bic": {"eligible": eligible, "limit_ht": limit, "abattement_pct": int(rate * 100), "taxable_base": micro_base},
        "reel": {"result_before_depreciation": real,
                 "note": "Les amortissements doivent être validés par un expert-comptable ; ils viennent en diminution de ce résultat."},
        "recommended": "micro_bic" if eligible and micro_base <= max(real, Decimal(0)) else "reel",
        "disclaimer": DISCLAIMER,
    }
