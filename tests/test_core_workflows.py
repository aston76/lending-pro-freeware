import base64
import hashlib
import importlib
import io
import json
import os
import re
import sqlite3
import sys
from pathlib import Path


PROJECT_MODULES = [
    "app_config",
    "currency_utils",
    "api",
    "backup",
    "database",
    "demo_generator",
    "excel_export",
    "loan_engine",
    "logger",
    "ocr_identity",
    "pdf_generator",
]


def app_support_dir(home):
    if sys.platform == "win32":
        return os.path.join(home, "PH-Lending")
    if sys.platform == "darwin":
        return os.path.join(home, "Library", "Application Support", "PH-Lending")
    return os.path.join(home, ".local", "share", "PH-Lending")


def fresh_modules(tmp_path, monkeypatch):
    monkeypatch.setenv("HOME", str(tmp_path))
    monkeypatch.setenv("USERPROFILE", str(tmp_path))
    monkeypatch.setenv("APPDATA", str(tmp_path))
    monkeypatch.delenv("PH_LENDING_DATA_DIR", raising=False)
    for name in PROJECT_MODULES:
        sys.modules.pop(name, None)
    api = importlib.import_module("api")
    database = importlib.import_module("database")
    backup = importlib.import_module("backup")
    return api, database, backup


def fresh_api(tmp_path, monkeypatch):
    api, database, backup = fresh_modules(tmp_path, monkeypatch)
    return api.Api(), api, database, backup


def test_currency_setting_is_validated_and_persisted(tmp_path, monkeypatch):
    api_obj, _, _, _ = fresh_api(tmp_path, monkeypatch)

    assert api_obj.save_settings({"currency": "eur"}) is True
    assert api_obj.get_settings()["currency"] == "EUR"

    assert api_obj.save_settings({"currency": "not-a-currency"}) is True
    assert api_obj.get_settings()["currency"] == "PHP"


def test_light_theme_is_default_and_dark_theme_remains_available():
    project_root = Path(__file__).resolve().parents[1]
    index_source = (project_root / "web" / "index.html").read_text(encoding="utf-8")
    app_source = (project_root / "web" / "app.js").read_text(encoding="utf-8")
    styles_source = (project_root / "web" / "styles.css").read_text(encoding="utf-8")

    assert '<html lang="en">' in index_source
    assert "darkMode: false" in app_source
    assert "savedTheme === 'dark'" in app_source
    assert ".dark {" in styles_source


def make_client(api_obj, first_name="Ana", last_name="Diaz"):
    return api_obj.create_client({
        "first_name": first_name,
        "last_name": last_name,
        "contact": "09171234567",
        "rating": 3,
    })


def test_philippine_identity_text_prefills_reviewable_customer_fields():
    from ocr_identity import OcrLine, parse_identity_lines

    result = parse_identity_lines([
        OcrLine("REPUBLIC OF THE PHILIPPINES", 0.99, "front"),
        OcrLine("PHILIPPINE IDENTIFICATION CARD", 0.99, "front"),
        OcrLine("PSN: 1234-5678-9012", 0.98, "front"),
        OcrLine("SURNAME: DELA CRUZ", 0.98, "front"),
        OcrLine("GIVEN NAMES: JUAN MIGUEL", 0.98, "front"),
        OcrLine("DATE OF BIRTH: 1990-05-17", 0.98, "front"),
        OcrLine("SEX: MALE", 0.98, "front"),
        OcrLine("ADDRESS: 123 RIZAL STREET, MANILA", 0.98, "back"),
    ])

    assert result["document_type"] == "Philippine National ID"
    assert result["fields"] == {
        "id_type": "Philippine National ID",
        "first_name": "Juan Miguel",
        "last_name": "Dela Cruz",
        "id_number": "1234-5678-9012",
        "gender": "male",
        "address": "123 RIZAL STREET, MANILA",
        "date_of_birth": "1990-05-17",
    }
    assert result["confidence"] >= 0.95
    assert result["warnings"] == []


def test_lto_column_layout_maps_values_instead_of_label_rows():
    from ocr_identity import OcrLine, parse_identity_lines

    text = [
        "REPUBLIC OF THE PHILIPPINES", "LAND TRANSPORTATION OFFICE",
        "DRIVER'S LICENSE", "Last Name", "Firet Name", "Middle Name",
        "SAMPLE", "JUAN", "DELA CRUZ", "Nationality", "Sex",
        "Date of Birth", "Weight (kg)", "Height (m)", "PHL", "M",
        "1990-05-17", "70", "1.70", "Address",
        "123 SAMPLE STREET MANILA", "License No.", "Expiration Date",
        "Cade", "N01-23-456789", "2030-05-17", "NCR",
    ]
    result = parse_identity_lines([OcrLine(value, 0.97, "front") for value in text])

    assert result["document_type"] == "Philippine Driver's License"
    assert result["fields"]["last_name"] == "Sample"
    assert result["fields"]["first_name"] == "Juan Dela Cruz"
    assert result["fields"]["nationality"] == "Philippines"
    assert result["fields"]["gender"] == "male"
    assert result["fields"]["date_of_birth"] == "1990-05-17"
    assert result["fields"]["id_number"] == "N01-23-456789"
    assert result["fields"]["id_expiry_date"] == "2030-05-17"
    assert result["fields"]["address"] == "123 SAMPLE STREET MANILA"


def test_lto_ocr_typos_never_turn_field_labels_into_client_values():
    from ocr_identity import OcrLine, parse_identity_lines

    text = [
        "REPUBLIC OF THE PHILIPPINES", "LAND TRANSPORTATION OFFICE",
        "DRIVER'S LICENSE", "Laot Name.", "Firat Name.", "Middle Name",
        "SAMPLE", "ALEX", "ERIC", "Nationality", "Sex", "Date of Birth",
        "Weight (kg)", "Height (m)", "CHE", "M", "1976/08/13", "80", "1.80",
        "Address", "123 SAMPLE ROAD CEBU", "License No.", "Expiration Date",
        "Agency Code", "G06-20-007605", "2035/08/13", "G06", "Slood Type",
    ]
    result = parse_identity_lines([OcrLine(value, 0.96, "front") for value in text])

    assert result["fields"]["last_name"] == "Sample"
    assert result["fields"]["first_name"] == "Alex Eric"
    assert result["fields"]["id_number"] == "G06-20-007605"
    assert result["fields"]["id_expiry_date"] == "2035-08-13"
    assert result["fields"]["date_of_birth"] == "1976-08-13"
    for value in result["fields"].values():
        assert value not in {"Last Name", "First Name", "Middle Name", "Slood Type"}


def test_official_lto_combined_name_band_is_split_at_the_comma():
    from ocr_identity import OcrLine, parse_identity_lines

    result = parse_identity_lines([
        OcrLine("LAND TRANSPORTATION OFFICE", 0.98, "front"),
        OcrLine("DRIVER'S LICENSE", 0.98, "front"),
        OcrLine("Last Name, First Name, Middle Name", 0.96, "front"),
        OcrLine("SAMPLE, ALEX ERIC", 0.97, "front"),
        OcrLine("Nationality Sex Date of Birth Weight (kg) Height (m)", 0.96, "front"),
        OcrLine("PHL M 1990/05/17 70 1.75", 0.96, "front"),
        OcrLine("Address", 0.96, "front"),
        OcrLine("123 SAMPLE ROAD MANILA", 0.96, "front"),
        OcrLine("License No. Expiration Date Agency Code", 0.96, "front"),
        OcrLine("N01-23-456789 2035/05/17 NCR", 0.96, "front"),
    ])

    assert result["fields"]["last_name"] == "Sample"
    assert result["fields"]["first_name"] == "Alex Eric"
    assert result["fields"]["date_of_birth"] == "1990-05-17"
    assert result["fields"]["id_expiry_date"] == "2035-05-17"


def test_acr_i_card_and_swiss_documents_are_classified_locally():
    from ocr_identity import OcrLine, parse_identity_lines

    acr = parse_identity_lines([
        OcrLine("BUREAU OF IMMIGRATION", 0.98, "front"),
        OcrLine("ALIEN CERTIFICATE OF REGISTRATION ACR I-CARD", 0.98, "front"),
        OcrLine("SURNAME: SAMPLE", 0.98, "front"),
        OcrLine("GIVEN NAME: ALEX", 0.98, "front"),
        OcrLine("ACR NUMBER: A123456789", 0.98, "front"),
        OcrLine("NATIONALITY: SWISS", 0.98, "front"),
    ])
    assert acr["document_type"] == "Philippine ACR I-Card"
    assert acr["fields"]["id_number"] == "A123456789"

    acr_variable_layout = parse_identity_lines([
        OcrLine("BUREAU OF IMMIGRATlON", 0.94, "front"),
        OcrLine("A.C.R. I-CARD", 0.96, "front"),
        OcrLine("NAME: SAMPLE, ALEX MARIE", 0.97, "front"),
        OcrLine("SSRN: B987654321", 0.97, "front"),
        OcrLine("CITIZENSHIP: CHE", 0.96, "front"),
        OcrLine("SEX: M", 0.96, "front"),
        OcrLine("DATE OF BIRTH: 17 MAY 1990", 0.96, "front"),
        OcrLine("VALID UNTIL: 17 MAY 2030", 0.96, "back"),
        OcrLine("ADDRESS: 123 SAMPLE ROAD CEBU", 0.95, "back"),
    ])
    assert acr_variable_layout["document_type"] == "Philippine ACR I-Card"
    assert acr_variable_layout["fields"]["last_name"] == "Sample"
    assert acr_variable_layout["fields"]["first_name"] == "Alex Marie"
    assert acr_variable_layout["fields"]["id_number"] == "B987654321"
    assert acr_variable_layout["fields"]["nationality"] == "Switzerland"
    assert acr_variable_layout["fields"]["date_of_birth"] == "1990-05-17"
    assert acr_variable_layout["fields"]["id_expiry_date"] == "2030-05-17"

    licence = parse_identity_lines([
        OcrLine("CONFEDERATION SUISSE", 0.98, "front"),
        OcrLine("PERMIS DE CONDUIRE", 0.98, "front"),
        OcrLine("1. MUSTER", 0.98, "front"),
        OcrLine("2. ANNA MARIA", 0.98, "front"),
        OcrLine("3. 17.05.1990 ZURICH", 0.98, "front"),
        OcrLine("4b. 31.12.2030", 0.98, "front"),
        OcrLine("5. ABC123456", 0.98, "front"),
    ])
    assert licence["document_type"] == "Swiss Driving Licence"
    assert licence["fields"]["first_name"] == "Anna Maria"
    assert licence["fields"]["last_name"] == "Muster"
    assert licence["fields"]["date_of_birth"] == "1990-05-17"
    assert licence["fields"]["id_expiry_date"] == "2030-12-31"
    assert licence["fields"]["id_number"] == "ABC123456"

    residence = parse_identity_lines([
        OcrLine("CONFEDERATION SUISSE", 0.98, "front"),
        OcrLine("TITRE DE SEJOUR", 0.98, "front"),
        OcrLine("SURNAME: SAMPLE", 0.98, "front"),
        OcrLine("GIVEN NAME: ALEX", 0.98, "front"),
        OcrLine("DOCUMENT NUMBER: CH123456", 0.98, "front"),
    ])
    assert residence["document_type"] == "Swiss Residence Permit"
    assert "nationality" not in residence["fields"]


