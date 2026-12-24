"""Deterministic FY rule runner. Every rupee emits a clause id."""

from __future__ import annotations

from decimal import Decimal
from typing import Any

from project_a.engine.money import D, money, round_nearest_ten
from project_a.engine.rules_loader import load_rules
from project_a.engine.schema import HealthInput, TaxpayerInput, ValidationError


def compute_tax(raw: TaxpayerInput | dict[str, Any], rules: dict[str, Any] | None = None) -> dict[str, Any]:
    taxpayer = raw if isinstance(raw, TaxpayerInput) else TaxpayerInput.from_mapping(raw)
    rules = rules or load_rules(taxpayer.tax_year)
    old = _compute_regime(taxpayer, rules, "old")
    new = _compute_regime(taxpayer, rules, "new")
    if old["total_tax"] < new["total_tax"]:
        recommended = "old"
        reason = "Old regime tax payable is lower."
    elif new["total_tax"] < old["total_tax"]:
        recommended = "new"
        reason = "New regime tax payable is lower."
    else:
        recommended = "tie"
        reason = "Both regimes produce the same tax payable."
    return {
        "tax_year": taxpayer.tax_year,
        "assessment_year": rules["assessment_year"],
        "old": old,
        "new": new,
        "recommended_regime": recommended,
        "savings_if_recommended": abs(old["total_tax"] - new["total_tax"]),
        "recommendation_reason": reason,
    }


def _compute_regime(taxpayer: TaxpayerInput, rules: dict, regime: str) -> dict[str, Any]:
    audit: list[dict[str, Any]] = []
    gross = (
        taxpayer.basic_salary
        + taxpayer.dearness_allowance
        + taxpayer.hra_received
        + taxpayer.other_taxable_salary
        + taxpayer.turnover_commission
    )
    _add(audit, "salary.gross", "Gross salary", gross, "s.15 and s.17")

    hra_exempt = Decimal("0")
    if regime == "old":
        hra_exempt = _hra_exemption(taxpayer, rules, audit)
    else:
        _add(audit, "hra.not_allowed", "HRA exemption is not allowed under the new regime", 0, "s.115BAC(1A)")

    salary_after_hra = gross - hra_exempt
    std_limit = D(rules["standard_deduction"][regime])
    standard = min(std_limit, salary_after_hra)
    _add(
        audit,
        "s.16(ia)",
        f"Standard deduction under the {regime} regime",
        standard,
        "s.16(ia)",
    )
    income_salary = salary_after_hra - standard

    hp_interest = Decimal("0")
    if regime == "old" and taxpayer.home_loan_interest > 0:
        hp_interest = _home_loan_interest(taxpayer, rules, audit)
    elif taxpayer.home_loan_interest > 0:
        _add(
            audit,
            "s.24(b).not_allowed",
            "Self-occupied home-loan interest is not allowed under the new regime",
            0,
            "s.115BAC(1A)",
        )

    gross_total = income_salary - hp_interest
    if gross_total < 0:
        _add(
            audit,
            "hp.loss_floor",
            "House-property loss beyond salary is not carried forward in this service",
            gross_total,
            "s.71; assignment scope",
        )
        gross_total = Decimal("0")

    chapter_via = Decimal("0")
    if regime == "old":
        chapter_via = _chapter_via(taxpayer, rules, gross_total, audit)
    else:
        _add(
            audit,
            "chapter_via.not_allowed",
            "Sections 80C, 80CCD(1B) and 80D are not allowed under the new regime",
            0,
            "s.115BAC(1A)",
        )

    total_income_raw = gross_total - chapter_via
    total_income = Decimal(round_nearest_ten(total_income_raw))
    _add(
        audit,
        "s.288A",
        "Total income rounded to the nearest ten rupees",
        total_income,
        "s.288A",
        amount_in=total_income_raw,
    )

    slab_tax = _slab_tax(total_income, taxpayer, rules, regime, audit)
    rebate = _rebate(total_income, slab_tax, taxpayer, rules, regime, audit)
    tax_after_rebate = slab_tax - rebate
    surcharge, relief = _surcharge(total_income, tax_after_rebate, taxpayer, rules, regime, audit)
    cess = money((tax_after_rebate + surcharge) * D(rules["cess_rate"]))
    _add(audit, "cess", "Health and education cess at 4%", cess, "Finance Act cess schedule")
    payable_raw = tax_after_rebate + surcharge + cess
    payable = round_nearest_ten(payable_raw)
    _add(
        audit,
        "s.288B",
        "Tax payable rounded to the nearest ten rupees",
        payable,
        "s.288B",
        amount_in=payable_raw,
    )
    return {
        "regime": regime,
        "gross_salary": _out(gross),
        "hra_exemption": _out(hra_exempt),
        "standard_deduction": _out(standard),
        "home_loan_interest": _out(hp_interest),
        "chapter_via": _out(chapter_via),
        "total_income": int(total_income),
        "slab_tax": _out(slab_tax),
        "rebate_87a": _out(rebate),
        "surcharge": _out(surcharge),
        "surcharge_marginal_relief": _out(relief),
        "cess": _out(cess),
        "total_tax": payable,
        "audit": audit,
    }


