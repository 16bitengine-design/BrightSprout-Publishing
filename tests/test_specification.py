from pathlib import Path

import yaml

ROOT = Path(__file__).resolve().parents[1]


def test_a5_and_page_count_standards():
    spec = yaml.safe_load((ROOT / "BOOK_SPECIFICATION.yaml").read_text(encoding="utf-8"))
    defaults = spec["defaults"]
    assert defaults["trim_size"]["width_mm"] == 148
    assert defaults["trim_size"]["height_mm"] == 210
    assert defaults["interior_pages"] == 36


def test_every_book_requires_a_matching_solution():
    spec = yaml.safe_load((ROOT / "BOOK_SPECIFICATION.yaml").read_text(encoding="utf-8"))
    pairing = spec["defaults"]["pairing"]
    assert pairing["required"] is True
    assert pairing["identical_page_numbering"] is True
    assert pairing["one_solution_page_per_original_page"] is True


def test_solution_colours_are_reference_examples():
    spec = yaml.safe_load((ROOT / "BOOK_SPECIFICATION.yaml").read_text(encoding="utf-8"))
    assert spec["defaults"]["solution"]["colours_are_suggestions"] is True
