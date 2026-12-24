from project_a.engine.compute import compute_tax


def base(**overrides):
    data = {
        "tax_year": "2025-26",
        "age": 32,
        "resident": True,
        "basic_salary": 0,
    }
    data.update(overrides)
    return data


def test_fy2025_new_regime_nil_at_1275000_salary():
    result = compute_tax(base(basic_salary=1275000))
    assert result["new"]["total_income"] == 1200000
    assert result["new"]["slab_tax"] == 60000
    assert result["new"]["rebate_87a"] == 60000
    assert result["new"]["total_tax"] == 0


def test_fy2025_new_regime_marginal_relief_just_above_twelve_lakh():
    result = compute_tax(base(basic_salary=1285000))
    assert result["new"]["total_income"] == 1210000
    assert result["new"]["slab_tax"] == 61500
    assert result["new"]["rebate_87a"] == 51500
    assert result["new"]["total_tax"] == 10400


def test_fy2025_old_regime_rebate_cliff_is_unchanged():
    result = compute_tax(base(basic_salary=550000))
    assert result["old"]["total_income"] == 500000
    assert result["old"]["total_tax"] == 0
    above = compute_tax(base(basic_salary=550010))
    assert above["old"]["rebate_87a"] == 0
    assert above["old"]["total_tax"] == 13000


def test_fy2024_pack_is_unchanged_after_adding_fy2025():
    result = compute_tax({"tax_year": "2024-25", "age": 32, "resident": True, "basic_salary": 775000})
    assert result["new"]["total_tax"] == 0
    assert result["assessment_year"] == "2025-26"
