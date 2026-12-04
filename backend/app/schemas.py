import hashlib
import re
import string
import unicodedata
from datetime import datetime
from typing import Annotated

from pydantic import BaseModel, ConfigDict, Field, StringConstraints, field_validator

MAX_BULK_LISTINGS = 1000
PHONE_PATTERN = re.compile(r"^\+?[0-9 ()\-]+$")


def clean_text(value: str) -> str:
    """Normalise unicode and collapse runs of whitespace into single spaces."""
    return " ".join(unicodedata.normalize("NFKC", value).split())


def normalize_label(value: str) -> str:
    """Give all-lowercase or all-uppercase labels a consistent title case."""
    if value.islower() or value.isupper():
        # capwords, unlike str.title, does not produce "Men'S Wear".
        return string.capwords(value)
    return value


def required_text(max_length: int):
    return Annotated[str, StringConstraints(min_length=1, max_length=max_length)]


class ListingCreate(BaseModel):
    model_config = ConfigDict(extra="forbid")

    business_name: required_text(255)
    category: required_text(100)
    city: required_text(100)
    address: required_text(500)
    phone: str | None = Field(default=None, max_length=30)
    source: required_text(100)

    @field_validator("*", mode="before")
    @classmethod
    def clean_strings(cls, value):
        # Runs before the length checks, so whitespace-only values are rejected.
        return clean_text(value) if isinstance(value, str) else value

    @field_validator("category", "city")
    @classmethod
    def normalize_labels(cls, value: str) -> str:
        return normalize_label(value)

    @field_validator("phone", mode="before")
    @classmethod
    def blank_phone_to_none(cls, value):
        return None if isinstance(value, str) and not value.strip() else value

    @field_validator("phone")
    @classmethod
    def check_phone(cls, value: str | None) -> str | None:
        if value is None:
            return None
        digit_count = sum(character.isdigit() for character in value)
        if not PHONE_PATTERN.match(value) or not 6 <= digit_count <= 15:
            raise ValueError("phone must contain 6-15 digits and only + ( ) - or spaces")
        return value

    def dedupe_key(self) -> str:
        """Two listings with the same name, address and city are duplicates."""
        identity = "|".join((self.business_name, self.address, self.city)).casefold()
        return hashlib.sha256(identity.encode("utf-8")).hexdigest()


class BulkInsertRequest(BaseModel):
    model_config = ConfigDict(extra="forbid")

    listings: list[ListingCreate] = Field(min_length=1, max_length=MAX_BULK_LISTINGS)


class BulkInsertResult(BaseModel):
    received: int
    inserted: int
    duplicates: int


class ListingRead(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: int
    business_name: str
    category: str
    city: str
    address: str
    phone: str | None
    source: str
    created_at: datetime


class ListingPage(BaseModel):
    items: list[ListingRead]
    total: int
    page: int
    page_size: int


class DashboardSummary(BaseModel):
    total_listings: int
    cities: int
    categories: int
    sources: int


class NameCount(BaseModel):
    name: str
    count: int


class FilterOptions(BaseModel):
    cities: list[str]
    categories: list[str]
    sources: list[str]


class HealthStatus(BaseModel):
    status: str
    database: str


class ListingFilters(BaseModel):
    """Optional exact-match filters shared by the listing and dashboard routes."""

    city: str | None = Field(default=None, max_length=100)
    category: str | None = Field(default=None, max_length=100)
    source: str | None = Field(default=None, max_length=100)
