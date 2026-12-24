"""Hand-coded salaried income-tax engine for Project A."""

from project_a.engine.compute import compute_tax
from project_a.engine.schema import TaxpayerInput, ValidationError

__all__ = ["TaxpayerInput", "ValidationError", "compute_tax"]
