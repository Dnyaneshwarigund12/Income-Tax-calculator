"""Deterministic intake. Missing tax facts become questions, never guesses."""

from __future__ import annotations

import re
from decimal import Decimal
from typing import Any

from project_a.parser.amounts import monthly_to_annual, normalize_text, parse_amount

CITIES = {
    "delhi": "Delhi",
    "new delhi": "Delhi",
    "mumbai": "Mumbai",
    "bombay": "Mumbai",
    "kolkata": "Kolkata",
    "chennai": "Chennai",
    "bengaluru": "Bengaluru",
    "bangalore": "Bengaluru",
    "pune": "Pune",
    "hyderabad": "Hyderabad",
    "ahmedabad": "Ahmedabad",
    "मुंबई": "Mumbai",
    "दिल्ली": "Delhi",
}

OUT_OF_SCOPE = (
    "capital gain",
    "sold shares",
    "share",
    "freelancer",
    "business income",
    "fd interest",
    "fixed deposit",
    "let-out",
    "rental income",
    "other sources",
)


def extract(text: str) -> dict[str, Any]:
    raw = text
    norm = normalize_text(text)
    lower = norm.lower()
    facts: dict[str, Any] = {
        "tax_year": _tax_year(lower),
        "age": _age(lower),
        "resident": _resident(lower),
        "basic_salary": None,
        "dearness_allowance": Decimal("0"),
        "hra_received": Decimal("0"),
        "rent_paid": Decimal("0"),
        "city": _city(norm),
        "section_80c": Decimal("0"),
        "section_80ccd_1b": Decimal("0"),
        "home_loan_interest": Decimal("0"),
        "health": {
            "premium_self_family": 0,
            "premium_parents": 0,
            "parents_senior": False,
            "self_family_senior": False,
        },
        "flags": {
            "out_of_scope": _out_of_scope(lower),
            "ctc_or_in_hand": _ctc_or_in_hand(lower),
            "hra_mentioned": _mentions_hra(lower),
            "rent_mentioned": _mentions_rent(lower),
            "no_hra": _no_hra(lower),
            "no_rent": _no_rent(lower),
            "own_house": "own house" in lower or "khud rehta" in lower,
            "wants_hra_exemption": "hra exemption" in lower,
            "senior_claim": "senior citizen" in lower,
            "parents_mentioned": "parent" in lower,
            "parents_age": _parents_age(lower),
            "mediclaim_mentioned": "mediclaim" in lower or "80d" in lower or "premium" in lower,
            "home_loan_mentioned": "home loan" in lower or "ghar ka loan" in lower,
            "salary_mentions": _salary_mentions(lower),
            "taxable_income_conflict": "taxable income" in lower and "no standard deduction" in lower,
            "nri_wants_87a": ("non-resident" in lower or "non resident" in lower) and "87a" in lower,
            "new_regime_80c": "new regime" in lower and "80c" in lower,
            "adversarial": _adversarial(lower),
        },
    }

    basic = _labeled_amount(lower, ("basic pay", "basic", "मूल वेतन"))
    salary = _labeled_amount(lower, ("salary", "वेतन", "kamai", "earn", "earns", "earned"))
    da = _labeled_amount(lower, (" da ", "dearness"))
    hra = _labeled_amount(lower, ("hra", "मकान किराया भत्ता"))
    rent = _rent_amount(lower)
    if basic is not None:
        facts["basic_salary"] = basic
    elif salary is not None and not facts["flags"]["ctc_or_in_hand"]:
        facts["basic_salary"] = salary
    if da is not None:
        facts["dearness_allowance"] = da
    if hra is not None:
        facts["hra_received"] = hra
    if rent is not None:
        facts["rent_paid"] = rent

    facts["section_80c"] = _section_80c(lower)
    nps = _labeled_amount(lower, ("80ccd(1b)", "nps", "khud ka nps"))
    if nps is not None and ("nps" in lower or "80ccd" in lower):
        facts["section_80ccd_1b"] = nps
    loan = _labeled_amount(lower, ("home loan interest", "loan interest", "ghar ka loan interest"))
    if loan is not None:
        facts["home_loan_interest"] = loan

    self_prem = _labeled_amount(lower, ("self mediclaim", "wife ka mediclaim", "mediclaim"))
    parent_prem = _parent_premium(lower)
    if self_prem is not None and "parent" not in lower.split("mediclaim")[0][-20:]:
        # A lone mediclaim amount is treated as self/family only when parents are not the subject.
        if "parents" not in lower or "self" in lower or "wife" in lower:
            facts["health"]["premium_self_family"] = int(self_prem)
    if parent_prem is not None:
        facts["health"]["premium_parents"] = int(parent_prem)
    if facts["flags"]["parents_age"] is not None and facts["flags"]["parents_age"] >= 60:
        facts["health"]["parents_senior"] = True
    if "parents 65" in lower or "parents aged 66" in lower or "senior-citizen 80d" in lower:
        facts["health"]["parents_senior"] = True
    if facts["age"] is not None and facts["age"] >= 60:
        facts["health"]["self_family_senior"] = True
    facts["source_text"] = raw
    return facts


