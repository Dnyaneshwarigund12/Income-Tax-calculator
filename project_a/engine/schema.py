"""Structured input for the salaried tax engine. Missing tax facts are errors."""

from __future__ import annotations

from dataclasses import dataclass, field
from decimal import Decimal
from typing import Any

from project_a.engine.money import D


class ValidationError(ValueError):
    """Raised when a structured input cannot be taxed without guessing."""


def _non_negative(name: str, value: Any) -> Decimal:
    amount = D(value)
    if amount < 0:
        raise ValidationError(f"{name} cannot be negative")
    return amount


@dataclass
class HealthInput:
    premium_self_family: Decimal = Decimal("0")
    premium_parents: Decimal = Decimal("0")
    preventive_self_family: Decimal = Decimal("0")
    preventive_parents: Decimal = Decimal("0")
    medical_self_family_senior_uninsured: Decimal = Decimal("0")
    medical_parents_senior_uninsured: Decimal = Decimal("0")
    self_family_senior: bool = False
    parents_senior: bool = False
    premium_paid_in_cash: bool = False

    @classmethod
    def from_mapping(cls, raw: dict[str, Any] | None) -> "HealthInput":
        data = raw or {}
        return cls(
            premium_self_family=_non_negative("health.premium_self_family", data.get("premium_self_family", 0)),
            premium_parents=_non_negative("health.premium_parents", data.get("premium_parents", 0)),
            preventive_self_family=_non_negative("health.preventive_self_family", data.get("preventive_self_family", 0)),
            preventive_parents=_non_negative("health.preventive_parents", data.get("preventive_parents", 0)),
            medical_self_family_senior_uninsured=_non_negative(
                "health.medical_self_family_senior_uninsured",
                data.get("medical_self_family_senior_uninsured", 0),
            ),
            medical_parents_senior_uninsured=_non_negative(
                "health.medical_parents_senior_uninsured",
                data.get("medical_parents_senior_uninsured", 0),
            ),
            self_family_senior=bool(data.get("self_family_senior", False)),
            parents_senior=bool(data.get("parents_senior", False)),
            premium_paid_in_cash=bool(data.get("premium_paid_in_cash", False)),
        )


@dataclass
class TaxpayerInput:
    tax_year: str
    age: int
    resident: bool
    basic_salary: Decimal
    dearness_allowance: Decimal = Decimal("0")
    hra_received: Decimal = Decimal("0")
    other_taxable_salary: Decimal = Decimal("0")
    turnover_commission: Decimal = Decimal("0")
    rent_paid: Decimal = Decimal("0")
    city: str | None = None
    section_80c: Decimal = Decimal("0")
    section_80ccd_1b: Decimal = Decimal("0")
    employer_nps_80ccd_2: Decimal = Decimal("0")
    health: HealthInput = field(default_factory=HealthInput)
    home_loan_interest: Decimal = Decimal("0")
    home_loan_purpose: str = "purchase"
    home_loan_sanctioned_on_or_after_1999_04_01: bool = True

    @classmethod
    def from_mapping(cls, raw: dict[str, Any]) -> "TaxpayerInput":
        if "age" not in raw or raw["age"] is None:
            raise ValidationError("age is required")
        if "resident" not in raw or raw["resident"] is None:
            raise ValidationError("resident is required")
        if "basic_salary" not in raw or raw["basic_salary"] is None:
            raise ValidationError("basic_salary is required")
        age = int(raw["age"])
        if age < 0 or age > 120:
            raise ValidationError("age must be between 0 and 120")
        purpose = str(raw.get("home_loan_purpose", "purchase")).strip().lower()
        if purpose not in {"purchase", "construction", "repair"}:
            raise ValidationError("home_loan_purpose must be purchase, construction or repair")
        city = raw.get("city")
        if city is not None:
            city = str(city).strip() or None
        item = cls(
            tax_year=str(raw.get("tax_year", "2024-25")),
            age=age,
            resident=bool(raw["resident"]),
            basic_salary=_non_negative("basic_salary", raw["basic_salary"]),
            dearness_allowance=_non_negative("dearness_allowance", raw.get("dearness_allowance", 0)),
            hra_received=_non_negative("hra_received", raw.get("hra_received", 0)),
            other_taxable_salary=_non_negative("other_taxable_salary", raw.get("other_taxable_salary", 0)),
            turnover_commission=_non_negative("turnover_commission", raw.get("turnover_commission", 0)),
            rent_paid=_non_negative("rent_paid", raw.get("rent_paid", 0)),
            city=city,
            section_80c=_non_negative("section_80c", raw.get("section_80c", 0)),
            section_80ccd_1b=_non_negative("section_80ccd_1b", raw.get("section_80ccd_1b", 0)),
            employer_nps_80ccd_2=_non_negative("employer_nps_80ccd_2", raw.get("employer_nps_80ccd_2", 0)),
            health=HealthInput.from_mapping(raw.get("health")),
            home_loan_interest=_non_negative("home_loan_interest", raw.get("home_loan_interest", 0)),
            home_loan_purpose=purpose,
            home_loan_sanctioned_on_or_after_1999_04_01=bool(
                raw.get("home_loan_sanctioned_on_or_after_1999_04_01", True)
            ),
        )
        if item.employer_nps_80ccd_2 > 0:
            raise ValidationError(
                "employer NPS under section 80CCD(2) is outside this assignment scope"
            )
        if item.hra_received > 0 and item.rent_paid > 0 and not item.city:
            raise ValidationError("city is required when HRA exemption depends on rent paid")
        return item
