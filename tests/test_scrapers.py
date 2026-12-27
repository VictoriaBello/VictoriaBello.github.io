import os
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
SCRIPTS_DIR = ROOT / "scripts"
if str(SCRIPTS_DIR) not in sys.path:
    sys.path.insert(0, str(SCRIPTS_DIR))

# fetch_facebook.py lee os.environ["APIFY_TOKEN"] al importarse
os.environ.setdefault("APIFY_TOKEN", "dummy-test-token")

import validate_data
from unittest.mock import MagicMock
sys.modules.setdefault("easyocr", MagicMock())

import fetch_poa_results
import fetch_facebook
import fetch_caniva_results


def test_validate_data_helpers():
    assert validate_data.check_date("2026-12-27", "test") == []
    assert validate_data.check_date("2026-12-27 / 2026-12-28", "test") == []
    assert len(validate_data.check_date("27-12-2026", "test")) == 1
    assert validate_data.is_invalid_number(-1) is True
    assert validate_data.is_invalid_number(float("nan")) is True
    assert validate_data.is_invalid_number(True) is True
    assert validate_data.is_invalid_number(95) is False
    assert validate_data.collect_keys({"a": {"b": 1}, "c": 2}) == ["a.b", "c"]


def test_poa_helpers():
    assert fetch_poa_results.normalize_url("/docs/test.pdf") == "/docs/test.pdf"
    assert fetch_poa_results.normalize_url("https://clubpoa.com.ar/docs/test.pdf").startswith("http")
    assert fetch_poa_results.to_score("95") == 95
    assert fetch_poa_results.to_score("") is None
    assert fetch_poa_results.norm_cat("IGP 3") == "IGP 3"
    assert fetch_poa_results.norm_cat("igp3") == "IGP 3"
    assert fetch_poa_results.norm_cat("BH") is None


def test_poa_validate_totals_marks_warning():
    items = [
        {
            "id": "test-1",
            "podium": [
                {"handler": "A", "a": 80, "b": 80, "c": 90, "total": 260},
                {"handler": "B", "a": 90, "b": 90, "c": 90, "total": 270},
            ],
        }
    ]
    fetch_poa_results.validate_totals(items)
    assert "250" in (items[0]["podium"][0].get("scoreWarning") or "")
    assert "260" in (items[0]["podium"][0].get("scoreWarning") or "")
    assert items[0]["podium"][0].get("computedTotal") == 250
    assert not items[0]["podium"][1].get("scoreWarning")


def test_facebook_classify_and_images():
    assert fetch_facebook.classify_post("Seminario de adiestramiento este sábado", False) is None
    assert fetch_facebook.classify_post("Resultados oficiales del Sieger 2026", False) is not None
    assert fetch_facebook.extract_images({"media": [{"photo_image": {"uri": "https://img/1.jpg"}}]}) == ["https://img/1.jpg"]
    assert fetch_facebook.extract_images({}) == []


def test_caniva_helpers():
    assert fetch_caniva_results.parse_date("27.12.2026") == "2026-12-27"
    assert fetch_caniva_results.parse_date("sin fecha") is None
    assert fetch_caniva_results.extract_int("98") == 98
    assert fetch_caniva_results.extract_int("98 pts") is None
    assert fetch_caniva_results.extract_int("-") is None
    assert fetch_caniva_results.build_api_url("https://www.caniva.com/result/12345").startswith("http")
