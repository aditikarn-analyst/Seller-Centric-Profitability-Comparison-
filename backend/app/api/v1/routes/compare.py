"""Comparison routes (README §15, FR2–FR8).

- POST /compare/research is the primary source-verified comparison endpoint
  backed by ``fee_components``. Authenticated requests persist their run in
  ``research_comparisons`` (and ``products``); anonymous requests are stateless.
- GET /comparisons/research returns paginated authenticated research history.
- POST /compare and POST /compare/bulk run the legacy illustrative ``fee_rules``
  engine (preserved for backward compatibility and clear separation from
  source-verified research calculations).
"""

import io
from datetime import date
from typing import Optional

from fastapi import APIRouter, Depends, File, HTTPException, Query, UploadFile, status
from pydantic import ValidationError
from sqlalchemy.orm import Session

from app.api.deps import get_current_user, get_db, get_optional_user
from app.models import Comparison, ResearchComparison, User
from app.repositories import (
    ComparisonsRepository,
    ProductsRepository,
    ResearchComparisonsRepository,
)
from app.schemas.product import CompareRequest, ResearchCompareRequest
from app.schemas.research_serializers import (
    serialize_platform_result,
    serialize_research_outcome,
    serialize_stored_research_comparison,
)
from app.schemas.serializers import (
    serialize_comparison_response,
    serialize_recommendation,
    serialize_stored_comparison,
)
from app.services.component_engine import ComponentComparisonEngine
from app.services.fee_engine import ComparisonEngine, ProductInput
from app.services.recommendation_engine import recommend

router = APIRouter(tags=["compare"])


def _persist(db, user, payload, rec) -> None:
    """Save the product and one comparison row per platform (authenticated only)."""
    product = ProductsRepository(db).create(
        user_id=user.user_id,
        name=payload.name or f"{payload.category} @ {payload.selling_price}",
        category=payload.category,
        cost_price=payload.cost_price,
        selling_price=payload.selling_price,
        weight_g=payload.weight_g,
        length_cm=payload.length_cm,
        width_cm=payload.width_cm,
        height_cm=payload.height_cm,
    )
    explanation_json = serialize_recommendation(rec)
    rows = [
        Comparison(
            product_id=product.product_id,
            platform_id=r.platform_id,
            rule_id=r.rule_id,
            gross_revenue=r.gross_revenue,
            commission_amount=r.commission,
            fixed_fee_amount=r.fixed_fee,
            shipping_amount=r.shipping,
            gateway_amount=r.gateway,
            gst_amount=r.gst,
            tcs_amount=r.tcs,
            rto_adjusted_cost=r.rto_cost,
            net_payout=r.net_settlement,
            profit=r.profit,
            margin_pct=r.margin_pct,
            breakeven_price=r.breakeven_price,
            explanation=explanation_json,
        )
        for r in rec.ranking
    ]
    ComparisonsRepository(db).add_all(rows)
    db.commit()


def _persist_research(db: Session, user: User, payload: ResearchCompareRequest, outcome) -> int:
    """Persist an authenticated source-verified research comparison run."""
    product = ProductsRepository(db).create(
        user_id=user.user_id,
        name=payload.name,
        category=payload.category,
        cost_price=payload.cost_price,
        selling_price=payload.selling_price,
        weight_g=payload.weight_g,
        length_cm=payload.length_cm,
        width_cm=payload.width_cm,
        height_cm=payload.height_cm,
    )
    serialized_results = [serialize_platform_result(r) for r in outcome.results]
    row = ResearchComparisonsRepository(db).add(
        ResearchComparison(
            user_id=user.user_id,
            product_id=product.product_id,
            product_name=payload.name,
            category=payload.category,
            cost_price=payload.cost_price,
            selling_price=payload.selling_price,
            weight_g=payload.weight_g,
            fulfillment_type=payload.fulfillment_type,
            dataset_version=outcome.dataset_version,
            definitive_winner=outcome.definitive_winner,
            recommendation_note=outcome.recommendation_note,
            results_json=serialized_results,
        )
    )
    db.commit()
    return row.research_comparison_id


@router.post("/compare")
def compare(
    payload: CompareRequest,
    user: Optional[User] = Depends(get_optional_user),
    db: Session = Depends(get_db),
) -> dict:
    results = ComparisonEngine(db).compare(
        ProductInput(
            category=payload.category,
            cost_price=payload.cost_price,
            selling_price=payload.selling_price,
            weight_g=payload.weight_g,
        ),
        on_date=date.today(),
    )
    if not results:
        raise HTTPException(
            status_code=status.HTTP_422_UNPROCESSABLE_ENTITY,
            detail=(
                "No active platform can price this product "
                "(unknown category or weight beyond all shipping slabs)."
            ),
        )

    rec = recommend(results)
    if user is not None:
        _persist(db, user, payload, rec)

    product_view = {
        "name": payload.name,
        "category": payload.category,
        "cost_price": str(payload.cost_price),
        "selling_price": str(payload.selling_price),
        "weight_g": payload.weight_g,
    }
    return serialize_comparison_response(product_view, rec)