def test_unknown_multilingual_document_uses_generic_spatial_field_fallback():
    from ocr_identity import OcrLine, parse_identity_lines

    def box(x1, y1, x2, y2):
        return ((x1, y1), (x2, y1), (x2, y2), (x1, y2))

    result = parse_identity_lines([
        OcrLine("Document officiel", 0.96, "front", box(10, 0, 180, 20)),
        OcrLine("Prénom", 0.96, "front", box(10, 40, 100, 60)),
        OcrLine("ALICE MARIE", 0.95, "front", box(180, 40, 330, 60)),
        OcrLine("Nom", 0.96, "front", box(10, 75, 100, 95)),
        OcrLine("EXEMPLE", 0.95, "front", box(180, 75, 300, 95)),
        OcrLine("Numéro du document", 0.96, "front", box(10, 110, 170, 130)),
        OcrLine("ZX-123456", 0.95, "front", box(190, 110, 320, 130)),
        OcrLine("Date de naissance", 0.96, "front", box(10, 145, 170, 165)),
        OcrLine("17.05.1990", 0.95, "front", box(190, 145, 300, 165)),
        OcrLine("Nationalité", 0.96, "front", box(10, 180, 120, 200)),
        OcrLine("CHE", 0.95, "front", box(190, 180, 240, 200)),
    ])

    assert result["document_type"] == "Identity document"
    assert result["fields"]["first_name"] == "Alice Marie"
    assert result["fields"]["last_name"] == "Exemple"
    assert result["fields"]["id_number"] == "ZX-123456"
    assert result["fields"]["date_of_birth"] == "1990-05-17"
    assert result["fields"]["nationality"] == "Switzerland"


def test_camera_quality_gate_requires_a_clear_document_contour():
    import cv2
    import numpy as np
    from api import _document_frame_quality

    image = np.full((720, 1280, 3), 85, dtype=np.uint8)
    cv2.rectangle(image, (220, 155), (1060, 685), (245, 245, 245), -1)
    for y in range(230, 620, 42):
        cv2.line(image, (300, y), (950, y), (15, 15, 15), 4)
    clear, quad = _document_frame_quality(image)
    blurred, _ = _document_frame_quality(cv2.GaussianBlur(image, (51, 51), 0))

    assert quad is not None
    assert clear["ready"] is True
    assert clear["score"] > blurred["score"]
    assert blurred["ready"] is False


def test_camera_quality_gate_accepts_a_rounded_low_contrast_alien_card():
    import cv2
    import numpy as np
    from api import _document_frame_quality
    from ocr_identity import process_captured_document_array

    image = np.full((720, 1280, 3), 92, dtype=np.uint8)
    card = np.full((430, 700, 3), 176, dtype=np.uint8)
    for y in range(100, 360, 45):
        cv2.line(card, (240, y), (620, y), (80, 80, 80), 3)
    cv2.circle(card, (135, 205), 75, (118, 118, 118), -1)
    rounded_mask = np.zeros((430, 700), dtype=np.uint8)
    radius = 34
    cv2.rectangle(rounded_mask, (radius, 0), (700 - radius, 430), 255, -1)
    cv2.rectangle(rounded_mask, (0, radius), (700, 430 - radius), 255, -1)
    for center in ((radius, radius), (700 - radius, radius), (radius, 430 - radius), (700 - radius, 430 - radius)):
        cv2.circle(rounded_mask, center, radius, 255, -1)
    rounded = image.copy()
    region = rounded[150:580, 290:990]
    region[rounded_mask > 0] = card[rounded_mask > 0]

    quality, quad = _document_frame_quality(rounded)
    processed, cropped = process_captured_document_array(rounded, quad)

    assert quad is not None
    assert quality["ready"] is True
    assert quality["area_ratio"] >= 0.30
    assert cropped is True
    assert max(processed.shape[:2]) <= max(rounded.shape[:2])


def test_camera_guides_distinguish_portrait_pages_from_landscape_cards():
    from api import _camera_guide_rectangle

    card = _camera_guide_rectangle(1920, 1080, portrait=False)
    page = _camera_guide_rectangle(1920, 1080, portrait=True)
    passport = _camera_guide_rectangle(1920, 1080, identity=True)

    assert card[2] > card[3]
    assert page[3] > page[2]
    assert passport[2] > passport[3]
    assert 1.42 <= passport[2] / passport[3] <= 1.52
    assert page[0] >= 0 and page[1] >= 0
    assert page[0] + page[2] <= 1920
    assert page[1] + page[3] <= 1080


def test_camera_quality_gate_accepts_a_passport_biometric_page():
    import cv2
    import numpy as np
    from api import _document_frame_quality

    image = np.full((720, 1280, 3), 82, dtype=np.uint8)
    cv2.rectangle(image, (250, 105), (1030, 655), (242, 242, 242), -1)
    cv2.rectangle(image, (250, 105), (1030, 655), (20, 20, 20), 5)
    cv2.rectangle(image, (300, 175), (500, 440), (135, 135, 135), -1)
    for y in range(180, 440, 42):
        cv2.line(image, (560, y), (955, y), (35, 35, 35), 3)
    cv2.putText(image, "P<PHLTEST<<PASSPORT<<<<<<<<<<<<<<<<", (300, 535), cv2.FONT_HERSHEY_SIMPLEX, 0.65, (15, 15, 15), 2)
    cv2.putText(image, "P123456789PHL9001011M3001019<<<<", (300, 585), cv2.FONT_HERSHEY_SIMPLEX, 0.65, (15, 15, 15), 2)

    quality, quad = _document_frame_quality(image)

    assert quality["ready"] is True
    assert quad is not None
    assert 0.35 <= quality["area_ratio"] <= 0.60


def test_portrait_document_detection_rejects_a_larger_landscape_distractor():
    import cv2
    import numpy as np
    from api import _document_frame_quality
    from ocr_identity import process_captured_document_array

    image = np.full((720, 1280, 3), 88, dtype=np.uint8)
    cv2.rectangle(image, (45, 70), (1235, 655), (145, 145, 145), 5)
    cv2.rectangle(image, (410, 50), (870, 670), (238, 238, 238), -1)
    cv2.rectangle(image, (410, 50), (870, 670), (28, 28, 28), 5)
    for y in range(130, 620, 38):
        cv2.line(image, (455, y), (825, y), (45, 45, 45), 3)

    quality, quad = _document_frame_quality(image, preferred_orientation="portrait")
    processed, cropped = process_captured_document_array(image, quad)

    assert quality["ready"] is True
    assert quad is not None
    assert cropped is True
    assert processed.shape[0] > processed.shape[1]


def test_camera_quality_guidance_explains_distance_orientation_and_position():
    import cv2
    import numpy as np
    from api import _document_frame_quality

    too_close = np.full((720, 1280, 3), 70, dtype=np.uint8)
    cv2.rectangle(too_close, (8, 8), (1272, 712), (240, 240, 240), -1)
    cv2.rectangle(too_close, (8, 8), (1272, 712), (15, 15, 15), 6)
    for y in range(80, 680, 48):
        cv2.line(too_close, (100, y), (1150, y), (35, 35, 35), 3)
    too_close_quality, _ = _document_frame_quality(too_close)

    landscape = np.full((720, 1280, 3), 75, dtype=np.uint8)
    cv2.rectangle(landscape, (230, 175), (1050, 655), (240, 240, 240), -1)
    cv2.rectangle(landscape, (230, 175), (1050, 655), (20, 20, 20), 5)
    landscape_quality, _ = _document_frame_quality(landscape, preferred_orientation="portrait")

    off_center = np.full((720, 1280, 3), 75, dtype=np.uint8)
    cv2.rectangle(off_center, (10, 10), (650, 410), (240, 240, 240), -1)
    cv2.rectangle(off_center, (10, 10), (650, 410), (20, 20, 20), 5)
    off_center_quality, _ = _document_frame_quality(off_center)

    assert "farther" in too_close_quality["reason"].lower()
    assert "upright" in landscape_quality["reason"].lower()
    assert "center" in off_center_quality["reason"].lower()


def test_camera_preview_uses_only_a_fixed_red_then_green_guide():
    source = Path("api.py").read_text(encoding="utf-8")

    assert "cv2.polylines" not in source
    assert 'stable_ready_frames >= 7' in source
    assert 'stable_ready_frames >= 15' in source
    assert "Keep every edge inside the fixed frame" in source


def test_document_enhancement_remains_gentle_on_a_clear_scan():
    import numpy as np
    from ocr_identity import _enhance_document

    horizontal = np.linspace(70, 210, 900, dtype=np.uint8)
    neutral = np.tile(horizontal, (560, 1))
    image = np.stack((neutral, neutral, neutral), axis=2)

    enhanced = _enhance_document(image)
    mean_change = float(np.mean(np.abs(enhanced.astype(np.int16) - image.astype(np.int16))))

    assert enhanced.shape == image.shape
    assert mean_change < 18


def test_camera_preprocessed_document_skips_duplicate_crop_and_enhancement(monkeypatch):
    import cv2
    import numpy as np
    import ocr_identity

    image = np.full((600, 950, 3), 170, dtype=np.uint8)
    ok, encoded = cv2.imencode(".png", image)
    assert ok
    data_url = "data:image/png;capture-processed;base64," + base64.b64encode(encoded).decode("ascii")
    monkeypatch.setattr(
        ocr_identity,
        "_detect_and_crop_document",
        lambda _image: pytest.fail("Preprocessed camera image must not be cropped twice"),
    )
    monkeypatch.setattr(
        ocr_identity,
        "_enhance_document",
        lambda _image: pytest.fail("Preprocessed camera image must not be enhanced twice"),
    )

    _, normalized, processing = ocr_identity.normalize_identity_image(data_url)

    assert max(normalized.shape[:2]) == 1600
    assert processing["camera_preprocessed"] is True
    assert processing["upscaled_for_ocr"] is True


def test_camera_identity_keeps_native_pixels_for_storage_while_ocr_uses_working_copy(monkeypatch):
    import cv2
    import numpy as np
    from PIL import Image
    import ocr_identity

    image = np.full((500, 800, 3), 165, dtype=np.uint8)
    ok, encoded = cv2.imencode(".png", image)
    assert ok
    data_url = "data:image/png;capture-processed;base64," + base64.b64encode(encoded).decode("ascii")
    monkeypatch.setattr(
        ocr_identity,
        "_orient_with_ocr",
        lambda working, _side: (working, [], 0),
    )
    monkeypatch.setattr(
        ocr_identity,
        "_detect_document_side",
        lambda _lines, _image: ("unknown", 0.0),
    )
    encoded_shapes = []
    encode_png = ocr_identity._encode_png
    monkeypatch.setattr(
        ocr_identity,
        "_encode_png",
        lambda array: encoded_shapes.append(array.shape[:2]) or encode_png(array),
    )

    result = ocr_identity.recognize_side(data_url, "front")

    with Image.open(io.BytesIO(base64.b64decode(result["normalized"].split(",", 1)[1]))) as stored:
        assert stored.size == (800, 500)
    assert result["processing"]["processed_width"] == 1600
    assert result["processing"]["stored_width"] == 800
    assert encoded_shapes == [(500, 800)]


def test_passport_mrz_uses_check_digits_before_prefilling():
    from ocr_identity import OcrLine, parse_identity_lines

    result = parse_identity_lines([
        OcrLine("P<UTOERIKSSON<<ANNA<MARIA<<<<<<<<<<<<<<<<<<<", 0.99, "front"),
        OcrLine("L898902C36UTO7408122F1204159ZE184226B<<<<<10", 0.99, "front"),
    ])

    assert result["document_type"] == "Passport"
    assert result["fields"]["first_name"] == "Anna Maria"
    assert result["fields"]["last_name"] == "Eriksson"
    assert result["fields"]["id_number"] == "L898902C3"
    assert result["fields"]["date_of_birth"] == "1974-08-12"
    assert result["fields"]["id_expiry_date"] == "2012-04-15"
    assert result["fields"]["gender"] == "female"


