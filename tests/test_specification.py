from pathlib import Path

import yaml

ROOT = Path(__file__).resolve().parents[1]


def test_a5_and_36_pages_remain_defaults_for_colouring_and_activity_products():
    spec = yaml.safe_load((ROOT / "BOOK_SPECIFICATION.yaml").read_text(encoding="utf-8"))
    defaults = spec["defaults"]
    assert defaults["trim_size"]["width_mm"] == 148
    assert defaults["trim_size"]["height_mm"] == 210
    assert defaults["interior_pages"] == 36
    assert defaults["minimum_interior_pages"] == 36


def test_companion_editions_are_not_universal():
    spec = yaml.safe_load((ROOT / "BOOK_SPECIFICATION.yaml").read_text(encoding="utf-8"))
    catalogue = spec["catalogue"]
    assert catalogue["companion_editions"] == "optional_and_category_specific"
    assert catalogue["page_count_policy"] == "category_specific_not_universal"


def test_colouring_activity_pairing_standards_are_preserved_as_product_defaults():
    spec = yaml.safe_load((ROOT / "BOOK_SPECIFICATION.yaml").read_text(encoding="utf-8"))
    pairing = spec["defaults"]["pairing"]
    assert pairing["required"] is True
    assert pairing["identical_page_numbering"] is True
    assert pairing["one_solution_page_per_original_page"] is True


def test_catalogue_covers_multiple_book_genres_for_ages_zero_to_thirteen():
    spec = yaml.safe_load((ROOT / "BOOK_SPECIFICATION.yaml").read_text(encoding="utf-8"))
    catalogue = spec["catalogue"]
    assert catalogue["audience_age_min"] == 0
    assert catalogue["audience_age_max"] == 13
    assert len(catalogue["book_categories"]) >= 12
