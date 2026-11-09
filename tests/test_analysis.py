import pandas as pd
import pytest

from nycstay.analysis import livability_table, price_vs_livability, rank_correlation
from nycstay.areas import KM_PER_DEG_LAT, KM_PER_DEG_LON, neighbourhood_areas


def _square(name: str, x0: float, size: float) -> dict:
    ring = [[x0, 0], [x0 + size, 0], [x0 + size, size], [x0, size], [x0, 0]]
    return {
        "type": "Feature",
        "properties": {"neighbourhood": name, "neighbourhood_group": "Boro"},
        "geometry": {"type": "Polygon", "coordinates": [ring]},
    }


GEOJSON = {
    "type": "FeatureCollection",
    # "Split" has two features, like the few NYC neighbourhoods drawn as separate pieces.
    "features": [_square("Big", 0, 0.02), _square("Split", 1, 0.01), _square("Split", 2, 0.01)],
}

SCORES = pd.DataFrame(
    {
        "neighbourhood": ["Big", "Big", "Split", "Split"],
        "borough": ["A", "A", "B", "B"],
        "room_type": ["Entire home/apt", "Private room"] * 2,
        "n_priced": [10, 3, 8, 6],
        "median_price": [300.0, 90.0, 120.0, 70.0],
        "n_listings_all": [100, 100, 2, 2],
        "n_complaints": [4000, 4000, 1000, 1000],
    }
)
AREAS = neighbourhood_areas(GEOJSON)
SCORES["area_km2"] = SCORES["neighbourhood"].map(AREAS)
SCORES["complaints_per_km2"] = SCORES["n_complaints"] / SCORES["area_km2"]


def test_areas_in_km2_and_summed_by_name():
    areas = neighbourhood_areas(GEOJSON)
    unit = KM_PER_DEG_LAT * KM_PER_DEG_LON  # one square degree in km²
    assert areas["Big"] == pytest.approx(0.0004 * unit)
    assert areas["Split"] == pytest.approx(2 * 0.0001 * unit)


def test_livability_table_one_row_per_neighbourhood():
    table = livability_table(SCORES).set_index("neighbourhood")
    assert len(table) == 2
    assert table.loc["Big", "complaints_per_100"] == pytest.approx(4000)
    # Per 100 listings, Split looks far worse; per km² it is the quieter one.
    assert table.loc["Split", "complaints_per_100"] > table.loc["Big", "complaints_per_100"]
    assert table.loc["Split", "complaints_per_km2"] < table.loc["Big", "complaints_per_km2"]


def test_rank_correlation():
    a = pd.Series([1, 2, 3, 4])
    assert rank_correlation(a, a * 10) == 1.0
    assert rank_correlation(a, -a) == -1.0


def test_price_vs_livability_filters_room_type_and_sample_size():
    livability = livability_table(SCORES)
    rooms = price_vs_livability(SCORES, livability, "Private room")
    assert rooms["neighbourhood"].tolist() == ["Split"]  # Big has only 3 priced rooms

    homes = price_vs_livability(SCORES, livability).set_index("neighbourhood")
    assert bool(homes.loc["Split", "affordable"]) and bool(homes.loc["Split", "quiet"])
    assert not homes.loc["Big", "affordable"] and not homes.loc["Big", "quiet"]