@router.post("/compare/research")
def compare_research(
    payload: ResearchCompareRequest,
    user: Optional[User] = Depends(get_optional_user),
    db: Session = Depends(get_db),
) -> dict:
    """Research comparison — authoritative source is the normalized fee_components
    table (source-verified). The legacy fee_rules engine is never used here.

    Returns per-marketplace status (COMPLETE/PARTIAL/UNAVAILABLE), profit bounds,
    full per-component provenance, assumptions, limitations, and sources.
    Authenticated users have their comparison saved to ``research_comparisons``.
    """
    outcome = ComponentComparisonEngine(db).compare(
        ProductInput(
            category=payload.category,
            cost_price=payload.cost_price,
            selling_price=payload.selling_price,
            weight_g=payload.weight_g,
        ),
        fulfillment_type=payload.fulfillment_type,
        on_date=date.today(),
    )
    if not outcome.results:
        raise HTTPException(
            status_code=status.HTTP_422_UNPROCESSABLE_ENTITY,
            detail=(
                "No source-verified fee data for this category. "
                "Fetch supported categories from GET /api/v1/product-categories."
            ),
        )

    research_comparison_id: Optional[int] = None
    if user is not None:
        research_comparison_id = _persist_research(db, user, payload, outcome)

    product_view = {
        "name": payload.name,
        "category": payload.category,
        "cost_price": str(payload.cost_price),
        "selling_price": str(payload.selling_price),
        "weight_g": payload.weight_g,
        "fulfillment_type": payload.fulfillment_type,
    }
    return serialize_research_outcome(
        product_view, outcome, research_comparison_id=research_comparison_id
    )


@router.get("/comparisons/research")
def research_history(
    limit: int = Query(default=50, ge=1, le=200),
    offset: int = Query(default=0, ge=0),
    user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
) -> dict:
    """Paginated source-verified comparison history for the authenticated seller."""
    repo = ResearchComparisonsRepository(db)
    total = repo.count_by_user(user.user_id)
    rows = repo.list_by_user(user.user_id, limit=limit, offset=offset)
    return {
        "total": total,
        "limit": limit,
        "offset": offset,
        "items": [serialize_stored_research_comparison(r) for r in rows],
    }


@router.get("/comparisons")
def history(
    limit: int = Query(default=100, ge=1, le=500),
    offset: int = Query(default=0, ge=0),
    user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
) -> list[dict]:
    rows = ComparisonsRepository(db).list_by_user(
        user.user_id, limit=limit, offset=offset
    )
    return [serialize_stored_comparison(c) for c in rows]


_BULK_REQUIRED_COLUMNS = {"category", "cost_price", "selling_price", "weight_g"}
_BULK_MAX_ROWS = 500          # comfortably above NFR2's >= 200 target
_BULK_MAX_BYTES = 2 * 1024 * 1024  # 2 MiB hard cap against memory DoS


@router.post("/compare/bulk")
async def compare_bulk(
    file: UploadFile = File(...),
    user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
) -> dict:
    """Run the legacy fee engine across a CSV catalogue (FR10, NFR2).

    pandas is imported here only — the single-product path avoids the import
    cost (§10). Columns are read strictly as strings (dtype=str) so binary
    floating point never contaminates monetary fields (NFR3). Each row is
    validated via Pydantic; bad rows are reported in ``errors``.
    """
    import pandas as pd  # local import: bulk path only

    raw = await file.read(_BULK_MAX_BYTES + 1)
    if len(raw) > _BULK_MAX_BYTES:
        raise HTTPException(
            status_code=status.HTTP_413_REQUEST_ENTITY_TOO_LARGE,
            detail=f"CSV file exceeds maximum allowed size ({_BULK_MAX_BYTES // (1024 * 1024)} MB).",
        )
    if not raw.strip():
        raise HTTPException(status_code=400, detail="Uploaded CSV file is empty.")

    try:
        frame = pd.read_csv(io.BytesIO(raw), dtype=str, keep_default_na=True)
    except Exception:
        raise HTTPException(status_code=400, detail="Could not parse CSV")

    missing = _BULK_REQUIRED_COLUMNS - set(frame.columns)
    if missing:
        raise HTTPException(
            status_code=422, detail=f"CSV missing columns: {sorted(missing)}"
        )
    if len(frame) > _BULK_MAX_ROWS:
        raise HTTPException(
            status_code=422, detail=f"Too many rows (max {_BULK_MAX_ROWS})"
        )

    valid_entries: list[tuple[int, ProductInput]] = []
    errors: list[dict] = []

    for idx, row in frame.iterrows():
        line = int(idx) + 2  # +2: header row + 1-based
        raw_cat = row["category"]
        raw_cost = row["cost_price"]
        raw_sell = row["selling_price"]
        raw_weight = row["weight_g"]

        if any(pd.isna(v) for v in (raw_cat, raw_cost, raw_sell, raw_weight)):
            errors.append({"line": line, "error": "Missing required field value"})
            continue

        try:
            validated = CompareRequest(
                category=str(raw_cat).strip(),
                cost_price=str(raw_cost).strip(),
                selling_price=str(raw_sell).strip(),
                weight_g=int(str(raw_weight).strip()),
            )
        except (ValidationError, ValueError, TypeError):
            errors.append({"line": line, "error": "Invalid field value (must be positive numeric values and non-empty category)"})
            continue

        valid_entries.append(
            (
                line,
                ProductInput(
                    category=validated.category,
                    cost_price=validated.cost_price,
                    selling_price=validated.selling_price,
                    weight_g=validated.weight_g,
                ),
            )
        )

    engine = ComparisonEngine(db)
    today = date.today()
    batch_results = engine.compare_many([p for _, p in valid_entries], on_date=today)

    results: list[dict] = []
    for (line, product), platform_results in zip(valid_entries, batch_results):
        if not platform_results:
            errors.append({"line": line, "error": "No platform can price this row"})
            continue

        rec = recommend(platform_results)
        results.append(
            {
                "line": line,
                "category": product.category,
                "selling_price": str(product.selling_price),
                "winner": rec.winner,
                "margin_over_next": str(rec.margin_over_next),
                "winner_profit": str(rec.ranking[0].profit),
            }
        )

    errors.sort(key=lambda e: e["line"])
    return {
        "total_rows": int(len(frame)),
        "processed": len(results),
        "failed": len(errors),
        "results": results,
        "errors": errors,
    }
