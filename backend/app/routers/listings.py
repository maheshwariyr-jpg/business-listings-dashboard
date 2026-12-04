from typing import Annotated, Literal

from fastapi import APIRouter, Depends, Query
from sqlalchemy.orm import Session

from app import crud
from app.database import get_db
from app.schemas import BulkInsertRequest, BulkInsertResult, ListingFilters, ListingPage

router = APIRouter(prefix="/api/listings", tags=["Listings"])


@router.get("", response_model=ListingPage)
def list_listings(
    filters: Annotated[ListingFilters, Depends()],
    search: Annotated[
        str | None, Query(max_length=255, description="Part of a business name")
    ] = None,
    page: Annotated[int, Query(ge=1, le=100_000)] = 1,
    page_size: Annotated[int, Query(ge=1, le=100)] = 20,
    sort_by: Literal["business_name", "category", "city", "created_at"] = "business_name",
    sort_order: Literal["asc", "desc"] = "asc",
    db: Session = Depends(get_db),
):
    """Search, filter, sort and page through listings."""
    items, total = crud.get_listings(
        db,
        filters,
        search.strip() if search else None,
        page,
        page_size,
        sort_by,
        descending=sort_order == "desc",
    )
    return {"items": items, "total": total, "page": page, "page_size": page_size}


@router.post("/bulk", response_model=BulkInsertResult)
def create_listings(request: BulkInsertRequest, db: Session = Depends(get_db)):
    """Insert up to 1000 listings.

    The request is all-or-nothing for validation: one invalid record rejects the
    whole request with status 422. Valid duplicates are skipped and counted.
    """
    return crud.bulk_insert_listings(db, request.listings)