def _hra_exemption(taxpayer: TaxpayerInput, rules: dict, audit: list) -> Decimal:
    if taxpayer.hra_received <= 0 or taxpayer.rent_paid <= 0:
        _add(audit, "s.10(13A)", "No HRA exemption: HRA or rent is zero", 0, "s.10(13A) r/w Rule 2A")
        return Decimal("0")
    if not taxpayer.city:
        raise ValidationError("city is required to compute HRA exemption")
    salary = taxpayer.basic_salary + taxpayer.dearness_allowance + taxpayer.turnover_commission
    city_key = taxpayer.city.strip().lower()
    metro = city_key in set(rules["hra"]["metro_cities"])
    rate = D(rules["hra"]["metro_rate"] if metro else rules["hra"]["non_metro_rate"])
    limb_hra = taxpayer.hra_received
    limb_rent = taxpayer.rent_paid - (salary * D(rules["hra"]["rent_salary_fraction"]))
    if limb_rent < 0:
        limb_rent = Decimal("0")
    limb_city = salary * rate
    exemption = min(limb_hra, limb_rent, limb_city)
    _add(
        audit,
        "s.10(13A)",
        (
            f"HRA exemption is the least of HRA { _out(limb_hra) }, "
            f"rent minus 10% of salary { _out(limb_rent) }, "
            f"and {'50%' if metro else '40%'} of salary { _out(limb_city) }"
        ),
        exemption,
        "s.10(13A) r/w Rule 2A",
    )
    return exemption


def _home_loan_interest(taxpayer: TaxpayerInput, rules: dict, audit: list) -> Decimal:
    purchase = taxpayer.home_loan_purpose in {"purchase", "construction"}
    recent = taxpayer.home_loan_sanctioned_on_or_after_1999_04_01
    if purchase and recent:
        cap = D(rules["caps"]["home_loan_interest_purchase"])
        clause = "s.24(b) proviso, self-occupied purchase or construction"
    else:
        cap = D(rules["caps"]["home_loan_interest_repair"])
        clause = "s.24(b), self-occupied repair or pre-April 1999 loan"
    allowed = min(taxpayer.home_loan_interest, cap)
    _add(audit, "s.24(b)", f"Self-occupied home-loan interest capped at {int(cap)}", allowed, clause)
    return allowed


def _chapter_via(
    taxpayer: TaxpayerInput, rules: dict, gross_total: Decimal, audit: list
) -> Decimal:
    remaining = gross_total
    claimed_80c = min(taxpayer.section_80c, D(rules["caps"]["section_80c"]), remaining)
    _add(audit, "s.80C", "Section 80C deduction capped at 1,50,000", claimed_80c, "s.80C r/w s.80CCE")
    remaining -= claimed_80c

    claimed_nps = min(taxpayer.section_80ccd_1b, D(rules["caps"]["section_80ccd_1b"]), remaining)
    _add(audit, "s.80CCD(1B)", "Additional NPS deduction capped at 50,000", claimed_nps, "s.80CCD(1B)")
    remaining -= claimed_nps

    claimed_80d = min(_section_80d(taxpayer, rules, audit), remaining)
    remaining -= claimed_80d
    return claimed_80c + claimed_nps + claimed_80d


