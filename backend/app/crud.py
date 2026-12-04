from sqlalchemy import Select, distinct, func, insert, select
from sqlalchemy.exc import IntegrityError, OperationalError
from sqlalchemy.orm import InstrumentedAttribute, Session

from app.models import Listing
from app.schemas import (
    BulkInsertResult,
    DashboardSummary,
    FilterOptions,
    ListingCreate,
    ListingFilters,
    NameCount,
)

MYSQL_DUPLICATE_ENTRY = 1062
MYSQL_DEADLOCK = 1213
MAX_INSERT_ATTEMPTS = 5
SORT_COLUMNS = {
    "business_name": Listing.business_name,
    "category": Listing.category,
    "city": Listing.city,
    "created_at": Listing.created_at,
}


def is_duplicate_listing(error: IntegrityError) -> bool:
    """True only when MySQL rejected a row because its dedupe_key already exists."""
    code, message = error.orig.args
    return code == MYSQL_DUPLICATE_ENTRY and "uq_listing_dedupe_key" in message


def insert_new_rows(db: Session, rows: list[dict]) -> int:
    """Insert row by row and return how many were new.

    The unique index rejects a duplicate, whether it comes from this request, an
    earlier one or a concurrent one. MySQL undoes only that statement, so the
    transaction carries on. Any other database error is raised.
    """
    inserted = 0
    for row in rows:
        try:
            db.execute(insert(Listing).values(row))
            inserted += 1
        except IntegrityError as error:
            if not is_duplicate_listing(error):
                raise
    return inserted


def bulk_insert_listings(db: Session, listings: list[ListingCreate]) -> BulkInsertResult:
    """Insert all new listings in one transaction and count the duplicates skipped."""
    rows = [{**listing.model_dump(), "dedupe_key": listing.dedupe_key()} for listing in listings]
    # A consistent insert order makes deadlocks between overlapping imports rarer.
    rows.sort(key=lambda row: row["dedupe_key"])

    for attempt in range(1, MAX_INSERT_ATTEMPTS + 1):
        try:
            inserted = insert_new_rows(db, rows)
            db.commit()
            break
        except Exception as error:
            db.rollback()
            # MySQL cancels one side of a deadlock and expects it to be run again.
            deadlock = isinstance(error, OperationalError) and error.orig.args[0] == MYSQL_DEADLOCK
            if not deadlock or attempt == MAX_INSERT_ATTEMPTS:
                raise
    return BulkInsertResult(received=len(rows), inserted=inserted, duplicates=len(rows) - inserted)


def apply_filters(statement: Select, filters: ListingFilters) -> Select:
    for column_name, value in filters.model_dump().items():
        if value:
            statement = statement.where(getattr(Listing, column_name) == value)
    return statement


def get_listings(
    db: Session,
    filters: ListingFilters,
    search: str | None,
    page: int,
    page_size: int,
    sort_by: str,
    descending: bool,
) -> tuple[list[Listing], int]:
    """Return one page of matching listings and the total number of matches."""
    statement = apply_filters(select(Listing), filters)
    if search:
        statement = statement.where(Listing.business_name.contains(search, autoescape=True))

    total = db.scalar(select(func.count()).select_from(statement.subquery()))

    sort_column = SORT_COLUMNS[sort_by]
    order = sort_column.desc() if descending else sort_column.asc()
    # The id tie-breaker keeps rows from moving between pages.
    statement = statement.order_by(order, Listing.id)
    statement = statement.offset((page - 1) * page_size).limit(page_size)
    return list(db.scalars(statement)), total


def get_summary(db: Session, filters: ListingFilters) -> DashboardSummary:
    statement = select(
        func.count(Listing.id).label("total_listings"),
        func.count(distinct(Listing.city)).label("cities"),
        func.count(distinct(Listing.category)).label("categories"),
        func.count(distinct(Listing.source)).label("sources"),
    )
    row = db.execute(apply_filters(statement, filters)).one()
    return DashboardSummary(**row._asdict())


def count_by(
    db: Session, column: InstrumentedAttribute, filters: ListingFilters
) -> list[NameCount]:
    """Count listings grouped by one column, largest group first."""
    total = func.count(Listing.id)
    statement = select(column, total).group_by(column).order_by(total.desc(), column)
    rows = db.execute(apply_filters(statement, filters))
    return [NameCount(name=name, count=count) for name, count in rows]


def get_filter_options(db: Session) -> FilterOptions:
    """List every stored value, so dropdown choices do not vanish after filtering."""

    def distinct_values(column: InstrumentedAttribute) -> list[str]:
        return list(db.scalars(select(column).distinct().order_by(column)))

    return FilterOptions(
        cities=distinct_values(Listing.city),
        categories=distinct_values(Listing.category),
        sources=distinct_values(Listing.source),
    )
