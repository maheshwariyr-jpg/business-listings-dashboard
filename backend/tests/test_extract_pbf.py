"""Extractor tests on a tiny made-up map written in OpenStreetMap XML."""

from xml.sax.saxutils import quoteattr

import pytest

from scripts import extract_pbf
from scripts.csv_io import read_rows, write_listings
from scripts.import_listings import validate_rows


def tag_xml(tags: dict) -> str:
    return "".join(f"<tag k={quoteattr(k)} v={quoteattr(v)}/>" for k, v in tags.items())


def square(first_node: int, way_id: int, west: float, south: float, size: float, tags: dict):
    corners = [(0, 0), (size, 0), (size, size), (0, size)]
    nodes = "".join(
        f'<node id="{first_node + i}" version="1" lat="{south + y}" lon="{west + x}"/>'
        for i, (x, y) in enumerate(corners)
    )
    refs = "".join(f'<nd ref="{first_node + i}"/>' for i in (0, 1, 2, 3, 0))
    return nodes, f'<way id="{way_id}" version="1">{refs}{tag_xml(tags)}</way>'


def business(node_id: int, lat: float, lon: float, **changes) -> str:
    tags = {"name": f"Shop {node_id}", "shop": "convenience", "addr:street": "Test Road"}
    tags.update({key.replace("__", ":"): value for key, value in changes.items()})
    tags = {key: value for key, value in tags.items() if value}
    return f'<node id="{node_id}" version="1" lat="{lat}" lon="{lon}">{tag_xml(tags)}</node>'


@pytest.fixture
def map_file(tmp_path):
    city_nodes, city_way = square(900, 90, 77.0, 28.0, 1.0, {"place": "city", "name": "Testpur"})
    building_nodes, building_way = square(
        950, 95, 77.2, 28.2, 0.001,
        {"amenity": "bank", "name": "Corner Bank", "addr:street": "Test Road"},
    )
    nodes = [
        business(1, 28.5, 77.5, phone="+91 11 2345 6789;+91 99"),
        business(2, 28.5, 77.5, addr__city="gurgaon", shop="vacant", office="company"),
        business(3, 40.0, 10.0),  # outside every boundary and without addr:city
        business(4, 28.5, 77.5, addr__street="", addr__housenumber="7"),
        business(5, 28.5, 77.5, name=""),
        business(6, 28.5, 77.5, name="Shop 1"),  # same name, address and city as node 1
        business(7, 28.5, 77.5, addr__street="", addr__suburb="Old Quarter"),
        business(8, 30.5, 80.5),  # inside the Delhi boundary relation
    ]
    outline_nodes, outline_way = square(970, 97, 80.0, 30.0, 1.0, {})
    delhi = {"type": "boundary", "boundary": "administrative", "admin_level": "4", "name": "Delhi"}
    relation = (
        '<relation id="5" version="1"><member type="way" ref="97" role="outer"/>'
        f"{tag_xml(delhi)}</relation>"
    )
    content = (
        '<?xml version="1.0" encoding="UTF-8"?><osm version="0.6">'
        + "".join(nodes) + city_nodes + building_nodes + outline_nodes
        + city_way + building_way + outline_way + relation
        + "</osm>"
    )
    path = tmp_path / "tiny.osm"
    path.write_text(content, encoding="utf-8")
    return path


def test_extract_uses_only_tags_and_boundaries(map_file):
    listings, osm_ids, statistics = extract_pbf.extract(map_file)
    by_id = dict(zip(osm_ids, listings, strict=True))

    assert sorted(by_id) == ["node/1", "node/2", "node/7", "node/8", "way/95"]
    assert by_id["node/8"].city == "Delhi"
    assert (by_id["node/1"].city, by_id["node/1"].phone) == ("Testpur", "+91 11 2345 6789")
    assert (by_id["node/2"].city, by_id["node/2"].category) == ("Gurugram", "Commercial Office")
    assert by_id["node/7"].address == "Old Quarter, Testpur"
    assert (by_id["way/95"].city, by_id["way/95"].category) == ("Testpur", "Bank")
    assert by_id["way/95"].phone is None
    assert {listing.source for listing in listings} == {"OpenStreetMap"}
    assert statistics["skipped_no_city"] == 1
    assert statistics["skipped_no_address"] == 1
    assert statistics["skipped_no_name"] == 1
    assert statistics["duplicates"] == 1


def test_output_with_osm_ids_imports(map_file, tmp_path):
    listings, osm_ids, _ = extract_pbf.extract(map_file)
    path = tmp_path / "out.csv"
    write_listings(path, listings, osm_ids)
    rows = read_rows(path)

    assert [row["osm_id"] for row in rows] == osm_ids
    assert validate_rows(rows) == listings


@pytest.mark.parametrize(
    "tags, expected",
    [
        ({"office": "government"}, None),
        ({"shop": "vacant"}, None),
        ({"shop": "florist"}, "Florist"),
        ({"office": "it"}, "IT Office"),
        ({"amenity": "school"}, None),
    ],
)
def test_categories(tags, expected):
    assert extract_pbf.get_category(tags) == expected


def test_state_boundaries_are_not_treated_as_cities():
    state = {"boundary": "administrative", "admin_level": "4"}

    assert extract_pbf.boundary_city_name({**state, "name": "Haryana"}) is None
    assert extract_pbf.boundary_city_name({**state, "name": "Delhi"}) == "Delhi"
