from typing import Annotated

from fastapi import APIRouter, Depends
from sqlalchemy.orm import Session

from app import crud
from app.database import get_db
from app.models import Listing
from app.schemas import DashboardSummary, FilterOptions, ListingFilters, NameCount

router = APIRouter(prefix="/api/dashboard", tags=["Dashboard"])

Filters = Annotated[ListingFilters, Depends()]


@router.get("/summary", response_model=DashboardSummary)
def summary(filters: Filters, db: Session = Depends(get_db)):
    return crud.get_summary(db, filters)


@router.get("/cities", response_model=list[NameCount])
def city_report(filters: Filters, db: Session = Depends(get_db)):
    return crud.count_by(db, Listing.city, filters)


@router.get("/categories", response_model=list[NameCount])
def category_report(filters: Filters, db: Session = Depends(get_db)):
    return crud.count_by(db, Listing.category, filters)


@router.get("/sources", response_model=list[NameCount])
def source_report(filters: Filters, db: Session = Depends(get_db)):
    return crud.count_by(db, Listing.source, filters)


@router.get("/filters", response_model=FilterOptions)
def filter_options(db: Session = Depends(get_db)):
    return crud.get_filter_options(db)