def _section_80d(taxpayer: TaxpayerInput, rules: dict, audit: list) -> Decimal:
    health: HealthInput = taxpayer.health
    self_senior = health.self_family_senior or (taxpayer.resident and taxpayer.age >= 60)
    self_limit = D(
        rules["caps"]["section_80d_self_senior"] if self_senior else rules["caps"]["section_80d_self"]
    )
    parents_limit = D(
        rules["caps"]["section_80d_parents_senior"]
        if health.parents_senior
        else rules["caps"]["section_80d_parents"]
    )
    preventive_cap = D(rules["caps"]["section_80d_preventive"])
    preventive_self = health.preventive_self_family
    preventive_parents = health.preventive_parents
    preventive_total = preventive_self + preventive_parents
    if preventive_total > preventive_cap:
        # Keep the statutory overall preventive cap of Rs 5,000.
        if preventive_self >= preventive_cap:
            preventive_self = preventive_cap
            preventive_parents = Decimal("0")
        else:
            preventive_parents = preventive_cap - preventive_self

    premium_self = Decimal("0") if health.premium_paid_in_cash else health.premium_self_family
    premium_parents = Decimal("0") if health.premium_paid_in_cash else health.premium_parents
    if health.premium_paid_in_cash and (health.premium_self_family or health.premium_parents):
        _add(
            audit,
            "s.80D(2B)",
            "Health-insurance premium paid in cash is not allowed",
            0,
            "s.80D(2B)",
        )

    self_insurance = min(self_limit, premium_self + preventive_self)
    parents_insurance = min(parents_limit, premium_parents + preventive_parents)

    self_medical = Decimal("0")
    if self_senior and premium_self == 0:
        self_medical = min(
            D(rules["caps"]["section_80d_self_senior"]) - self_insurance,
            health.medical_self_family_senior_uninsured,
        )
    parents_medical = Decimal("0")
    if health.parents_senior and premium_parents == 0:
        parents_medical = min(
            D(rules["caps"]["section_80d_parents_senior"]) - parents_insurance,
            health.medical_parents_senior_uninsured,
        )

    self_total = min(self_limit if not self_senior else D(rules["caps"]["section_80d_self_senior"]), self_insurance + self_medical)
    # Senior aggregate of insurance and medical stays within 50,000.
    if self_senior:
        self_total = min(D(rules["caps"]["section_80d_self_senior"]), self_insurance + self_medical)
    else:
        self_total = min(self_limit, self_insurance)
    if health.parents_senior:
        parents_total = min(D(rules["caps"]["section_80d_parents_senior"]), parents_insurance + parents_medical)
    else:
        parents_total = min(parents_limit, parents_insurance)

    total = self_total + parents_total
    _add(
        audit,
        "s.80D",
        (
            f"Section 80D: self/family { _out(self_total) } "
            f"(limit {int(self_limit)}), parents { _out(parents_total) } "
            f"(limit {int(parents_limit)})"
        ),
        total,
        "s.80D",
    )
    return total


def _slab_tax(
    income: Decimal, taxpayer: TaxpayerInput, rules: dict, regime: str, audit: list
) -> Decimal:
    if regime == "new":
        slabs = rules["new_slabs"]
        label = "New regime slabs under section 115BAC(1A)"
        clause = "s.115BAC(1A)"
    else:
        if taxpayer.age >= 80:
            slabs = rules["old_slabs"]["super_senior_80"]
            label = "Old regime slabs for age 80 or above"
        elif taxpayer.age >= 60:
            slabs = rules["old_slabs"]["senior_60_to_79"]
            label = "Old regime slabs for age 60 to 79"
        else:
            slabs = rules["old_slabs"]["below_60"]
            label = "Old regime slabs for age below 60"
        clause = "Finance Act First Schedule, old regime"
    tax = _apply_slabs(income, slabs)
    _add(audit, "slab_tax", label, tax, clause)
    return tax