def test_passport_mrz_does_not_prefill_a_field_with_failed_check_digit():
    from ocr_identity import OcrLine, parse_identity_lines

    result = parse_identity_lines([
        OcrLine("P<UTOERIKSSON<<ANNA<MARIA<<<<<<<<<<<<<<<<<<<", 0.99, "front"),
        OcrLine("M898902C36UTO7408122F1204159ZE184226B<<<<<10", 0.99, "front"),
    ])

    assert result["fields"]["date_of_birth"] == "1974-08-12"
    assert result["fields"]["id_expiry_date"] == "2012-04-15"
    assert "id_number" not in result["fields"]
    assert any("document number check failed" in warning for warning in result["warnings"])


def test_ambiguous_international_numeric_date_is_not_guessed():
    from ocr_identity import OcrLine, parse_identity_lines

    result = parse_identity_lines([
        OcrLine("IDENTITY CARD", 0.98, "front"),
        OcrLine("SURNAME: SAMPLE", 0.98, "front"),
        OcrLine("GIVEN NAME: TEST", 0.98, "front"),
        OcrLine("ID NUMBER: TEST-123", 0.98, "front"),
        OcrLine("DATE OF BIRTH: 04/05/1990", 0.98, "front"),
    ])

    assert "date_of_birth" not in result["fields"]
    assert any("ambiguous" in warning for warning in result["warnings"])


def test_identity_front_back_detection_reorders_reversed_inputs(monkeypatch):
    import ocr_identity

    release_calls = []
    results = {
        "front": {
            "lines": [ocr_identity.OcrLine("PERMANENT ADDRESS: SAMPLE CITY", 0.98, "front")],
            "normalized": "processed-back",
            "processing": {"cropped": True, "enhanced": True, "rotation_degrees": 90},
            "detected_side": "back",
            "side_confidence": 0.9,
        },
        "back": {
            "lines": [
                ocr_identity.OcrLine("SURNAME: SAMPLE", 0.98, "back"),
                ocr_identity.OcrLine("GIVEN NAME: TEST", 0.98, "back"),
                ocr_identity.OcrLine("ID NUMBER: TEST-123", 0.98, "back"),
            ],
            "normalized": "processed-front",
            "processing": {"cropped": False, "enhanced": True, "rotation_degrees": 180},
            "detected_side": "front",
            "side_confidence": 0.95,
        },
    }
    monkeypatch.setattr(
        ocr_identity,
        "recognize_side",
        lambda _data, side: results[side],
    )
    monkeypatch.setattr(
        ocr_identity,
        "release_ocr_engine",
        lambda: release_calls.append(True),
    )

    scanned = ocr_identity.scan_identity_images("back-input", "front-input")

    assert scanned["side_detection"]["swapped"] is True
    assert scanned["normalized_images"] == {
        "front": "processed-front",
        "back": "processed-back",
    }
    assert scanned["image_processing"]["front"]["rotation_degrees"] == 180
    assert scanned["image_processing"]["back"]["rotation_degrees"] == 90
    assert "corrected automatically" in scanned["warnings"][0]
    assert release_calls == []


def test_single_detected_back_is_not_silently_saved_as_front(monkeypatch):
    import ocr_identity

    monkeypatch.setattr(ocr_identity, "recognize_side", lambda _data, _side: {
        "lines": [ocr_identity.OcrLine("PERMANENT ADDRESS: SAMPLE CITY", 0.98, "front")],
        "normalized": "processed-back",
        "processing": {"cropped": True, "enhanced": True, "rotation_degrees": 0},
        "detected_side": "back",
        "side_confidence": 0.9,
    })

    scanned = ocr_identity.scan_identity_images("back-only")

    assert scanned["normalized_images"] == {"back": "processed-back"}
    assert scanned["side_detection"]["single_reassigned"] is True
    assert "relabeled as Back" in scanned["warnings"][0]


def test_qr_code_alone_does_not_classify_an_identity_image_as_back(monkeypatch):
    import cv2
    import numpy as np
    from ocr_identity import _detect_document_side

    class FakeQrDetector:
        def detect(self, _image):
            return True, np.zeros((1, 4, 2), dtype=np.float32)

    monkeypatch.setattr(cv2, "QRCodeDetector", FakeQrDetector)

    detected, confidence = _detect_document_side(
        [],
        np.zeros((500, 800, 3), dtype=np.uint8),
    )

    assert detected == "unknown"
    assert confidence == 0.0


def test_unreadable_portrait_image_is_not_rotated_arbitrarily(monkeypatch):
    from types import SimpleNamespace
    import numpy as np
    import ocr_identity

    monkeypatch.setattr(
        ocr_identity,
        "_ocr_result",
        lambda _image, **_options: SimpleNamespace(txts=(), scores=(), boxes=None),
    )
    portrait = np.full((600, 400, 3), 255, dtype=np.uint8)

    oriented, lines, degrees = ocr_identity._orient_with_ocr(portrait, "front")

    assert oriented.shape == portrait.shape
    assert lines == []
    assert degrees == 0


def test_landscape_identity_with_strong_ocr_skips_extra_orientation_passes(monkeypatch):
    from types import SimpleNamespace
    import numpy as np
    import ocr_identity

    calls = []

    def fake_ocr(image, *, use_cls=True):
        calls.append((image.shape[:2], use_cls))
        return SimpleNamespace(
            txts=(
                "REPUBLIC OF THE PHILIPPINES", "DRIVER'S LICENSE",
                "LAST NAME", "FIRST NAME", "NATIONALITY", "DATE OF BIRTH",
                "ADDRESS", "LICENSE NO", "EXPIRATION DATE",
            ),
            scores=(0.99,) * 9,
            boxes=None,
        )

    monkeypatch.setattr(ocr_identity, "_ocr_result", fake_ocr)
    landscape = np.full((1000, 1600, 3), 255, dtype=np.uint8)

    oriented, lines, degrees = ocr_identity._orient_with_ocr(landscape, "front")

    assert oriented.shape == landscape.shape
    assert degrees == 0
    assert len(lines) == 9
    assert calls == [((562, 900), False), ((1000, 1600), True)]


