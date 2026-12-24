"""Hand-checked FY 2024-25 cases. Expected rupees are independent of the engine."""

import pytest

from project_a.engine.compute import compute_tax
from project_a.engine.schema import ValidationError


def base(**overrides):
    data = {
        "tax_year": "2024-25",
        "age": 32,
        "resident": True,
        "basic_salary": 0,
        "dearness_allowance": 0,
        "hra_received": 0,
        "other_taxable_salary": 0,
        "rent_paid": 0,
        "city": None,
        "section_80c": 0,
        "section_80ccd_1b": 0,
        "home_loan_interest": 0,
    }
    data.update(overrides)
    return data


def test_zero_salary():
    result = compute_tax(base(basic_salary=0))
    assert result["old"]["total_tax"] == 0
    assert result["new"]["total_tax"] == 0


def test_old_rebate_wipes_tax_at_five_lakh_taxable():
    # Salary 5,50,000 minus standard deduction 50,000 = taxable income 5,00,000.
    result = compute_tax(base(basic_salary=550000))
    assert result["old"]["total_income"] == 500000
    assert result["old"]["slab_tax"] == 12500
    assert result["old"]["rebate_87a"] == 12500
    assert result["old"]["total_tax"] == 0


def test_old_rebate_cliff_just_above_five_lakh():
    result = compute_tax(base(basic_salary=550010))
    assert result["old"]["total_income"] == 500010
    assert result["old"]["rebate_87a"] == 0
    # Tax 12,502 + cess 500.08 = 13,002.08, rounded under section 288B to 13,000.
    assert result["old"]["total_tax"] == 13000


def test_new_regime_nil_at_seven_seventy_five_thousand_salary():
    result = compute_tax(base(basic_salary=775000))
    assert result["new"]["total_income"] == 700000
    assert result["new"]["slab_tax"] == 20000
    assert result["new"]["rebate_87a"] == 20000
    assert result["new"]["total_tax"] == 0


def test_new_regime_marginal_relief_just_above_seven_lakh():
    result = compute_tax(base(basic_salary=785000))
    assert result["new"]["total_income"] == 710000
    assert result["new"]["slab_tax"] == 21000
    assert result["new"]["rebate_87a"] == 11000
    assert result["new"]["total_tax"] == 10400


def test_hra_mumbai_least_of_three():
    result = compute_tax(
        base(
            basic_salary=600000,
            hra_received=240000,
            rent_paid=216000,
            city="Mumbai",
        )
    )
    assert result["old"]["hra_exemption"] == 156000
    assert result["old"]["total_income"] == 634000
    assert result["old"]["total_tax"] == 40870
    assert result["new"]["hra_exemption"] == 0
    assert result["new"]["total_income"] == 765000
    assert result["new"]["total_tax"] == 27560


def test_bengaluru_is_not_a_rule_2a_metro():
    result = compute_tax(
        base(
            basic_salary=600000,
            hra_received=240000,
            rent_paid=216000,
            city="Bengaluru",
        )
    )
    # 40% of 6,00,000 = 2,40,000; rent limb remains 1,56,000.
    assert result["old"]["hra_exemption"] == 156000


def test_senior_old_regime_nil_at_three_lakh_taxable():
    result = compute_tax(base(age=65, basic_salary=350000))
    assert result["old"]["total_income"] == 300000
    assert result["old"]["total_tax"] == 0


def test_nri_does_not_get_87a():
    result = compute_tax(base(resident=False, basic_salary=550000))
    assert result["old"]["total_income"] == 500000
    assert result["old"]["rebate_87a"] == 0
    assert result["old"]["total_tax"] == 13000


def test_80c_and_80ccd_1b_are_separate_caps():
    result = compute_tax(
        base(
            basic_salary=1200000,
            section_80c=200000,
            section_80ccd_1b=80000,
        )
    )
    assert result["old"]["chapter_via"] == 200000
    assert result["new"]["chapter_via"] == 0


def test_80d_senior_parents():
    result = compute_tax(
        base(
            basic_salary=1200000,
            health={
                "premium_self_family": 18000,
                "premium_parents": 42000,
                "parents_senior": True,
            },
        )
    )
    assert result["old"]["chapter_via"] == 18000 + 42000


def test_home_loan_cap_old_regime_only():
    result = compute_tax(base(basic_salary=1200000, home_loan_interest=250000))
    assert result["old"]["home_loan_interest"] == 200000
    assert result["new"]["home_loan_interest"] == 0


def test_missing_city_with_hra_and_rent_is_rejected():
    with pytest.raises(ValidationError):
        compute_tax(base(basic_salary=600000, hra_received=100000, rent_paid=120000))


def test_audit_cites_a_clause_for_cess_and_rounding():
    result = compute_tax(base(basic_salary=900000))
    clauses = {row["clause"] for row in result["new"]["audit"]}
    assert "s.288A" in clauses
    assert "s.288B" in clauses
    assert any("cess" in row["step"] for row in result["new"]["audit"])


def test_surcharge_applies_above_fifty_lakh():
    # Taxable income just above 50 lakh after the new-regime standard deduction.
    result = compute_tax(base(basic_salary=5075000))
    assert result["new"]["total_income"] == 5000000
    assert result["new"]["surcharge"] == 0
    above = compute_tax(base(basic_salary=5075010))
    assert above["new"]["total_income"] == 5000010
    assert above["new"]["surcharge"] > 0
    # Marginal relief keeps tax plus surcharge from jumping by more than the extra income.
    tax_at_threshold = result["new"]["slab_tax"]
    assert above["new"]["slab_tax"] + above["new"]["surcharge"] <= tax_at_threshold + 10