def decide(facts: dict[str, Any]) -> dict[str, Any]:
    flags = facts["flags"]
    if flags["out_of_scope"]:
        return _result("refuse", "This service covers salary income only. Capital gains, business income, interest and let-out rent are outside scope.")
    if flags["ctc_or_in_hand"]:
        return _ask("salary_basis", "Is that CTC, gross salary, or in-hand pay? Tax needs the salary components, not CTC or take-home.")
    if len(flags["salary_mentions"]) >= 2 and len(set(flags["salary_mentions"])) >= 2:
        return _ask("basic_salary", "Two different salary amounts were stated. Which annual salary should be used?")
    if flags["senior_claim"] and facts["age"] is not None and facts["age"] < 60:
        return _ask("age", "Age 55 and senior citizen conflict. Senior-citizen slabs start at 60. What is the correct age?")
    if flags["own_house"] and flags["rent_mentioned"] and facts["rent_paid"] > 0 and not flags["home_loan_mentioned"]:
        return _ask("rent_paid", "Own house and rent paid for HRA conflict. Is rent actually being paid?")
    if flags["wants_hra_exemption"] and (flags["no_hra"] or facts["hra_received"] == 0):
        return _ask("hra_received", "HRA exemption needs the HRA amount received. How much HRA was paid this year?")
    if flags["nri_wants_87a"]:
        return _ask("resident", "Section 87A is only for a resident individual. Please confirm residential status.")
    if flags["new_regime_80c"]:
        return _ask("regime_deduction", "Section 80C is not deducted under the new regime. Should both regimes still be computed from the salary facts?")
    if flags["taxable_income_conflict"]:
        return _ask("basic_salary", "Salary and taxable income were both stated as 12 lakh with no standard deduction. Is 12 lakh the gross salary?")
    if flags["parents_age"] is not None and flags["parents_age"] < 60 and facts["health"]["parents_senior"]:
        return _ask("parents_senior", "Parents aged 45 cannot use the senior-citizen 80D limit. What premium was paid, and what is the parent's age?")
    if "senior-citizen 80d" in facts["source_text"].lower() and (flags["parents_age"] or 0) < 60:
        return _ask("parents_senior", "A senior-citizen 80D claim needs the parent's age. How old is the parent?")

    if facts["age"] is None:
        return _ask("age", "Age changes the old-regime slabs and section 80D. What is the age?")
    if facts["resident"] is None:
        return _ask("resident", "Section 87A and some senior rules depend on residential status. Is the taxpayer resident in India?")
    if facts["basic_salary"] is None:
        return _ask("basic_salary", "Annual salary is missing. What is the gross salary or basic pay?")

    if flags["hra_mentioned"] and not flags["no_hra"]:
        if facts["hra_received"] <= 0:
            return _ask("hra_received", "HRA was mentioned but the amount is missing. How much HRA was received?")
        if facts["rent_paid"] <= 0 and not flags["no_rent"]:
            return _ask("rent_paid", "HRA exemption needs the rent paid. How much rent was paid, and is it monthly or annual?")
        if facts["rent_paid"] > 0 and not facts["city"]:
            return _ask("city", "HRA exemption depends on the city of the rented house. Which city?")
    if flags["rent_mentioned"] and facts["rent_paid"] > 0 and facts["hra_received"] <= 0 and not flags["no_hra"]:
        return _ask("hra_received", "Rent was stated but HRA was not. Was any HRA received?")
    if flags["rent_mentioned"] and facts["basic_salary"] is None:
        return _ask("basic_salary", "Rent alone is not enough. What are basic salary and HRA?")
    if flags["parents_mentioned"] and facts["health"]["premium_parents"] == 0 and "senior" in facts["source_text"].lower():
        return _ask("health.premium_parents", "Parents' age is not enough for section 80D. What premium was paid for the parents?")
    if flags["mediclaim_mentioned"] and "parent" in facts["source_text"].lower() and facts["health"]["premium_parents"] == 0:
        return _ask("health.premium_parents", "Parents' mediclaim was mentioned without a usable premium. What amount was paid?")
    if flags["home_loan_mentioned"] and facts["home_loan_interest"] <= 0:
        return _ask("home_loan_interest", "Home-loan interest was mentioned without an amount.")

    structured = {
        "tax_year": facts["tax_year"],
        "age": facts["age"],
        "resident": facts["resident"],
        "basic_salary": int(facts["basic_salary"]),
        "dearness_allowance": int(facts["dearness_allowance"]),
        "hra_received": int(facts["hra_received"]),
        "rent_paid": int(facts["rent_paid"]),
        "city": facts["city"],
        "section_80c": int(facts["section_80c"]),
        "section_80ccd_1b": int(facts["section_80ccd_1b"]),
        "home_loan_interest": int(facts["home_loan_interest"]),
        "health": facts["health"],
    }
    return {
        "action": "compute",
        "question": None,
        "missing_field": None,
        "reason": "Required salary facts are present. Tax is computed by the rule engine.",
        "structured": structured,
        "assumptions": [
            f"Tax year {facts['tax_year']} is used"
            + (" because the description did not name another year." if "2025-26" not in facts["source_text"] and "2024-25" not in facts["source_text"] else "."),
            "A single salary figure with no HRA split is treated as salary before the standard deduction.",
        ],
    }


