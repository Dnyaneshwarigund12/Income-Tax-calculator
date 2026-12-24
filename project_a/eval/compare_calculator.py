"""Print engine tax for the taxable incomes checked on the official calculator."""

from project_a.engine.compute import compute_tax

CASES = [
    0, 250000, 250010, 300000, 500000, 500010, 500100, 700000, 700010, 710000,
    750000, 1000000, 1200000, 1500000, 1500010, 2000000, 5000000, 5000010,
    5100000, 10000000, 10000010, 20000000, 20000010, 50000000, 50000010,
]


def tax_for(taxable_income: int, regime: str, age: int = 32, resident: bool = True) -> int:
    standard = 50000 if regime == "old" else 75000
    result = compute_tax(
        {
            "tax_year": "2024-25",
            "age": age,
            "resident": resident,
            "basic_salary": taxable_income + standard,
        }
    )
    return result[regime]["total_tax"]


if __name__ == "__main__":
    for income in CASES:
        print(
            income,
            "old",
            tax_for(income, "old"),
            "new",
            tax_for(income, "new"),
        )
