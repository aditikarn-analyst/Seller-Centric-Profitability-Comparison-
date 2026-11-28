"""Fee-rule insert schema (README §15, FR11).

Admin inserts a new effective-dated rule without redeployment. Admin-role
gating is planned (§9); for now the endpoint requires an authenticated user.
"""

from datetime import date
from decimal import Decimal
from typing import Optional

from pydantic import BaseModel, Field, model_validator


class FeeRuleCreate(BaseModel):
    platform_id: int
    category: str = Field(min_length=1, max_length=100)
    price_band_min: Decimal = Field(ge=0, allow_inf_nan=False)
    price_band_max: Optional[Decimal] = Field(default=None, gt=0, allow_inf_nan=False)
    commission_pct: Decimal = Field(ge=0, le=100, allow_inf_nan=False)
    fixed_fee: Decimal = Field(ge=0, allow_inf_nan=False)
    shipping_slab_weight_g: int = Field(gt=0)
    shipping_fee: Decimal = Field(ge=0, allow_inf_nan=False)
    payment_gateway_pct: Decimal = Field(ge=0, le=100, allow_inf_nan=False)
    gst_pct: Decimal = Field(ge=0, le=100, allow_inf_nan=False)
    effective_from: date
    effective_to: Optional[date] = None
    source_url: str = Field(min_length=1, max_length=500)
    date_accessed: date

    @model_validator(mode="after")
    def _validate_ranges(self) -> "FeeRuleCreate":
        if self.price_band_max is not None and self.price_band_max <= self.price_band_min:
            raise ValueError("price_band_max must be greater than price_band_min.")
        if self.effective_to is not None and self.effective_to <= self.effective_from:
            raise ValueError("effective_to must be after effective_from.")
        return self
