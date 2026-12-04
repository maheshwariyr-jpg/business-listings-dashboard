import pytest


def names(response) -> list[str]:
    return [item["business_name"] for item in response.json()["items"]]


def test_empty_database(client):
    assert client.get("/api/listings").json() == {
        "items": [], "total": 0, "page": 1, "page_size": 20,
    }
    assert client.get("/api/dashboard/summary").json() == {
        "total_listings": 0, "cities": 0, "categories": 0, "sources": 0,
    }
    for report in ("cities", "categories", "sources"):
        assert client.get(f"/api/dashboard/{report}").json() == []
    assert client.get("/api/dashboard/filters").json() == {
        "cities": [], "categories": [], "sources": [],
    }


def test_summary_and_reports(seeded_client):
    get = lambda path: seeded_client.get(f"/api/dashboard/{path}").json()  # noqa: E731

    assert get("summary") == {"total_listings": 5, "cities": 2, "categories": 4, "sources": 2}
    assert get("cities") == [{"name": "Delhi", "count": 3}, {"name": "Pune", "count": 2}]
    assert get("categories") == [
        {"name": "Bakery", "count": 2},
        {"name": "Grocery Store", "count": 1},
        {"name": "Pharmacy", "count": 1},
        {"name": "Salon", "count": 1},
    ]
    assert get("sources") == [
        {"name": "Synthetic Sample", "count": 4},
        {"name": "Other", "count": 1},
    ]


@pytest.mark.parametrize(
    "params, expected_total",
    [
        ({}, 5),
        ({"city": "Delhi"}, 3),
        ({"category": "Bakery"}, 2),
        ({"source": "Other"}, 1),
        ({"city": "Delhi", "category": "Bakery"}, 1),
        ({"city": "Delhi", "category": "Salon", "source": "Other"}, 1),
        ({"city": "Pune", "source": "Other"}, 0),
        ({"city": "Delhi' OR '1'='1"}, 0),
    ],
)
def test_filters_are_consistent_everywhere(seeded_client, params, expected_total):
    summary = seeded_client.get("/api/dashboard/summary", params=params).json()
    listings = seeded_client.get("/api/listings", params=params).json()

    assert summary["total_listings"] == listings["total"] == expected_total
    for report in ("cities", "categories", "sources"):
        rows = seeded_client.get(f"/api/dashboard/{report}", params=params).json()
        assert sum(row["count"] for row in rows) == expected_total
        assert len(rows) == summary[report]


def test_filter_options_ignore_selected_filters(seeded_client):
    options = seeded_client.get("/api/dashboard/filters", params={"city": "Pune"}).json()

    assert options["cities"] == ["Delhi", "Pune"]
    assert options["sources"] == ["Other", "Synthetic Sample"]


def test_search_is_case_insensitive_and_combines_with_filters(seeded_client):
    assert names(seeded_client.get("/api/listings?search=bAkErY")) == [
        "Amber Bakery", "Cedar Bakery",
    ]
    assert names(seeded_client.get("/api/listings?search=bakery&city=Delhi")) == ["Cedar Bakery"]
    assert names(seeded_client.get("/api/listings?search=nothing")) == []


@pytest.mark.parametrize("wildcard", ["%", "_"])
def test_search_treats_wildcards_literally(seeded_client, wildcard):
    response = seeded_client.get("/api/listings", params={"search": wildcard})

    assert names(response) == ["100% Fresh_Mart"]


def test_pagination_covers_every_row_once(seeded_client):
    pages = [
        seeded_client.get("/api/listings", params={"page": page, "page_size": 2})
        for page in (1, 2, 3, 4)
    ]

    assert [len(names(page)) for page in pages] == [2, 2, 1, 0]
    assert all(page.json()["total"] == 5 for page in pages)
    assert len({name for page in pages for name in names(page)}) == 5


def test_sorting(seeded_client):
    ascending = names(seeded_client.get("/api/listings"))
    descending = names(seeded_client.get("/api/listings?sort_order=desc"))

    assert ascending == sorted(ascending)
    assert descending == ascending[::-1]


@pytest.mark.parametrize(
    "query", ["page=0", "page_size=0", "page_size=101", "sort_by=phone", "sort_order=up"]
)
def test_invalid_query_parameters(client, query):
    assert client.get(f"/api/listings?{query}").status_code == 422


def test_missing_phone_is_returned_as_null(seeded_client):
    item = seeded_client.get("/api/listings?search=pharmacy").json()["items"][0]

    assert item["phone"] is None
