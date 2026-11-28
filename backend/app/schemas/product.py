"""Product / comparison request schemas (README §15).

Pydantic rejects malformed input at the boundary (§10): a non-positive price or
weight, or a missing category, never reaches the engine. Monetary fields are
typed Decimal so pydantic-core parses them losslessly from the JSON literal.
"""

from decimal import Decimal
from typing import Optional

from pydantic import BaseModel, Field, field_validator

from app.core.platform_types import FulfillmentType

_VALID_FULFILLMENT = {member.value for member in FulfillmentType}


class CompareRequest(BaseModel):
    name: Optional[str] = Field(default=None, max_length=255)
    category: str = Field(min_length=1, max_length=100)
    cost_price: Decimal = Field(gt=0, allow_inf_nan=False)
    selling_price: Decimal = Field(gt=0, allow_inf_nan=False)
    weight_g: int = Field(gt=0)
    length_cm: Optional[Decimal] = Field(default=None, gt=0, allow_inf_nan=False)
    width_cm: Optional[Decimal] = Field(default=None, gt=0, allow_inf_nan=False)
    height_cm: Optional[Decimal] = Field(default=None, gt=0, allow_inf_nan=False)
    # Advanced input (optional): "SELF_SHIP" | "PLATFORM_FULFILLED". None = any.
    fulfillment_type: Optional[str] = Field(default=None, max_length=30)

    @field_validator("fulfillment_type")
    @classmethod
    def _validate_fulfillment(cls, value: Optional[str]) -> Optional[str]:
        if value is None:
            return None
        cleaned = value.strip()
        if not cleaned:
            return None
        if cleaned not in _VALID_FULFILLMENT:
            raise ValueError(
                f"fulfillment_type must be one of {sorted(_VALID_FULFILLMENT)}"
            )
        return cleaned


class ResearchCompareRequest(CompareRequest):
    """Research comparison request — product name is MANDATORY and non-blank, and
    category must be an explicit non-blank value. Kept separate from the shared
    ``CompareRequest`` so the bulk-CSV path (which has no name column) is unaffected.
    """

    name: str = Field(min_length=1, max_length=255)

    @field_validator("name", "category")
    @classmethod
    def _reject_blank(cls, value: str, info) -> str:
        """Trim whitespace and reject empty / whitespace-only values."""
        trimmed = value.strip()
        if not trimmed:
            raise ValueError(f"{info.field_name} is required.")
        return trimmed


class ProductCreate(CompareRequest):
    """Same shape as a comparison request; name is required for a saved product."""

    name: str = Field(min_length=1, max_length=255)
