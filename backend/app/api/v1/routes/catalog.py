"""Catalog routes — authoritative product categories and marketplace metadata.

Exposes the source-verified category list and platform catalog so clients never
hardcode dropdown options or platform metadata.
"""

from fastapi import APIRouter, Depends, Query
from sqlalchemy import select
from sqlalchemy.orm import Session

from app.api.deps import get_db
from app.core.dataset_metadata import dataset_metadata
from app.core.platform_types import PRODUCT_CATEGORIES
from app.db.seed.category_mapping import CATEGORY_MAP, INTERNAL_CATEGORIES
from app.models import FeeComponent, Platform

router = APIRouter(tags=["catalog"])


@router.get("/product-categories")
def list_product_categories() -> dict:
    """Return the source-verified research categories and marketplace mappings."""
    categories = [
        {
            "name": cat,
            "marketplaces": {
                marketplace: {
                    "mapped_category": mapped,
                    "confidence_note": note,
                }
                for marketplace, (mapped, note) in CATEGORY_MAP.get(cat, {}).items()
            },
        }
        for cat in INTERNAL_CATEGORIES
    ]
    return {
        **dataset_metadata(),
        "categories": categories,
        "legacy_taxonomy_categories": list(PRODUCT_CATEGORIES),
    }


@router.get("/platforms")
def list_platforms(
    include_d2c: bool = Query(default=False),
    verified_only: bool = Query(default=False),
    db: Session = Depends(get_db),
) -> dict:
    """Return marketplace catalog with seller-support and verification status."""
    stmt = select(Platform).where(Platform.is_active.is_(True)).order_by(Platform.name.asc())
    if not include_d2c:
        stmt = stmt.where(Platform.seller_supported.is_(True))
    platforms = list(db.scalars(stmt))

    # Batch-fetch verified categories per platform in 1 query.
    comp_rows = db.execute(
        select(FeeComponent.platform_id, FeeComponent.category).distinct()
    ).all()
    cats_by_platform: dict[int, list[str]] = {}
    for pid, cat in comp_rows:
        cats_by_platform.setdefault(pid, []).append(cat)
    for cats in cats_by_platform.values():
        cats.sort()

    items = []
    for p in platforms:
        verified_cats = cats_by_platform.get(p.platform_id, [])
        has_verified = len(verified_cats) > 0
        if verified_only and not has_verified:
            continue
        items.append(
            {
                "platform_id": p.platform_id,
                "name": p.name,
                "slug": p.slug,
                "platform_category": p.platform_category,
                "business_model": p.business_model,
                "website": p.website,
                "seller_supported": p.seller_supported,
                "has_verified_components": has_verified,
                "verified_categories": verified_cats,
            }
        )

    return {
        **dataset_metadata(),
        "count": len(items),
        "platforms": items,
    }