def _apply_slabs(income: Decimal, slabs: list[dict]) -> Decimal:
    tax = Decimal("0")
    lower = Decimal("0")
    for slab in slabs:
        upper = None if slab["upto"] is None else D(slab["upto"])
        rate = D(slab["rate"])
        if upper is None or income <= upper:
            tax += (income - lower) * rate
            break
        tax += (upper - lower) * rate
        lower = upper
    return money(tax)


def _rebate(
    income: Decimal,
    slab_tax: Decimal,
    taxpayer: TaxpayerInput,
    rules: dict,
    regime: str,
    audit: list,
) -> Decimal:
    rule = rules["rebate"][regime]
    if rule["residents_only"] and not taxpayer.resident:
        _add(audit, "s.87A", "Section 87A rebate is available only to a resident individual", 0, "s.87A")
        return Decimal("0")
    limit = D(rule["income_limit"])
    if income <= limit:
        rebate = min(slab_tax, D(rule["max_rebate"]))
        _add(audit, "s.87A", "Section 87A rebate", rebate, "s.87A")
        return rebate
    if rule.get("marginal_relief"):
        excess = income - limit
        if slab_tax > excess:
            rebate = slab_tax - excess
            _add(
                audit,
                "s.87A.marginal_relief",
                "New-regime marginal relief: tax after relief equals income above the rebate limit",
                rebate,
                "s.87A proviso clause (b)",
            )
            return rebate
    _add(audit, "s.87A", "Section 87A rebate is not available at this total income", 0, "s.87A")
    return Decimal("0")


def _surcharge(
    income: Decimal,
    tax_after_rebate: Decimal,
    taxpayer: TaxpayerInput,
    rules: dict,
    regime: str,
    audit: list,
) -> tuple[Decimal, Decimal]:
    rate = _surcharge_rate(income, rules["surcharge"][regime])
    raw = money(tax_after_rebate * rate)
    if rate == 0:
        _add(audit, "surcharge", "No surcharge at this total income", 0, "Finance Act surcharge")
        return Decimal("0"), Decimal("0")

    threshold = _surcharge_threshold(income, rules["surcharge"][regime])
    tax_at_threshold = _tax_before_cess_at_income(threshold, taxpayer, rules, regime)
    cap = tax_at_threshold + (income - threshold)
    uncapped = tax_after_rebate + raw
    relief = Decimal("0")
    surcharge = raw
    if uncapped > cap:
        relief = uncapped - cap
        surcharge = money(cap - tax_after_rebate)
        if surcharge < 0:
            surcharge = Decimal("0")
    _add(
        audit,
        "surcharge",
        f"Surcharge at {rate * 100}% with marginal relief { _out(relief) }",
        surcharge,
        "Finance Act surcharge and marginal relief",
    )
    return surcharge, relief


def _tax_before_cess_at_income(
    income: Decimal, taxpayer: TaxpayerInput, rules: dict, regime: str
) -> Decimal:
    dummy_audit: list = []
    slab = _slab_tax(income, taxpayer, rules, regime, dummy_audit)
    rebate = _rebate(income, slab, taxpayer, rules, regime, dummy_audit)
    tax = slab - rebate
    rate = _surcharge_rate(income, rules["surcharge"][regime])
    return tax + money(tax * rate)


def _surcharge_rate(income: Decimal, bands: list[dict]) -> Decimal:
    for band in bands:
        above = D(band["above"])
        upto = None if band["upto"] is None else D(band["upto"])
        if income > above and (upto is None or income <= upto):
            return D(band["rate"])
    return Decimal("0")


def _surcharge_threshold(income: Decimal, bands: list[dict]) -> Decimal:
    crossed = Decimal("0")
    for band in bands:
        above = D(band["above"])
        if income > above:
            crossed = above
    return crossed


def _add(
    audit: list,
    step: str,
    description: str,
    amount,
    clause: str,
    amount_in=None,
) -> None:
    row = {
        "step": step,
        "description": description,
        "clause": clause,
        "amount": _out(D(amount)),
    }
    if amount_in is not None:
        row["amount_in"] = _out(D(amount_in))
    audit.append(row)


def _out(value: Decimal) -> int | float:
    quantized = money(value)
    if quantized == quantized.to_integral_value():
        return int(quantized)
    return float(quantized)