def test_upside_down_identity_is_rotated_before_the_final_ocr_pass(monkeypatch):
    from types import SimpleNamespace
    import numpy as np
    import ocr_identity

    upright = np.zeros((1000, 1600, 3), dtype=np.uint8)
    upright[:120] = 255
    upside_down = np.rot90(upright, 2).copy()
    calls = []

    def fake_ocr(image, *, use_cls=True):
        visually_upright = float(image[: max(1, image.shape[0] // 8)].mean()) > float(
            image[-max(1, image.shape[0] // 8):].mean()
        )
        calls.append((image.shape[:2], use_cls, visually_upright))
        if visually_upright or use_cls:
            texts = (
                "REPUBLIC", "IDENTIFICATION CARD", "SURNAME", "GIVEN NAME",
                "DATE OF BIRTH", "NATIONALITY", "ID NUMBER",
            )
            return SimpleNamespace(txts=texts, scores=(0.99,) * len(texts), boxes=None)
        return SimpleNamespace(txts=(), scores=(), boxes=None)

    monkeypatch.setattr(ocr_identity, "_ocr_result", fake_ocr)

    oriented, lines, degrees = ocr_identity._orient_with_ocr(upside_down, "front")

    assert degrees == 180
    assert np.array_equal(oriented, upright)
    assert len(lines) == 7
    assert all(use_cls is False for _, use_cls, _ in calls[:-1])
    assert calls[-1] == ((1000, 1600), True, True)


def test_identity_image_is_cropped_and_enhanced_without_changing_source(tmp_path):
    from PIL import Image, ImageDraw
    from ocr_identity import normalize_identity_image

    source_path = tmp_path / "identity-on-desk.png"
    canvas = Image.new("RGB", (1400, 900), "#30343b")
    draw = ImageDraw.Draw(canvas)
    draw.rectangle((180, 150, 1220, 750), fill="white", outline="black", width=8)
    draw.text((260, 250), "IDENTIFICATION CARD", fill="black")
    draw.text((260, 330), "SURNAME: SAMPLE", fill="black")
    draw.text((260, 410), "ID NUMBER: TEST-123", fill="black")
    canvas.save(source_path)
    original_bytes = source_path.read_bytes()
    image_data = "data:image/png;base64," + base64.b64encode(original_bytes).decode("ascii")

    normalized_png, normalized_array, processing = normalize_identity_image(image_data)

    assert source_path.read_bytes() == original_bytes
    assert processing["cropped"] is True
    assert processing["enhanced"] is True
    assert processing["upscaled_for_ocr"] is True
    assert max(normalized_array.shape[:2]) == 1600
    assert normalized_png.startswith(b"\x89PNG\r\n\x1a\n")


def test_named_identity_sides_remain_attached_to_client(tmp_path, monkeypatch):
    from PIL import Image

    api_obj, _, database, _ = fresh_api(tmp_path, monkeypatch)
    client_id = make_client(api_obj)
    one_pixel_png = (
        "data:image/png;base64,"
        "iVBORw0KGgoAAAANSUhEUgAAAAEAAAABCAQAAAC1HAwCAAAAC0lEQVR42mNk+A8AAQUBAScY42YAAAAASUVORK5CYII="
    )

    portrait_buffer = io.BytesIO()
    Image.new("RGB", (256, 320), "#c8a080").save(portrait_buffer, format="PNG")
    portrait = "data:image/png;base64," + base64.b64encode(
        portrait_buffer.getvalue()
    ).decode("ascii")

    saved = api_obj.save_identity_documents(client_id, [
        {"side": "front", "data": one_pixel_png},
        {"side": "back", "data": one_pixel_png},
    ], "Philippine National ID", portrait)

    assert saved == {
        "success": True,
        "count": 2,
        "document_name": "Philippine National ID",
        "profile_photo_created": True,
        "profile_photo_updated": False,
    }
    client = api_obj.get_client(client_id)
    assert client["id_photo_path"]
    assert os.path.isfile(client["id_photo_path"])
    assert client["photo_path"]
    assert os.path.isfile(client["photo_path"])
    descriptions = {document["description"] for document in client["documents"]}
    assert descriptions == {
        "Philippine National ID — Front",
        "Philippine National ID — Back",
    }
    conn = database.get_connection()
    audit = conn.execute(
        "SELECT details FROM audit_events WHERE event_type = 'identity_documents_attached'"
    ).fetchone()
    conn.close()
    audit_details = json.loads(audit[0])
    assert audit_details["sides"] == ["back", "front"]
    assert audit_details["profile_photo_created"] is True

    original_profile_path = client["photo_path"]
    second = api_obj.save_identity_documents(
        client_id,
        [{"side": "front", "data": one_pixel_png}],
        "Second identity",
        portrait,
    )
    assert second["profile_photo_created"] is False
    assert second["profile_photo_updated"] is True
    refreshed_profile_path = api_obj.get_client(client_id)["photo_path"]
    assert refreshed_profile_path != original_profile_path
    assert os.path.isfile(refreshed_profile_path)

    manual_photo = "data:image/png;base64," + base64.b64encode(
        portrait_buffer.getvalue()
    ).decode("ascii")
    manual_profile_path = api_obj.save_photo(client_id, manual_photo, "photo")
    assert os.path.isfile(manual_profile_path)
    assert api_obj.get_client(client_id)["photo_path"] == manual_profile_path
    third = api_obj.save_identity_documents(
        client_id,
        [{"side": "front", "data": one_pixel_png}],
        "Third identity",
        portrait,
    )
    assert third["profile_photo_created"] is False
    assert third["profile_photo_updated"] is False
    assert api_obj.get_client(client_id)["photo_path"] == manual_profile_path


def test_native_profile_retake_detects_and_crops_face_before_saving(tmp_path, monkeypatch):
    api_obj, api_module, _, _ = fresh_api(tmp_path, monkeypatch)
    client_id = make_client(api_obj)
    saved = {}

    monkeypatch.setattr(
        api_obj,
        "_capture_camera_image",
        lambda _title, document_mode=False, portrait_guide=False: {"success": True, "data": "raw-camera-frame"},
    )
    monkeypatch.setattr(
        api_module,
        "extract_identity_portrait",
        lambda data: "cropped-profile" if data == "raw-camera-frame" else "",
    )
    monkeypatch.setattr(
        api_obj,
        "save_photo",
        lambda received_client, data, photo_type: saved.update({
            "client_id": received_client,
            "data": data,
            "photo_type": photo_type,
        }),
    )

    result = api_obj.capture_photo_native(client_id, "photo", "Profile Photo")

    assert result["success"] is True
    assert "centered" in result["message"]
    assert saved == {
        "client_id": client_id,
        "data": "cropped-profile",
        "photo_type": "photo",
    }


def test_native_profile_retake_rejects_capture_without_reliable_face(tmp_path, monkeypatch):
    api_obj, api_module, _, _ = fresh_api(tmp_path, monkeypatch)
    client_id = make_client(api_obj)
    saved = []

    monkeypatch.setattr(
        api_obj,
        "_capture_camera_image",
        lambda _title, document_mode=False, portrait_guide=False: {"success": True, "data": "raw-camera-frame"},
    )
    monkeypatch.setattr(api_module, "extract_identity_portrait", lambda _data: "")
    monkeypatch.setattr(api_obj, "save_photo", lambda *_args: saved.append(True))

    result = api_obj.capture_photo_native(client_id, "photo", "Profile Photo")

    assert result["success"] is False
    assert "No clear face" in result["error"]
    assert saved == []


def test_native_id_photo_capture_keeps_original_frame(tmp_path, monkeypatch):
    api_obj, api_module, _, _ = fresh_api(tmp_path, monkeypatch)
    client_id = make_client(api_obj)
    saved = {}

    monkeypatch.setattr(
        api_obj,
        "_capture_camera_image",
        lambda _title, document_mode=False, portrait_guide=False: {
            "success": True,
            "data": "processed-id-frame" if document_mode else "raw-id-frame",
        },
    )
    monkeypatch.setattr(
        api_module,
        "extract_identity_portrait",
        lambda _data: pytest.fail("ID capture must not use profile face cropping"),
    )
    monkeypatch.setattr(
        api_obj,
        "save_photo",
        lambda _client, data, photo_type: saved.update({"data": data, "photo_type": photo_type}),
    )

    result = api_obj.capture_photo_native(client_id, "id", "ID Photo")

    assert result["success"] is True
    assert saved == {"data": "processed-id-frame", "photo_type": "id"}


def test_general_document_camera_uses_shared_document_mode(tmp_path, monkeypatch):
    api_obj, _, _, _ = fresh_api(tmp_path, monkeypatch)
    calls = []
    monkeypatch.setattr(
        api_obj,
        "_capture_camera_image",
        lambda title, document_mode=False, portrait_guide=False: calls.append(
            (title, document_mode, portrait_guide)
        ) or {
            "success": True,
            "data": "processed-document",
        },
    )

    result = api_obj.capture_document_native("Client supporting document")

    assert result["success"] is True
    assert calls == [("Client supporting document", True, True)]


def test_physical_scanner_names_saves_and_analyzes_client_document(tmp_path, monkeypatch):
    from types import SimpleNamespace
    from PIL import Image

    api_obj, api_module, _, _ = fresh_api(tmp_path, monkeypatch)
    # These fixtures emulate the macOS helper protocol on every CI runner.
    monkeypatch.setattr(api_module, "sys", SimpleNamespace(platform="darwin", executable="python"))
    client_id = make_client(api_obj, "Ana", "Diaz")
    analysis_calls = []

    def fake_scanner_run(command, **_kwargs):
        result_path, scan_directory = command[-2:]
        scan_path = os.path.join(scan_directory, "scanner-page.png")
        Image.new("RGB", (1200, 1600), "white").save(scan_path, "PNG", dpi=(300, 300))
        Path(result_path).write_text(
            json.dumps({"success": True, "files": [scan_path]}), encoding="utf-8"
        )
        return SimpleNamespace(returncode=0, stderr="")

    monkeypatch.setattr(api_module.subprocess, "run", fake_scanner_run)
    # The fake mimics the macOS helper contract (result_path, scan_directory).
    monkeypatch.setattr(api_module.sys, "platform", "darwin")
    monkeypatch.setattr(
        api_obj,
        "analyze_all_client_documents",
        lambda requested_client_id: analysis_calls.append(requested_client_id)
        or {"success": True, "issues": []},
    )

    result = api_obj.scan_client_document_native(client_id)
    documents = api_obj.get_client(client_id)["documents"]

    assert result["success"] is True
    assert result["count"] == 1
    assert result["documents"] == ["Scanned document - Ana Diaz.png"]
    assert analysis_calls == [client_id]
    assert documents[0]["description"] == "Scanned document - Ana Diaz.png"
    assert documents[0]["file_type"] == "other"
    assert os.path.isfile(documents[0]["file_path"])


def test_physical_scanner_returns_passport_page_to_identity_ocr(tmp_path, monkeypatch):
    from types import SimpleNamespace
    from PIL import Image

    api_obj, api_module, _, _ = fresh_api(tmp_path, monkeypatch)
    # These fixtures emulate the macOS helper protocol on every CI runner.
    monkeypatch.setattr(api_module, "sys", SimpleNamespace(platform="darwin", executable="python"))

    def fake_scanner_run(command, **_kwargs):
        result_path, scan_directory = command[-2:]
        scan_path = os.path.join(scan_directory, "passport-biometric-page.tiff")
        Image.new("RGB", (1800, 1200), "white").save(scan_path, "TIFF", dpi=(300, 300))
        Path(result_path).write_text(
            json.dumps({"success": True, "files": [scan_path]}), encoding="utf-8"
        )
        return SimpleNamespace(returncode=0, stderr="")

    monkeypatch.setattr(api_module.subprocess, "run", fake_scanner_run)
    # The fake mimics the macOS helper contract (result_path, scan_directory).
    monkeypatch.setattr(api_module.sys, "platform", "darwin")

    result = api_obj.scan_identity_side_physical("front")

    assert result["success"] is True
    assert result["side"] == "front"
    assert result["name"] == "scanner-front.png"
    assert result["data"].startswith("data:image/jpeg;base64,")
    with Image.open(io.BytesIO(base64.b64decode(result["data"].split(",", 1)[1]))) as image:
        assert image.size == (1800, 1200)
        assert image.info.get("dpi", (0, 0))[0] >= 299


def test_identity_portrait_crop_is_profile_shaped_and_bounded():
    import numpy as np
    from ocr_identity import _crop_identity_portrait

    image = np.zeros((600, 1000, 3), dtype=np.uint8)
    image[80:230, 40:160] = (12, 200, 34)
    crop = _crop_identity_portrait(image, (40, 80, 120, 150))

    assert crop is not None
    assert crop.shape[0] > crop.shape[1]
    assert abs((crop.shape[0] / crop.shape[1]) - 1.25) < 0.02
    assert crop.shape[0] <= image.shape[0]
    assert crop.shape[1] <= image.shape[1]
    center_x = crop.shape[1] // 2
    assert np.all(crop[0, center_x] == 0)
    assert np.any(np.all(crop[:, center_x] == (12, 200, 34), axis=1))


def test_lto_portrait_fallback_search_region_keeps_generous_head_margin():
    import numpy as np
    from ocr_identity import _crop_lto_portrait_search_region

    image = np.zeros((1000, 1600, 3), dtype=np.uint8)
    image[240:840, 64:544] = (12, 34, 56)

    crop = _crop_lto_portrait_search_region(image)

    assert crop is not None
    assert crop.shape == (600, 480, 3)
    assert np.all(crop == (12, 34, 56))


def test_identity_portrait_extraction_returns_normalized_profile_image(monkeypatch):
    import cv2
    import numpy as np
    from PIL import Image
    from ocr_identity import extract_identity_portrait

    face = np.array([[
        80, 60, 100, 120,
        110, 100, 150, 100, 130, 125, 112, 150, 148, 150,
        0.94,
    ]], dtype=np.float32)

    class FakeDetector:
        def detect(self, _image):
            return 1, face

    class FakeFaceDetectorYN:
        @staticmethod
        def create(*_args, **_kwargs):
            return FakeDetector()

    monkeypatch.setattr(cv2, "FaceDetectorYN", FakeFaceDetectorYN)
    source = io.BytesIO()
    Image.new("RGB", (640, 400), "#d0d0d0").save(source, format="PNG")
    data_url = "data:image/png;base64," + base64.b64encode(source.getvalue()).decode("ascii")

    portrait = extract_identity_portrait(data_url)

    assert portrait.startswith("data:image/png;base64,")
    with Image.open(io.BytesIO(base64.b64decode(portrait.split(",", 1)[1]))) as result:
        assert result.size == (512, 640)


def test_lto_portrait_uses_detected_face_instead_of_a_fixed_output_zone(monkeypatch):
    import numpy as np
    from PIL import Image
    import ocr_identity

    monkeypatch.setattr(
        ocr_identity,
        "_detect_yunet_faces",
        lambda _image: [(180, 120, 120, 150, 0.96)],
    )
    monkeypatch.setattr(
        ocr_identity,
        "_crop_lto_portrait_search_region",
        lambda _image: pytest.fail("LTO fixed zone must only be a detection fallback"),
    )
    source = io.BytesIO()
    Image.fromarray(np.full((600, 1000, 3), 180, dtype=np.uint8)).save(source, format="PNG")
    data_url = "data:image/png;base64," + base64.b64encode(source.getvalue()).decode("ascii")

    portrait = ocr_identity.extract_identity_portrait(
        data_url,
        "Philippine Driver's License",
    )

    assert portrait.startswith("data:image/png;base64,")


def test_official_yunet_model_asset_is_packaged_with_expected_hash():
    project_root = Path(__file__).resolve().parents[1]
    model = project_root / "models" / "face_detection_yunet_2026may.onnx"
    license_file = project_root / "models" / "YUNET_LICENSE.txt"

    assert model.stat().st_size == 229_738
    assert hashlib.sha256(model.read_bytes()).hexdigest() == (
        "ebafce4e3c118d6554634be5c27ab333b4c047a9a8c3faf1d7cf93101c22f0f0"
    )
    assert "MIT License" in license_file.read_text(encoding="utf-8")


def test_new_client_ui_wires_local_ocr_review_and_named_document_storage():
    project_root = Path(__file__).resolve().parents[1]
    clients_source = (project_root / "web" / "pages" / "clients.js").read_text(encoding="utf-8")
    requirements = (project_root / "requirements.txt").read_text(encoding="utf-8")

    for marker in (
        "Scan identity document", "Offline & private", "Document name",
        "scan_identity_document", "save_identity_documents", "Review every field",
        "Auto-rotate, crop and enhance", "Front/back reordered",
        "suggestedDocumentName", "identityAutoDocumentName",
    ):
        assert marker in clients_source
    assert "rapidocr>=3.9,<4" in requirements
    assert "onnxruntime>=1.28,<2" in requirements


def test_existing_client_profile_reuses_identity_ocr_and_automatic_naming():
    project_root = Path(__file__).resolve().parents[1]
    detail_source = (project_root / "web" / "pages" / "client_detail.js").read_text(encoding="utf-8")

    for marker in (
        "Scan ID", "scanIdentityDocument", "saveScannedIdentity",
        "ClientsPage.scanIdentityDraft", "identityClientNameFallback",
        "save_identity_documents", "update_client", "Scanner document",
        "scanDocument", "scan_client_document_native", "scanIdentitySide",
    ):
        assert marker in detail_source

    clients_source = (project_root / "web" / "pages" / "clients.js").read_text(encoding="utf-8")
    assert "scan_identity_side_physical" in clients_source
    assert "passport photo page" in clients_source

    scanner_source = (project_root / "native_scanner.py").read_text(encoding="utf-8")
    launcher_source = (project_root / "create_app_launcher.py").read_text(encoding="utf-8")
    for marker in (
        "IKDeviceBrowserView", "IKScannerDeviceView", "setDisplaysLocalScanners_",
        "setDisplaysNetworkScanners_", "Finish & Import", "300 dpi",
    ):
        assert marker in scanner_source
    assert '"native_scanner.py"' in launcher_source

    assert "processedData || this.identityDraft[side].data" in clients_source
    assert "processedData || draft.data" in clients_source
    assert "identityDraft.front.data = result.normalized_images.front" not in clients_source
    assert "processedData || ClientsPage.identityDraft[side].data" in detail_source


def test_document_consistency_analysis_reports_source_backed_mismatches(tmp_path):
    from reportlab.pdfgen import canvas
    from document_analysis import analyze_documents

    first_pdf = tmp_path / "employment.pdf"
    pdf = canvas.Canvas(str(first_pdf))
    pdf.drawString(72, 760, "EMPLOYEE NAME: ANA DIAZ")
    pdf.drawString(72, 735, "EMPLOYER: SAMPLE TRADING INC")
    pdf.drawString(72, 710, "MONTHLY NET INCOME: PHP 25,000.00")
    pdf.save()

    second_pdf = tmp_path / "bank.pdf"
    pdf = canvas.Canvas(str(second_pdf))
    pdf.drawString(72, 760, "ACCOUNT HOLDER: ANA CRUZ")
    pdf.drawString(72, 735, "MONTHLY NET INCOME: PHP 16,000.00")
    pdf.save()

    profile = {
        "first_name": "Ana", "last_name": "Diaz", "employer": "Sample Trading Inc",
        "address": "", "date_of_birth": "", "id_number": "",
    }
    documents = [
        {"id": 1, "description": "Employment certificate", "file_path": str(first_pdf)},
        {"id": 2, "description": "Bank statement", "file_path": str(second_pdf)},
    ]

    report = analyze_documents(profile, documents)

    assert report["summary"]["status"] == "review_required"
    assert report["summary"]["pages_analyzed"] == 2
    assert report["summary"]["ocr_pages"] == 0
    assert report["summary"]["dossier_reliability"]["automatic_credit_decision"] is False
    assert 0 <= report["summary"]["dossier_reliability"]["score"] <= 100
    recommendation_codes = {item["code"] for item in report["summary"]["recommendations"]}
    assert "clarify_identity" in recommendation_codes
    assert "missing_identity" in recommendation_codes
    guidance = report["summary"]["conditional_guidance"]
    assert guidance["status"] == "verification_hold"
    assert guidance["automatic_approval"] is False
    assert guidance["automatic_terms_change"] is False
    assert guidance["fallback"] == "manual_review"
    codes = {issue["code"] for issue in report["issues"]}
    assert "name_profile_mismatch" in codes
    assert "full_name_cross_document_mismatch" in codes
    assert "monthly_net_income_variance" in codes
    assert sum(issue["code"] == "full_name_cross_document_mismatch" for issue in report["issues"]) == 1
    assert sum(issue["code"] == "monthly_net_income_variance" for issue in report["issues"]) == 1
    assert all(issue["sources"] for issue in report["issues"])
    assert any(source["page"] == 1 for issue in report["issues"] for source in issue["sources"])


def test_scanned_pdf_falls_back_to_local_page_ocr(tmp_path, monkeypatch):
    from PIL import Image
    import document_analysis

    scanned_pdf = tmp_path / "scanned.pdf"
    Image.new("RGB", (900, 1200), "white").save(scanned_pdf, "PDF")
    monkeypatch.setattr(document_analysis, "recognize_document_page", lambda _image, _label: {
        "text": "EMPLOYEE NAME: ANA DIAZ\nEMPLOYER: SAMPLE TRADING INC",
        "confidence": 0.96,
        "rotation_degrees": 0,
        "line_count": 2,
    })

    report = document_analysis.analyze_documents(
        {"first_name": "Ana", "last_name": "Diaz", "employer": "Sample Trading Inc"},
        [{"id": 1, "description": "Scanned certificate", "file_path": str(scanned_pdf)}],
    )

    assert report["summary"]["pages_analyzed"] == 1
    assert report["summary"]["ocr_pages"] == 1
    assert report["summary"]["status"] == "no_mismatch_detected"


def test_conditional_guidance_has_safe_paths_and_a_manual_fallback():
    from document_analysis import build_conditional_guidance

    source = {"document_id": 1, "document_name": "Evidence", "page": 1, "excerpt": "verified"}
    core_facts = [
        {"kind": "id_number", "value": "ID-12345", "source": source},
        {"kind": "monthly_net_income", "value": 25000, "source": source},
    ]
    conditional = build_conditional_guidance(
        {"score": 65}, core_facts, [], []
    )
    standard = build_conditional_guidance(
        {"score": 85}, core_facts, [], []
    )
    missing_core = build_conditional_guidance(
        {"score": 75}, [{"kind": "full_name", "value": "Ana Diaz", "source": source}], [], []
    )
    fallback = build_conditional_guidance(
        {"score": 90}, core_facts,
        [{"severity": "high", "code": "unclassified_high_risk", "title": "Unknown", "sources": []}],
        [],
    )

    assert conditional["status"] == "conditional_review"
    assert conditional["conditionally_eligible"] is True
    assert any("smaller initial principal" in item for item in conditional["conditions"])
    assert standard["status"] == "standard_review"
    assert missing_core["status"] == "more_information_required"
    assert missing_core["conditionally_eligible"] is False
    assert fallback["status"] == "manual_review"
    assert all(result["automatic_approval"] is False for result in (conditional, standard, missing_core, fallback))


def test_document_analysis_api_persists_latest_report(tmp_path, monkeypatch):
    from reportlab.pdfgen import canvas

    api_obj, _, database, _ = fresh_api(tmp_path, monkeypatch)
    client_id = make_client(api_obj, "Ana", "Diaz")
    document_path = Path(database.MEDIA_DIR) / "documents" / "profile-document.pdf"
    pdf = canvas.Canvas(str(document_path))
    pdf.drawString(72, 760, "EMPLOYEE NAME: ANA DIAZ")
    pdf.drawString(72, 735, "EMPLOYER: EXAMPLE SERVICES")
    pdf.save()
    conn = database.get_connection()
    cursor = conn.execute(
        "INSERT INTO documents (client_id, file_path, file_type, description, created_at) VALUES (?, ?, 'other', ?, ?)",
        (client_id, str(document_path), "Employment proof", "2026-08-16T10:00:00"),
    )
    document_id = cursor.lastrowid
    conn.commit()
    conn.close()

    result = api_obj.analyze_client_documents(client_id, [document_id])
    automatic_result = api_obj.analyze_all_client_documents(client_id)
    second_path = Path(database.MEDIA_DIR) / "documents" / "second-document.pdf"
    pdf = canvas.Canvas(str(second_path))
    pdf.drawString(72, 760, "ACCOUNT HOLDER: ANA DIAZ")
    pdf.save()
    conn = database.get_connection()
    conn.execute(
        "INSERT INTO documents (client_id, file_path, file_type, description, created_at) VALUES (?, ?, 'other', ?, ?)",
        (client_id, str(second_path), "Bank proof", "2026-08-16T10:01:00"),
    )
    conn.commit()
    conn.close()
    incremental_result = api_obj.analyze_all_client_documents(client_id)
    latest = api_obj.get_latest_document_analysis(client_id)

    assert result["success"] is True
    assert automatic_result["success"] is True
    assert incremental_result["success"] is True
    assert incremental_result["summary"]["incremental"] is True
    assert incremental_result["summary"]["new_documents_processed"] == 1
    assert latest["id"] == incremental_result["id"]
    assert latest["summary"]["documents_analyzed"] == 2
    assert latest["analyzer_version"] == "local-doc-consistency-1.0"
    conn = database.get_connection()
    audit = conn.execute(
        "SELECT details FROM audit_events WHERE event_type = 'document_consistency_analyzed'"
    ).fetchone()
    conn.close()
    assert json.loads(audit[0])["report_id"] == result["id"]


def test_document_analysis_ui_and_packaging_are_wired_for_all_platforms():
    project_root = Path(__file__).resolve().parents[1]
    detail = (project_root / "web" / "pages" / "client_detail.js").read_text(encoding="utf-8")
    launcher = (project_root / "create_app_launcher.py").read_text(encoding="utf-8")
    windows_zip = (project_root / "create_windows_zip.sh").read_text(encoding="utf-8")
    windows_build = (project_root / "compiler_windows.bat").read_text(encoding="utf-8")
    mac_build = (project_root / "setup_pyinstaller.sh").read_text(encoding="utf-8")
    dmg_build = (project_root / "build_macos_demo.py").read_text(encoding="utf-8")

    for marker in (
        "Add document",
        "get_latest_document_analysis", "analyze_all_client_documents",
        "No mismatch detected", "Documentary reliability",
        "What to ask the client next", "Suggested decision path", "source.page",
    ):
        assert marker in detail
    assert "showDocumentAnalysis" not in detail
    assert "submitDocumentAnalysis" not in detail
    assert '"document_analysis.py"' in launcher
    assert '"document_analysis.py"' in windows_zip
    for source in (windows_build, mac_build, dmg_build):
        assert "pypdfium2" in source


def test_ocr_runtime_is_included_in_every_supported_package_path():
    project_root = Path(__file__).resolve().parents[1]
    windows_zip = (project_root / "create_windows_zip.sh").read_text(encoding="utf-8")
    windows_build = (project_root / "compiler_windows.bat").read_text(encoding="utf-8")
    mac_build = (project_root / "setup_pyinstaller.sh").read_text(encoding="utf-8")
    dmg_build = (project_root / "build_macos_demo.py").read_text(encoding="utf-8")

    assert '"ocr_identity.py"' in windows_zip
    for source in (windows_build, mac_build, dmg_build):
        assert "rapidocr" in source
        assert "onnxruntime" in source


def test_ocr_and_document_labels_are_html_escaped_before_rendering():
    project_root = Path(__file__).resolve().parents[1]
    components = (project_root / "web" / "components.js").read_text(encoding="utf-8")
    detail = (project_root / "web" / "pages" / "client_detail.js").read_text(encoding="utf-8")

    assert "escapeHtml(value)" in components
    assert "safe(client.id_type)" in detail
    assert "safe(client.id_number)" in detail
    assert "safe(client.nationality)" in detail
    assert "safe(d.description || d.file_type)" in detail


def test_payment_allocation_collections_and_void(tmp_path, monkeypatch):
    api_obj, _, _, _ = fresh_api(tmp_path, monkeypatch)
    client_id = make_client(api_obj)
    created = api_obj.create_loan(client_id, 1200, 12, "fixed", 3, "2026-01-01")
    assert created["success"] is True

    loan = api_obj.get_loan(created["loan_id"])
    first_due_date = loan["schedule"][0]["due_date"]
    first_due_amount = loan["schedule"][0]["total_due"]

    payment_id = api_obj.record_payment(
        created["loan_id"], 100, "bank_transfer", "2026-02-01", "partial"
    )
    assert isinstance(payment_id, int)

    rows = api_obj.get_collections_by_date(first_due_date)
    assert len(rows) == 1
    assert rows[0]["scheduled_total_due"] == first_due_amount
    assert rows[0]["total_due"] == round(first_due_amount - 100, 2)

    result = api_obj.void_payment(payment_id, "duplicate entry")
    assert result["success"] is True

    rows = api_obj.get_collections_by_date(first_due_date)
    assert len(rows) == 1
    assert rows[0]["total_due"] == first_due_amount

    loan = api_obj.get_loan(created["loan_id"])
    assert loan["total_paid"] == 0
    assert loan["status"] == "active"


def test_profile_password_uses_pbkdf2_and_upgrades_legacy_hash(tmp_path, monkeypatch):
    api_obj, _, database, _ = fresh_api(tmp_path, monkeypatch)

    result = api_obj.set_profile_password("secret123")
    assert result["success"] is True
    assert api_obj.verify_profile_password("secret123")["valid"] is True
    assert api_obj.verify_profile_password("wrongpass")["valid"] is False

    conn = database.get_connection()
    stored = conn.execute(
        "SELECT value FROM settings WHERE key = 'profile_password'"
    ).fetchone()[0]
    assert stored.startswith("pbkdf2_sha256$")

    legacy = hashlib.sha256("legacy123".encode("utf-8")).hexdigest()
    conn.execute(
        "INSERT OR REPLACE INTO settings (key, value) VALUES ('profile_password', ?)",
        (legacy,),
    )
    conn.commit()
    conn.close()

    assert api_obj.verify_profile_password("legacy123")["valid"] is True

    conn = database.get_connection()
    upgraded = conn.execute(
        "SELECT value FROM settings WHERE key = 'profile_password'"
    ).fetchone()[0]
    conn.close()
    assert upgraded.startswith("pbkdf2_sha256$")


def test_optional_startup_login_locks_api_until_authenticated(tmp_path, monkeypatch):
    api_obj, api_module, _, _ = fresh_api(tmp_path, monkeypatch)

    configured = api_obj.set_profile_password("secure-pass-123", True)
    assert configured["success"] is True
    assert configured["startup_login_enabled"] is True

    # Enabling the preference does not interrupt the current working session,
    # but a fresh application session must start locked.
    assert api_obj.get_startup_auth_state()["authenticated"] is True
    fresh_session = api_module.Api()
    state = fresh_session.get_startup_auth_state()
    assert state["required"] is True
    assert state["authenticated"] is False

    blocked = fresh_session.get_settings()
    assert blocked["auth_required"] is True
    assert fresh_session.authenticate_startup("incorrect")["authenticated"] is False
    assert fresh_session.authenticate_startup("secure-pass-123")["authenticated"] is True
    assert fresh_session.get_settings()["startup_login_enabled"] == "true"

    assert fresh_session.lock_session()["success"] is True
    assert fresh_session.get_settings()["auth_required"] is True
    assert fresh_session.authenticate_startup("secure-pass-123")["authenticated"] is True
    assert fresh_session.set_startup_login_enabled(False)["success"] is True

    unlocked_session = api_module.Api()
    final_state = unlocked_session.get_startup_auth_state()
    assert final_state["required"] is False
    assert final_state["authenticated"] is True


def test_brand_mark_is_wired_into_login_sidebar_and_about_page():
    project_root = Path(__file__).resolve().parents[1]
    brand_path = project_root / "web" / "assets" / "lending-pro-mark.png"
    index_source = (project_root / "web" / "index.html").read_text(encoding="utf-8")
    about_source = (project_root / "web" / "pages" / "about.js").read_text(encoding="utf-8")

    assert brand_path.read_bytes().startswith(b"\x89PNG\r\n\x1a\n")
    assert index_source.count("assets/lending-pro-mark.png") >= 2
    assert "assets/lending-pro-mark.png" in about_source
    assert 'id="auth-screen"' in index_source


def test_help_content_is_built_only_after_app_initialization():
    project_root = Path(__file__).resolve().parents[1]
    help_source = (project_root / "web" / "pages" / "help.js").read_text(encoding="utf-8")

    assert "get sections()" in help_source
    eager_prefix = help_source.split("get sections()", 1)[0]
    assert "UI.currencyCode()" not in eager_prefix


def test_component_styles_preserve_hidden_visibility_state():
    project_root = Path(__file__).resolve().parents[1]
    styles_source = (project_root / "web" / "styles.css").read_text(encoding="utf-8")
    clients_source = (project_root / "web" / "pages" / "clients.js").read_text(encoding="utf-8")

    for selector in (".btn.hidden", ".sidebar-link.hidden", ".auth-form.hidden"):
        assert selector in styles_source

    visibility_rule = styles_source.split(".btn.hidden", 1)[1].split("}", 1)[0]
    assert "display: none !important" in visibility_rule
    assert "clients-table" in clients_source
    assert ".clients-table th:nth-child(n+4)" in styles_source


def test_public_sources_exclude_maintainer_personal_details():
    project_root = Path(__file__).resolve().parents[1]
    text_suffixes = {".bat", ".js", ".json", ".md", ".py", ".sh", ".txt", ".yaml", ".yml"}
    excluded_dirs = {
        ".git", ".venv", "build", "dist", "node_modules", "release", "venv", "venv_win"
    }
    allowed_email_addresses = {"juan@example.com", "info@lending.com"}
    local_home_marker = "/" + "Users" + "/"
    personal_attribution_marker = "Developed" + " by"

    for source_file in project_root.rglob("*"):
        if not source_file.is_file() or source_file.suffix.lower() not in text_suffixes:
            continue
        if excluded_dirs.intersection(source_file.relative_to(project_root).parts):
            continue
        if source_file.name == "YUNET_LICENSE.txt":
            continue  # Required third-party attribution, not maintainer metadata.
        source = source_file.read_text(encoding="utf-8", errors="ignore")
        assert local_home_marker not in source, source_file
        assert personal_attribution_marker not in source, source_file

        email_addresses = {
            match.group(0).lower()
            for match in re.finditer(
                r"[A-Z0-9][A-Z0-9._%+-]*@[A-Z0-9.-]+\.[A-Z]{2,}",
                source,
                re.IGNORECASE,
            )
            if not match.group(0).lower().endswith("@2x.png")
        }
        assert email_addresses <= allowed_email_addresses, (source_file, email_addresses)


def test_bank_schema_migration(tmp_path, monkeypatch):
    support_dir = app_support_dir(str(tmp_path))
    os.makedirs(support_dir, exist_ok=True)
    db_path = os.path.join(support_dir, "phlending.db")

    conn = sqlite3.connect(db_path)
    conn.execute("""
        CREATE TABLE payments (
            id              INTEGER PRIMARY KEY AUTOINCREMENT,
            loan_id         INTEGER NOT NULL,
            amount          REAL NOT NULL,
            payment_date    TEXT NOT NULL,
            payment_method  TEXT NOT NULL DEFAULT 'cash'
                            CHECK(payment_method IN ('cash', 'gcash', 'bank')),
            notes           TEXT DEFAULT '',
            created_at      TEXT NOT NULL
        )
    """)
    conn.commit()
    conn.close()

    _, database, _ = fresh_modules(tmp_path, monkeypatch)
    database.init_database()

    conn = database.get_connection()
    payments_sql = conn.execute(
        "SELECT sql FROM sqlite_master WHERE type = 'table' AND name = 'payments'"
    ).fetchone()[0]
    columns = {
        row[1]
        for row in conn.execute("PRAGMA table_info(payments)").fetchall()
    }
    conn.close()

    assert "bank_transfer" in payments_sql
    assert "check" in payments_sql
    assert "voided_at" in columns
    assert "void_reason" in columns


def test_legacy_bank_schema_rebuilds_allocation_foreign_key(tmp_path, monkeypatch):
    support_dir = app_support_dir(str(tmp_path))
    os.makedirs(support_dir, exist_ok=True)
    db_path = os.path.join(support_dir, "phlending.db")

    conn = sqlite3.connect(db_path)
    conn.execute("PRAGMA foreign_keys=ON")
    conn.execute("""
        CREATE TABLE clients (
            id TEXT PRIMARY KEY,
            first_name TEXT NOT NULL,
            last_name TEXT NOT NULL,
            created_at TEXT NOT NULL,
            updated_at TEXT NOT NULL
        )
    """)
    conn.execute("""
        CREATE TABLE loans (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            client_id TEXT NOT NULL,
            principal REAL NOT NULL,
            interest_rate REAL NOT NULL,
            interest_type TEXT NOT NULL CHECK(interest_type IN ('fixed', 'declining')),
            term_months INTEGER NOT NULL,
            start_date TEXT NOT NULL,
            status TEXT NOT NULL DEFAULT 'active' CHECK(status IN ('active', 'paid', 'defaulted', 'refinanced')),
            total_interest REAL NOT NULL DEFAULT 0,
            monthly_payment REAL NOT NULL DEFAULT 0,
            created_at TEXT NOT NULL,
            FOREIGN KEY (client_id) REFERENCES clients(id) ON DELETE CASCADE
        )
    """)
    conn.execute("""
        CREATE TABLE payments (
            id              INTEGER PRIMARY KEY AUTOINCREMENT,
            loan_id         INTEGER NOT NULL,
            amount          REAL NOT NULL,
            payment_date    TEXT NOT NULL,
            payment_method  TEXT NOT NULL DEFAULT 'cash'
                            CHECK(payment_method IN ('cash', 'gcash', 'bank')),
            notes           TEXT DEFAULT '',
            created_at      TEXT NOT NULL,
            FOREIGN KEY (loan_id) REFERENCES loans(id) ON DELETE CASCADE
        )
    """)
    conn.execute("""
        CREATE TABLE amortization_schedule (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            loan_id INTEGER NOT NULL,
            month_number INTEGER NOT NULL,
            due_date TEXT NOT NULL,
            principal_portion REAL NOT NULL,
            interest_portion REAL NOT NULL,
            total_due REAL NOT NULL,
            balance_remaining REAL NOT NULL,
            FOREIGN KEY (loan_id) REFERENCES loans(id) ON DELETE CASCADE
        )
    """)
    conn.execute(
        "INSERT INTO clients (id, first_name, last_name, created_at, updated_at) VALUES ('PH-2026-001', 'Ana', 'Diaz', '2026-01-01', '2026-01-01')"
    )
    conn.execute("""
        INSERT INTO loans
            (id, client_id, principal, interest_rate, interest_type, term_months, start_date, status, total_interest, monthly_payment, created_at)
        VALUES (1, 'PH-2026-001', 1000, 10, 'fixed', 1, '2026-01-01', 'active', 100, 1100, '2026-01-01')
    """)
    conn.execute("""
        INSERT INTO amortization_schedule
            (id, loan_id, month_number, due_date, principal_portion, interest_portion, total_due, balance_remaining)
        VALUES (1, 1, 1, '2026-02-01', 1000, 100, 1100, 0)
    """)
    conn.execute("""
        INSERT INTO payments
            (id, loan_id, amount, payment_date, payment_method, notes, created_at)
        VALUES (1, 1, 100, '2026-02-01', 'bank', '', '2026-02-01')
    """)
    conn.commit()
    conn.close()

    _, database, _ = fresh_modules(tmp_path, monkeypatch)
    database.init_database()

    conn = database.get_connection()
    allocation_sql = conn.execute(
        "SELECT sql FROM sqlite_master WHERE type = 'table' AND name = 'payment_allocations'"
    ).fetchone()[0]
    payment_method = conn.execute(
        "SELECT payment_method FROM payments WHERE id = 1"
    ).fetchone()[0]
    allocation_count = conn.execute(
        "SELECT COUNT(*) FROM payment_allocations WHERE payment_id = 1"
    ).fetchone()[0]
    conn.close()

    assert "payments_legacy" not in allocation_sql
    assert "REFERENCES payments(id)" in allocation_sql
    assert payment_method == "bank_transfer"
    assert allocation_count == 1


def test_backup_restore_replaces_active_profile_safely(tmp_path, monkeypatch):
    api_obj, _, _, _ = fresh_api(tmp_path, monkeypatch)
    first_client = make_client(api_obj, "First", "Client")
    one_pixel_png = (
        "data:image/png;base64,"
        "iVBORw0KGgoAAAANSUhEUgAAAAEAAAABCAQAAAC1HAwCAAAAC0lEQVR42mNk+A8AAQUBAScY42YAAAAASUVORK5CYII="
    )
    attached = api_obj.save_identity_documents(first_client, [
        {"side": "front", "data": one_pixel_png},
        {"side": "back", "data": one_pixel_png},
    ], "Backup Identity")
    assert attached["success"] is True
    original_document_paths = [
        document["file_path"] for document in api_obj.get_client(first_client)["documents"]
    ]
    collector = api_obj.add_collector({"name": "Backup Collector"})
    loan = api_obj.create_loan(
        first_client, 5000, 12, "fixed", 3, "2026-01-01", None, False,
        "monthly", 0, 0, False, collector["id"],
        [{"name": "Backup Guarantor"}],
        [{"description": "Backup Asset", "collateral_type": "equipment"}],
    )
    assert loan["success"] is True

    backup_result = api_obj.do_backup_local()
    assert backup_result["success"] is True
    backup_name = "backup_" + backup_result["timestamp"]
    json_path = next(item["path"] for item in backup_result["files"] if item["type"] == "json")
    media_path = next(item["path"] for item in backup_result["files"] if item["type"] == "media")
    assert Path(media_path).is_file()
    exported = json.loads(Path(json_path).read_text(encoding="utf-8"))
    assert exported["collectors"][0]["name"] == "Backup Collector"
    assert exported["guarantors"][0]["name"] == "Backup Guarantor"
    assert exported["collateral"][0]["description"] == "Backup Asset"

    second_client = make_client(api_obj, "Second", "Client")
    assert second_client != first_client
    for document_path in original_document_paths:
        os.remove(document_path)

    restore_result = api_obj.restore_backup(backup_name)
    assert restore_result["success"] is True
    assert restore_result["media_restored"] is True

    clients = api_obj.get_all_clients_simple()
    ids = {client["id"] for client in clients}
    assert first_client in ids
    assert second_client not in ids
    restored_documents = api_obj.get_client(first_client)["documents"]
    assert {document["description"] for document in restored_documents} == {
        "Backup Identity — Front", "Backup Identity — Back"
    }
    assert all(os.path.isfile(document["file_path"]) for document in restored_documents)


def test_amortization_schedules_reconcile_to_contract_totals():
    from loan_engine import generate_amortization_schedule, get_loan_summary

    cases = [
        (1000, 1, 3),
        (9999.99, 17.5, 7),
        (123456.78, 0, 120),
    ]
    for interest_type in ("fixed", "declining"):
        for principal, rate, term in cases:
            summary = get_loan_summary(principal, rate, interest_type, term)
            schedule = generate_amortization_schedule(
                principal, rate, interest_type, term, "2026-01-31"
            )

            assert len(schedule) == term
            assert round(sum(row["principal_portion"] for row in schedule), 2) == round(principal, 2)
            assert round(sum(row["interest_portion"] for row in schedule), 2) == summary["total_interest"]
            assert round(sum(row["total_due"] for row in schedule), 2) == summary["total_amount"]
            assert schedule[-1]["balance_remaining"] == 0


def test_payment_rejects_overpayment_and_closed_loan(tmp_path, monkeypatch):
    api_obj, _, _, _ = fresh_api(tmp_path, monkeypatch)
    client_id = make_client(api_obj)
    created = api_obj.create_loan(client_id, 1200, 12, "fixed", 3, "2026-01-01")
    loan_id = created["loan_id"]
    total_due = api_obj.get_loan(loan_id)["remaining"]

    rejected = api_obj.record_payment(loan_id, total_due + 0.01, "cash", "2026-02-01")
    assert rejected["success"] is False
    assert api_obj.get_loan(loan_id)["total_paid"] == 0

    payment_id = api_obj.record_payment(loan_id, total_due, "cash", "2026-02-01")
    assert isinstance(payment_id, int)
    assert api_obj.get_loan(loan_id)["status"] == "paid"

    rejected = api_obj.record_payment(loan_id, 1, "cash", "2026-02-02")
    assert rejected["success"] is False


def test_renewal_counts_fully_paid_installments_not_payment_rows(tmp_path, monkeypatch):
    api_obj, _, _, _ = fresh_api(tmp_path, monkeypatch)
    client_id = make_client(api_obj)
    created = api_obj.create_loan(client_id, 6000, 12, "fixed", 6, "2026-01-01")
    loan_id = created["loan_id"]

    for day in range(1, 4):
        assert isinstance(
            api_obj.record_payment(loan_id, 1, "cash", f"2026-02-0{day}"),
            int,
        )
    info = api_obj.get_loan_rollover_info(loan_id)
    assert info["months_paid"] == 0
    assert info["can_renew"] is False

    installment = api_obj.get_loan(loan_id)["schedule"][0]["total_due"]
    assert isinstance(
        api_obj.record_payment(loan_id, installment * 3 - 3, "cash", "2026-02-04"),
        int,
    )
    info = api_obj.get_loan_rollover_info(loan_id)
    assert info["months_paid"] == 3
    assert info["can_renew"] is True


def test_extension_preserves_contract_total_and_payment_allocations(tmp_path, monkeypatch):
    api_obj, _, database, _ = fresh_api(tmp_path, monkeypatch)
    client_id = make_client(api_obj)
    created = api_obj.create_loan(client_id, 1200, 12, "fixed", 3, "2026-01-01")
    loan_id = created["loan_id"]
    payment_id = api_obj.record_payment(loan_id, 100, "cash", "2026-02-01")

    before = api_obj.get_loan(loan_id)
    contract_total = round(before["principal"] + before["total_interest"], 2)
    result = api_obj.extend_loan(loan_id, 2)
    assert result["success"] is True

    after = api_obj.get_loan(loan_id)
    assert after["term_months"] == 5
    assert after["original_term_months"] == 3
    assert len(after["schedule"]) == 5
    assert after["total_interest"] == before["total_interest"]
    assert after["remaining"] == before["remaining"]
    assert round(sum(row["total_due"] for row in after["schedule"]), 2) == contract_total
    assert result["new_monthly_payment"] < before["monthly_payment"]

    conn = database.get_connection()
    allocated = conn.execute(
        "SELECT COALESCE(SUM(amount), 0) FROM payment_allocations WHERE payment_id = ?",
        (payment_id,),
    ).fetchone()[0]
    conn.close()
    assert allocated == 100


def test_overdue_alerts_use_schedule_allocations_after_extension(tmp_path, monkeypatch):
    api_obj, _, _, _ = fresh_api(tmp_path, monkeypatch)
    client_id = make_client(api_obj)
    created = api_obj.create_loan(client_id, 1200, 12, "fixed", 3, "2020-01-01")
    loan_id = created["loan_id"]

    first_installment = api_obj.get_loan(loan_id)["schedule"][0]["total_due"]
    assert isinstance(
        api_obj.record_payment(loan_id, first_installment, "cash", "2020-02-01"),
        int,
    )
    assert api_obj.extend_loan(loan_id, 2)["success"] is True

    loan = api_obj.get_loan(loan_id)
    alerts = api_obj.get_overdue_alerts()
    assert len(alerts) == 1
    assert alerts[0]["missed_count"] == 4
    assert alerts[0]["earliest_due"] == loan["schedule"][1]["due_date"]
    assert alerts[0]["total_overdue_amount"] == loan["remaining"]


def test_dashboard_interest_uses_payment_allocations(tmp_path, monkeypatch):
    api_obj, _, _, _ = fresh_api(tmp_path, monkeypatch)
    client_id = make_client(api_obj)
    created = api_obj.create_loan(client_id, 1200, 12, "fixed", 3, "2026-01-01")
    assert isinstance(
        api_obj.record_payment(created["loan_id"], 100, "cash", "2026-02-01"),
        int,
    )

    stats = api_obj.get_dashboard_stats()
    assert stats["total_collected"] == 100
    assert stats["interest_collected"] == 48


def test_demo_data_uses_production_rates_methods_and_allocations(tmp_path, monkeypatch):
    api_obj, _, database, _ = fresh_api(tmp_path, monkeypatch)
    result = api_obj.toggle_demo_mode(True)
    assert result["success"] is True

    conn = database.get_connection()
    invalid_methods = conn.execute("""
        SELECT COUNT(*) FROM payments
        WHERE payment_method NOT IN ('cash', 'gcash', 'bank_transfer', 'check')
    """).fetchone()[0]
    payment_total = conn.execute(
        "SELECT ROUND(COALESCE(SUM(amount), 0), 2) FROM payments WHERE voided_at IS NULL"
    ).fetchone()[0]
    allocation_total = conn.execute("""
        SELECT ROUND(COALESCE(SUM(pa.amount), 0), 2)
        FROM payment_allocations pa
        JOIN payments p ON p.id = pa.payment_id
        WHERE p.voided_at IS NULL
    """).fetchone()[0]
    sample = conn.execute("""
        SELECT l.interest_rate, l.principal + l.total_interest AS contract_total,
               SUM(a.total_due) AS schedule_total
        FROM loans l
        JOIN amortization_schedule a ON a.loan_id = l.id
        WHERE l.client_id = 'DEMO-LOW-001'
        GROUP BY l.id
    """).fetchone()
    conn.close()

    assert invalid_methods == 0
    assert allocation_total == payment_total
    assert sample["interest_rate"] == 30
    assert round(sample["schedule_total"], 2) == round(sample["contract_total"], 2)
    api_obj.toggle_demo_mode(False)


def test_financial_pdfs_render_with_explicit_rate_semantics(tmp_path, monkeypatch):
    api_obj, _, _, _ = fresh_api(tmp_path, monkeypatch)
    client_id = make_client(api_obj)
    created = api_obj.create_loan(client_id, 15000, 18, "fixed", 6, "2026-01-01")
    pdf_generator = importlib.import_module("pdf_generator")

    for pdf_data in (
        pdf_generator.generate_contract_pdf(created["loan_id"]),
        pdf_generator.generate_amortization_pdf(created["loan_id"]),
    ):
        assert base64.b64decode(pdf_data).startswith(b"%PDF")


def test_demo_distribution_starts_empty_and_demo_is_temporary(tmp_path, monkeypatch):
    monkeypatch.setenv("PH_LENDING_DEMO_ONLY", "1")
    api_obj, _, database, _ = fresh_api(tmp_path, monkeypatch)

    mode = api_obj.get_app_mode()
    assert mode == {
        "name": "Lending Pro Freeware",
        "demo_only": False,
        "demo_edition": True,
        "demo_active": False,
    }
    assert api_obj.get_demo_status() is False
    assert Path(database.get_db_path()).as_posix().endswith("PH-Lending Demo/phlending.db")
    assert api_obj.get_all_clients_simple() == []

    switched = api_obj.toggle_demo_mode(True)
    assert switched == {
        "success": True,
        "demo_active": True,
        "demo_only": True,
        "demo_edition": True,
    }
    assert Path(database.get_db_path()).as_posix().endswith("PH-Lending Demo/phlending_demo.db")
    assert len(api_obj.get_all_clients_simple()) > 0
    assert api_obj.get_profiles() == []
    assert api_obj.restore_backup("anything")["success"] is False
    assert api_obj.create_new_profile("Private")["success"] is False

    conn = database.get_connection()
    before_reset = {
        table: conn.execute(f"SELECT COUNT(*) FROM {table}").fetchone()[0]
        for table in ("collectors", "guarantors", "collateral")
    }
    addresses = [row[0] for row in conn.execute("SELECT address FROM clients")]
    guarantor_addresses = [row[0] for row in conn.execute("SELECT address FROM guarantors")]
    vehicle_plates = [
        row[0] for row in conn.execute(
            "SELECT plate_number FROM collateral WHERE collateral_type = 'vehicle'"
        ) if row[0]
    ]
    conn.close()

    assert all(count > 0 for count in before_reset.values())
    assert all(address.startswith("Brgy. ") and address.endswith(", Manila") for address in addresses)
    assert set(guarantor_addresses) == {"Manila"}
    assert all(plate.startswith("NCR-") for plate in vehicle_plates)

    reset = api_obj.reset_demo_data()
    assert reset["success"] is True
    conn = database.get_connection()
    after_reset = {
        table: conn.execute(f"SELECT COUNT(*) FROM {table}").fetchone()[0]
        for table in ("collectors", "guarantors", "collateral")
    }
    conn.close()
    assert after_reset == before_reset

    restarted, _, restarted_database, _ = fresh_api(tmp_path, monkeypatch)
    assert restarted.get_demo_status() is False
    assert restarted.get_app_mode()["demo_only"] is False
    assert Path(restarted_database.get_db_path()).as_posix().endswith("PH-Lending Demo/phlending.db")
    assert restarted.get_all_clients_simple() == []


def test_penalty_accepts_regular_currency_amount(tmp_path, monkeypatch):
    api_obj, _, _, _ = fresh_api(tmp_path, monkeypatch)
    client_id = make_client(api_obj)
    loan = api_obj.create_loan(client_id, 20000, 10, "fixed", 6, "2026-01-01")

    penalty_id = api_obj.add_penalty(
        loan["loan_id"], client_id, 2500, "missed_payment", "test", "2026-07-26"
    )

    assert isinstance(penalty_id, int)
    penalties = api_obj.get_penalties(client_id=client_id)
    assert penalties[0]["id"] == penalty_id
    assert penalties[0]["amount"] == 2500


def test_extended_loan_model_persists_frequency_fees_kyc_and_security(tmp_path, monkeypatch):
    api_obj, _, _, _ = fresh_api(tmp_path, monkeypatch)
    client_id = api_obj.create_client({
        "first_name": "Extended",
        "last_name": "Borrower",
        "monthly_income": 50000,
        "id_number": "UMID-123",
        "date_of_birth": "1990-01-02",
        "employer": "Example Ltd",
        "occupation": "Manager",
        "gender": "prefer_not_to_say",
    })
    collector = api_obj.add_collector({"name": "Collector One", "contact": "+639000000000"})
    created = api_obj.create_loan(
        client_id, 10000, 18, "fixed", 6, "2026-01-01", None, False,
        "weekly", 200, 100, True, collector["id"],
        [{"name": "Co Maker", "contact": "+639111111111", "relation": "Sibling"}],
        [{"description": "Motorcycle", "collateral_type": "vehicle",
          "estimated_value": 20000, "plate_number": "QA-001"}],
    )

    assert created["success"] is True
    loan = api_obj.get_loan(created["loan_id"])
    client = api_obj.get_client(client_id)
    assert loan["repayment_frequency"] == "weekly"
    assert loan["installment_count"] == 26
    assert loan["disbursed_amount"] == 7900
    assert loan["total_repayment"] == 10000
    assert loan["taeg"] > 0
    assert len(loan["guarantors"]) == 1
    assert len(loan["collateral"]) == 1
    assert client["id_number"] == "UMID-123"
    assert client["employer"] == "Example Ltd"


def test_auto_penalties_are_idempotent_and_portfolio_risk_is_reported(tmp_path, monkeypatch):
    api_obj, _, _, _ = fresh_api(tmp_path, monkeypatch)
    client_id = make_client(api_obj)
    created = api_obj.create_loan(
        client_id, 1200, 12, "fixed", 3, "2020-01-01",
        None, False, "monthly", 0, 0, False,
    )
    assert created["success"] is True
    assert api_obj.save_settings({
        "auto_penalty_enabled": "true",
        "auto_penalty_type": "percentage",
        "auto_penalty_rate": "2",
        "auto_penalty_grace_days": "3",
        "auto_penalty_max_pct": "10",
    }) is True

    first = api_obj.apply_auto_penalties()
    second = api_obj.apply_auto_penalties()
    stats = api_obj.get_dashboard_stats()

    assert first["success"] is True
    assert first["created"] == 3
    assert second["created"] == 0
    assert stats["par_30"] == 100
    assert stats["aging_buckets"]["90_plus"] == 1200


def test_invalid_kyc_update_does_not_lock_database(tmp_path, monkeypatch):
    api_obj, _, _, _ = fresh_api(tmp_path, monkeypatch)
    client_id = make_client(api_obj)

    rejected = api_obj.update_client(client_id, {"date_of_birth": "not-a-date"})
    assert rejected["success"] is False

    created = api_obj.create_loan(client_id, 1200, 12, "fixed", 3, "2026-01-01")
    assert created["success"] is True


def test_money_and_rate_inputs_accept_cent_precision():
    """Prevent browser step validation from rejecting legitimate amounts."""
    pages_dir = Path(__file__).resolve().parents[1] / "web" / "pages"
    decimal_fields = {
        "amount",
        "commission_amount",
        "commission_rate",
        "default_interest_rate",
        "monthly_income",
        "principal",
        "rate",
        "referral_bonus_amount",
    }

    checked = []
    for path in pages_dir.glob("*.js"):
        source = path.read_text(encoding="utf-8")
        for tag in re.findall(r'<input\b[^>]*type="number"[^>]*>', source, re.DOTALL):
            name_match = re.search(r'name="([^"]+)"', tag)
            if not name_match or name_match.group(1) not in decimal_fields:
                continue
            checked.append((path.name, name_match.group(1)))
            assert 'step="0.01"' in tag, f"Cent precision missing in {path.name}: {tag}"

    assert checked


def test_shutdown_stops_local_server_once(tmp_path, monkeypatch):
    api_obj, api_module, _, _ = fresh_api(tmp_path, monkeypatch)
    ocr_release_calls = []
    monkeypatch.setattr(
        api_module,
        "release_ocr_engine",
        lambda: ocr_release_calls.append(True),
    )

    class FakeServer:
        shutdown_calls = 0
        close_calls = 0

        def shutdown(self):
            self.shutdown_calls += 1

        def server_close(self):
            self.close_calls += 1

    server = FakeServer()
    api_obj._server = server

    result = api_obj.shutdown_services(force_backup=False)
    assert result["services_stopped"] is True
    assert server.shutdown_calls == 1
    assert server.close_calls == 1
    assert api_obj._server is None
    assert ocr_release_calls == [True]

    repeated = api_obj.shutdown_services(force_backup=False)
    assert repeated["already_stopped"] is True
    assert server.shutdown_calls == 1
    assert ocr_release_calls == [True]


def test_classic_rollover_reports_only_new_cash_given_to_client(tmp_path, monkeypatch):
    api_obj, _, _, _ = fresh_api(tmp_path, monkeypatch)
    client_id = make_client(api_obj)
    old = api_obj.create_loan(client_id, 1000, 10, "fixed", 2, "2026-01-01")

    renewed = api_obj.create_loan(
        client_id, 500, 10, "fixed", 2, "2026-02-01",
        rollover_from_loan_id=old["loan_id"],
    )

    assert renewed["success"] is True
    assert renewed["rollover_amount"] == 1100
    assert renewed["total_principal"] == 1600
    # Only the new capital is handed out; the rollover settles the old loan.
    assert renewed["cash_given_to_client"] == 500


def test_sms_api_rejects_local_number_without_crashing(tmp_path, monkeypatch):
    api_obj, _, _, _ = fresh_api(tmp_path, monkeypatch)
    api_obj.save_settings({"sms_api_key": "test-key"})

    result = api_obj.send_sms_via_api("0917 123 4567", "Hello")

    assert result["success"] is False
    assert "international" in result["error"]


def test_payment_amount_is_rounded_to_cents_and_closes_loan(tmp_path, monkeypatch):
    api_obj, _, _, _ = fresh_api(tmp_path, monkeypatch)
    client_id = make_client(api_obj)
    loan_id = api_obj.create_loan(client_id, 1000, 0, "fixed", 3, "2026-01-01")["loan_id"]

    for amount in (333.333, 333.333, 333.336):
        assert isinstance(api_obj.record_payment(loan_id, amount, "cash", "2026-02-01"), int)

    assert api_obj.get_loan(loan_id)["status"] == "paid"


def test_extended_currency_list_and_minor_units(tmp_path, monkeypatch):
    api_obj, _, _, _ = fresh_api(tmp_path, monkeypatch)
    import currency_utils

    for code in ("cny", "SEK", "kwd", "NGN", "XOF"):
        assert api_obj.save_settings({"currency": code}) is True
        assert api_obj.get_settings()["currency"] == code.upper()
    assert currency_utils.format_money(1234.5, "KWD") == "KWD 1,234.500"
    assert currency_utils.format_money(1234.5, "CLP") == "CLP 1,234"
    assert currency_utils.format_money(1234.5, "SEK") == "SEK 1,234.50"


def test_frontend_currency_list_matches_backend():
    import currency_utils

    source = (Path(__file__).resolve().parents[1] / "web" / "components.js").read_text(encoding="utf-8")
    block = re.search(r"SUPPORTED_CURRENCIES = \[(.*?)\]", source, re.S).group(1)
    assert set(re.findall(r"'([A-Z]{3})'", block)) == currency_utils.SUPPORTED_CURRENCIES


def test_interface_locales_cover_the_same_keys_with_valid_placeholders():
    web = Path(__file__).resolve().parents[1] / "web"
    dictionaries = {}
    for code in ("fr", "es", "de", "pt", "fil", "zh"):
        text = (web / "locales" / f"{code}.js").read_text(encoding="utf-8")
        dictionaries[code] = json.loads(text[text.index("{"):text.rindex("}") + 1])
    reference = set(dictionaries["fr"])
    assert len(reference) > 1000
    for code, dictionary in dictionaries.items():
        assert len(reference - set(dictionary)) <= 2, code
        for source, target in dictionary.items():
            assert set(re.findall(r"\{\d+\}", target)) <= set(re.findall(r"\{\d+\}", source)), (code, source)
    index = (web / "index.html").read_text(encoding="utf-8")
    for code in dictionaries:
        assert f'src="locales/{code}.js"' in index