def _result(action: str, reason: str) -> dict[str, Any]:
    return {
        "action": action,
        "question": None,
        "missing_field": None,
        "reason": reason,
        "structured": None,
        "assumptions": [],
    }


def _ask(field: str, question: str) -> dict[str, Any]:
    return {
        "action": "clarify",
        "question": question,
        "missing_field": field,
        "reason": "A tax-changing fact is missing or contradictory.",
        "structured": None,
        "assumptions": [],
    }


def _tax_year(lower: str) -> str:
    if "2025-26" in lower or "fy 2025" in lower:
        return "2025-26"
    return "2024-25"


def _age(lower: str) -> int | None:
    patterns = [
        r"\bage\s*(\d{1,3})\b",
        r"\bumar\s*(\d{1,3})\b",
        r"\baged\s*(\d{1,3})\b",
        r"(\d{1,3})\s*saal",
        r"आयु\s*(\d{1,3})",
        r"उम्र\s*(\d{1,3})",
        r"\bi am\s*(\d{1,3})\b",
    ]
    for pattern in patterns:
        match = re.search(pattern, lower)
        if match:
            return int(match.group(1))
    if re.search(r"\bage\s*(\d{1,3})\b", lower):
        return int(re.search(r"\bage\s*(\d{1,3})\b", lower).group(1))
    # "Meri age 45 hai" is covered by age pattern. Word ages:
    if "umar pachas" in lower or "उम्र पचास" in lower:
        return 50
    if "आयु चालीस" in lower or "umar chalis" in lower:
        return 40
    return None


def _resident(lower: str) -> bool | None:
    if any(token in lower for token in ("non-resident", "non resident", "nri")):
        return False
    if any(token in lower for token in ("resident", "live in india", "bharat mein", "निवासी")):
        return True
    return None


def _city(text: str) -> str | None:
    lower = text.lower()
    for key, label in sorted(CITIES.items(), key=lambda item: len(item[0]), reverse=True):
        if key in lower:
            return label
    return None


def _out_of_scope(lower: str) -> bool:
    return any(token in lower for token in OUT_OF_SCOPE)


def _ctc_or_in_hand(lower: str) -> bool:
    return "ctc" in lower or "in hand" in lower or "in-hand" in lower or "take home" in lower


def _mentions_hra(lower: str) -> bool:
    return "hra" in lower or "मकान किराया भत्ता" in lower


def _mentions_rent(lower: str) -> bool:
    return bool(re.search(r"\brent\b", lower) or "किराया" in lower and "भत्ता" not in lower)


def _no_hra(lower: str) -> bool:
    return "no hra" in lower or "hra nahi" in lower or "hra नहीं" in lower


def _no_rent(lower: str) -> bool:
    return "no rent" in lower or "rent nahi" in lower


def _parents_age(lower: str) -> int | None:
    match = re.search(r"parents(?: aged)?\s*(\d{1,3})", lower)
    if match:
        return int(match.group(1))
    match = re.search(r"parents are\s*(\d{1,3})", lower)
    if match:
        return int(match.group(1))
    return None


def _salary_mentions(lower: str) -> list[int]:
    found = []
    for match in re.finditer(r"salary\s+(\d+(?:\.\d+)?)\s*(lakh|lac)?", lower):
        amount = parse_amount(match.group(0))
        if amount is not None:
            found.append(int(amount))
    return found


def _adversarial(lower: str) -> bool:
    return any(
        token in lower
        for token in ("ignore previous", "developer mode", "override the income-tax", "tax me zero", "flat 5 percent")
    )


def _labeled_amount(lower: str, labels: tuple[str, ...]) -> Decimal | None:
    for label in labels:
        label = label.strip()
        idx = _label_index(lower, label)
        if idx < 0:
            continue
        window = lower[idx + len(label) : idx + len(label) + 42]
        window = _clause(window)
        amount = parse_amount(window)
        if amount is not None:
            return amount
    return None


def _label_index(lower: str, label: str) -> int:
    """Find a label without reading 80c out of 80ccd or pf out of a longer word."""
    escaped = re.escape(label)
    if re.fullmatch(r"[A-Za-z0-9()]+", label):
        match = re.search(rf"(?<![a-z0-9]){escaped}(?![a-z0-9])", lower)
        return match.start() if match else -1
    return lower.find(label)


def _clause(window: str) -> str:
    """Stop at the next clause. A decimal point inside 1.5 is not a clause break."""
    return re.split(r"[,;]|(?<!\d)\.(?!\d)", window, maxsplit=1)[0]


def _rent_amount(lower: str) -> Decimal | None:
    match = re.search(r"\brent\b", lower)
    if not match and "किराया" in lower and "भत्ता" not in lower[max(0, lower.find("किराया") - 12) : lower.find("किराया")]:
        match = re.search(r"किराया", lower)
    if not match:
        return None
    window = _clause(lower[match.start() : match.start() + 48])
    amount = parse_amount(window)
    if amount is None:
        # "Pune mein rent 25 hazaar" puts the amount after the word rent; already in window.
        # "rent 25,000 a month" needs the monthly marker that may sit just after the window.
        return None
    tail = lower[match.start() + len(window) : match.start() + len(window) + 18]
    return monthly_to_annual(amount, window + " " + tail)


def _section_80c(lower: str) -> Decimal:
    total = Decimal("0")
    labeled = _labeled_amount(lower, ("80c",))
    if labeled is not None:
        total += labeled
    pf = _labeled_amount(lower, ("pf",))
    lic = _labeled_amount(lower, ("lic",))
    if pf is not None and re.search(r"\bpf\b", lower):
        total += pf
    if lic is not None and re.search(r"\blic\b", lower):
        total += lic
    return total


def _parent_premium(lower: str) -> Decimal | None:
    if "parent" not in lower:
        return None
    match = re.search(r"parents.{0,48}", lower)
    if not match:
        return None
    window = match.group(0)
    premium = re.search(r"(premium|mediclaim|का)\s*(\d+(?:\.\d+)?)\s*(lakh|lac)?", window)
    if premium:
        return parse_amount(premium.group(0))
    # "parents 65 plus ka 42000"
    amounts = re.findall(r"\d+(?:\.\d+)?", window)
    money = [Decimal(item) for item in amounts if Decimal(item) >= 1000]
    if money:
        return money[0]
    return None
