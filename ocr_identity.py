"""Offline OCR and identity-document parsing for Lending Pro Freeware.

Document images are processed locally with RapidOCR/ONNX Runtime. The module
never sends image bytes or recognized text over the network and never logs the
contents of an identity document.
"""

from __future__ import annotations

import base64
import binascii
import gc
import io
import os
import re
import threading
import time
import unicodedata
from dataclasses import dataclass
from datetime import date, datetime
from typing import Iterable

from PIL import Image, ImageOps, UnidentifiedImageError


MAX_IMAGE_BYTES = 15 * 1024 * 1024
MAX_IMAGE_PIXELS = 30_000_000
MAX_OCR_DIMENSION = 2800
ORIENTATION_TEST_DIMENSION = 900
OCR_TARGET_DIMENSION = 1600
ORIENTATION_FAST_PATH_SCORE = 70
CAPTURE_PROCESSED_MARKER = "capture-processed"
YUNET_MODEL_PATH = os.path.join(
    os.path.dirname(os.path.abspath(__file__)),
    "models",
    "face_detection_yunet_2026may.onnx",
)

_ENGINE = None
_ENGINE_LOCK = threading.RLock()


class IdentityOcrError(ValueError):
    """A safe, user-facing identity scan error."""


@dataclass(frozen=True)
class OcrLine:
    text: str
    confidence: float
    side: str
    box: tuple[tuple[float, float], ...] | None = None


COUNTRY_NAMES = {
    "AUS": "Australia",
    "CAN": "Canada",
    "CHE": "Switzerland",
    "CHN": "China",
    "DEU": "Germany",
    "ESP": "Spain",
    "FRA": "France",
    "GBR": "United Kingdom",
    "IDN": "Indonesia",
    "IND": "India",
    "ITA": "Italy",
    "JPN": "Japan",
    "KOR": "South Korea",
    "MYS": "Malaysia",
    "NZL": "New Zealand",
    "PHL": "Philippines",
    "SGP": "Singapore",
    "THA": "Thailand",
    "USA": "United States",
    "VNM": "Vietnam",
}


LABELS = {
    "first_name": (
        r"given\s+names?", r"first\s+names?", r"given\s+name", r"forenames?",
        r"pangalan", r"prenoms?", r"vornamen?", r"nome", r"nombres?",
    ),
    "last_name": (
        r"surname", r"last\s+names?", r"family\s+names?", r"apelyido",
        r"nom", r"nachname", r"cognome", r"apellidos?",
    ),
    "full_name": (
        r"full\s+name", r"name\s+of\s+holder", r"holder(?:'s)?\s+name",
        r"nom\s+complet", r"vollstandiger\s+name", r"pangalan/name", r"name",
    ),
    "id_number": (
        r"passport\s*(?:no|number|#)", r"visa\s*(?:no|number|#)",
        r"document\s*(?:no|number|#)", r"license\s*(?:no|number|#)",
        r"licen[cs]e\s*(?:no|number|#)", r"philid\s*card\s*number", r"card\s*number",
        r"personal\s*serial\s*number", r"psn", r"pcn", r"crn", r"sss\s*(?:no|number|#)",
        r"ssrn", r"special\s+security\s+registration\s*(?:no|number|#)?",
        r"acr\s*(?:i[ -]?card\s*)?(?:no|number|#)",
        r"alien\s+registration\s*(?:no|number|#)",
        r"certificate\s+of\s+residence\s*(?:no|number|#)",
        r"registration\s*(?:no|number|#)", r"numero\s+(?:du\s+)?document",
        r"documentennummer", r"ausweisnummer", r"numero\s+documento",
        r"id\s*(?:no|number|#)",
    ),
    "date_of_birth": (
        r"date\s+of\s+birth", r"birth\s*date", r"birthday", r"dob",
        r"petsa\s+ng\s+kapanganakan", r"date\s+de\s+naissance",
        r"geburtsdatum", r"data\s+di\s+nascita", r"fecha\s+de\s+nacimiento",
    ),
    "nationality": (
        r"nationality", r"citizenship", r"nasyonalidad", r"nationalite",
        r"staatsangehorigkeit", r"nazionalita", r"nacionalidad",
    ),
    "gender": (r"sex", r"gender", r"kasarian", r"sexe", r"geschlecht", r"sesso", r"sexo"),
    "address": (
        r"permanent\s+address", r"residential\s+address", r"address", r"tirahan",
        r"adresse", r"anschrift", r"indirizzo", r"direccion", r"domicilio",
    ),
    "id_expiry_date": (
        r"date\s+of\s+expiry", r"expiry\s+date", r"expiration\s+date",
        r"expires?", r"valid\s+until", r"validity", r"date\s+d'expiration",
        r"date\s+de\s+validite", r"ablaufdatum", r"gultig\s+bis",
        r"data\s+di\s+scadenza", r"fecha\s+de\s+caducidad",
    ),
}


FUZZY_LABEL_ALIASES = {
    "first_name": ("given name", "given names", "first name", "forename", "prenom", "vorname", "nome", "nombre"),
    "last_name": ("surname", "last name", "family name", "nom", "nachname", "cognome", "apellido"),
    "full_name": ("full name", "holder name", "name of holder", "nom complet"),
    "id_number": ("document number", "id number", "card number", "license number", "licence number", "passport number", "acr number", "registration number"),
    "date_of_birth": ("date of birth", "birth date", "dob", "date de naissance", "geburtsdatum", "data di nascita", "fecha de nacimiento"),
    "nationality": ("nationality", "citizenship", "nationalite", "staatsangehorigkeit", "nazionalita", "nacionalidad"),
    "gender": ("sex", "gender", "sexe", "geschlecht", "sesso", "sexo"),
    "address": ("address", "permanent address", "residential address", "adresse", "anschrift", "indirizzo", "direccion", "domicilio"),
    "id_expiry_date": ("expiry date", "expiration date", "valid until", "date expiration", "date de validite", "ablaufdatum", "gultig bis", "data di scadenza", "fecha de caducidad"),
}
def _plain(value: str) -> str:
    normalized = unicodedata.normalize("NFKD", value or "")
    return "".join(char for char in normalized if not unicodedata.combining(char)).upper()


FUZZY_NORMALIZED_ALIASES = frozenset(
    re.sub(r"[^A-Z0-9]", "", _plain(alias))
    for values in FUZZY_LABEL_ALIASES.values()
    for alias in values
)


def _clean_value(value: str) -> str:
    value = re.sub(r"^[\s:;|\-–—]+", "", value or "")
    value = re.sub(r"\s+", " ", value).strip(" .,:;|-")
    return value


def _title_name(value: str) -> str:
    value = _clean_value(value.replace("<", " "))
    if not value:
        return ""
    return " ".join(part.capitalize() if part.isupper() else part for part in value.split())


def _decode_data_url(data_url: str) -> bytes:
    if not isinstance(data_url, str) or not data_url.strip():
        raise IdentityOcrError("The identity image is missing.")
    encoded = data_url.split(",", 1)[1] if "," in data_url else data_url
    try:
        raw = base64.b64decode(encoded, validate=True)
    except (binascii.Error, ValueError) as exc:
        raise IdentityOcrError("The identity image is not valid base64 data.") from exc
    if not raw:
        raise IdentityOcrError("The identity image is empty.")
    if len(raw) > MAX_IMAGE_BYTES:
        raise IdentityOcrError("Each identity image must be 15 MB or smaller.")
    return raw


def _encode_png(image_array) -> bytes:
    image = Image.fromarray(image_array)
    output = io.BytesIO()
    image.save(output, format="PNG", optimize=True)
    return output.getvalue()


def _order_points(points):
    import numpy as np

    ordered = np.zeros((4, 2), dtype="float32")
    sums = points.sum(axis=1)
    differences = np.diff(points, axis=1).reshape(-1)
    ordered[0] = points[sums.argmin()]
    ordered[2] = points[sums.argmax()]
    ordered[1] = points[differences.argmin()]
    ordered[3] = points[differences.argmax()]
    return ordered


def _perspective_crop(image_array, points):
    import cv2
    import numpy as np

    top_left, top_right, bottom_right, bottom_left = _order_points(points)
    width = max(
        np.linalg.norm(bottom_right - bottom_left),
        np.linalg.norm(top_right - top_left),
    )
    height = max(
        np.linalg.norm(top_right - bottom_right),
        np.linalg.norm(top_left - bottom_left),
    )
    if width < 240 or height < 150:
        return image_array
    destination = np.array([
        [0, 0], [width - 1, 0], [width - 1, height - 1], [0, height - 1],
    ], dtype="float32")
    transform = cv2.getPerspectiveTransform(
        np.array([top_left, top_right, bottom_right, bottom_left], dtype="float32"),
        destination,
    )
    return cv2.warpPerspective(
        image_array,
        transform,
        (int(round(width)), int(round(height))),
        flags=cv2.INTER_CUBIC,
        borderMode=cv2.BORDER_REPLICATE,
    )


def _detect_and_crop_document(image_array) -> tuple["object", bool]:
    """Crop the largest plausible card/page contour and correct perspective."""
    import cv2
    import numpy as np

    height, width = image_array.shape[:2]
    detection_scale = min(1.0, 1600 / max(height, width))
    detection = image_array
    if detection_scale < 1.0:
        detection = cv2.resize(
            image_array,
            (round(width * detection_scale), round(height * detection_scale)),
            interpolation=cv2.INTER_AREA,
        )
    gray = cv2.cvtColor(detection, cv2.COLOR_RGB2GRAY)
    gray = cv2.bilateralFilter(gray, 7, 50, 50)
    edges = cv2.Canny(gray, 45, 140)
    kernel = cv2.getStructuringElement(cv2.MORPH_RECT, (7, 7))
    edges = cv2.morphologyEx(edges, cv2.MORPH_CLOSE, kernel, iterations=2)
    contours = cv2.findContours(edges, cv2.RETR_LIST, cv2.CHAIN_APPROX_SIMPLE)[0]
    image_area = detection.shape[0] * detection.shape[1]
    best = None
    best_area = 0.0
    for contour in sorted(contours, key=cv2.contourArea, reverse=True)[:25]:
        area = cv2.contourArea(contour)
        if area < image_area * 0.18 or area > image_area * 0.995:
            continue
        perimeter = cv2.arcLength(contour, True)
        polygon = cv2.approxPolyDP(contour, 0.02 * perimeter, True)
        if len(polygon) != 4 or not cv2.isContourConvex(polygon):
            continue
        points = polygon.reshape(4, 2).astype("float32")
        ordered = _order_points(points)
        candidate_width = max(
            np.linalg.norm(ordered[2] - ordered[3]),
            np.linalg.norm(ordered[1] - ordered[0]),
        )
        candidate_height = max(
            np.linalg.norm(ordered[1] - ordered[2]),
            np.linalg.norm(ordered[0] - ordered[3]),
        )
        ratio = candidate_width / max(candidate_height, 1)
        if not (0.48 <= ratio <= 2.15):
            continue
        if area > best_area:
            best, best_area = points, area
    if best is None:
        return image_array, False
    full_size_points = best / detection_scale
    cropped = _perspective_crop(image_array, full_size_points)
    if cropped.shape[0] * cropped.shape[1] < image_array.shape[0] * image_array.shape[1] * 0.12:
        return image_array, False
    return cropped, True


def _enhance_document(image_array):
    """Improve readability without generating or replacing document details."""
    import cv2
    import numpy as np

    lab = cv2.cvtColor(image_array, cv2.COLOR_RGB2LAB)
    lightness, channel_a, channel_b = cv2.split(lab)
    median_lightness = float(np.median(lightness))
    if median_lightness < 112:
        lightness = cv2.convertScaleAbs(
            lightness,
            alpha=1.04,
            beta=min(12.0, (112.0 - median_lightness) * 0.22),
        )
    clahe = cv2.createCLAHE(clipLimit=1.22, tileGridSize=(12, 12))
    lightness = clahe.apply(lightness)
    enhanced = cv2.cvtColor(
        cv2.merge((lightness, channel_a, channel_b)),
        cv2.COLOR_LAB2RGB,
    )
    denoised = cv2.bilateralFilter(enhanced, 5, 22, 22)
    blurred = cv2.GaussianBlur(denoised, (0, 0), 0.85)
    return cv2.addWeighted(denoised, 1.08, blurred, -0.08, 0)


def process_captured_document_array(frame_bgr, quad=None):
    """Apply the shared perspective, crop, resize, and enhancement pipeline."""
    import cv2
    import numpy as np

    if frame_bgr is None or not hasattr(frame_bgr, "shape") or len(frame_bgr.shape) != 3:
        raise IdentityOcrError("The captured document image is invalid.")
    image_array = cv2.cvtColor(frame_bgr, cv2.COLOR_BGR2RGB)
    cropped = False
    if quad is not None:
        try:
            candidate = _perspective_crop(image_array, np.asarray(quad, dtype="float32"))
            if candidate.shape[0] * candidate.shape[1] >= image_array.shape[0] * image_array.shape[1] * 0.10:
                image_array = candidate
                cropped = True
        except (TypeError, ValueError, cv2.error):
            cropped = False
    if not cropped:
        image_array, cropped = _detect_and_crop_document(image_array)

    longest = max(image_array.shape[:2])
    if longest > MAX_OCR_DIMENSION:
        scale = MAX_OCR_DIMENSION / longest
        image_array = cv2.resize(
            image_array,
            (max(1, round(image_array.shape[1] * scale)), max(1, round(image_array.shape[0] * scale))),
            interpolation=cv2.INTER_AREA,
        )
    return np.ascontiguousarray(_enhance_document(image_array)), cropped


def normalize_identity_image(
    data_url: str,
    *,
    encode_result: bool = True,
) -> tuple[bytes, "object", dict]:
    """Validate, crop, perspective-correct and enhance an identity image.

    ``recognize_side`` only needs the NumPy working copy and deliberately skips
    the otherwise expensive intermediate PNG. Direct callers keep the original
    encoded-result behaviour by default.
    """
    import cv2

    header = data_url.split(",", 1)[0].lower() if isinstance(data_url, str) else ""
    camera_preprocessed = CAPTURE_PROCESSED_MARKER in header
    raw = _decode_data_url(data_url)
    try:
        with Image.open(io.BytesIO(raw)) as source:
            if source.width * source.height > MAX_IMAGE_PIXELS:
                raise IdentityOcrError("The identity image resolution is too large.")
            image = ImageOps.exif_transpose(source).convert("RGB")
            longest = max(image.size)
            if longest > MAX_OCR_DIMENSION:
                scale = MAX_OCR_DIMENSION / longest
                image = image.resize(
                    (max(1, round(image.width * scale)), max(1, round(image.height * scale))),
                    Image.Resampling.LANCZOS,
                )
            try:
                import numpy as np
            except ImportError as exc:  # pragma: no cover - RapidOCR installs NumPy
                raise IdentityOcrError("The local OCR image engine is unavailable.") from exc
            image_array = np.asarray(image)
            source_width, source_height = source.size
            if camera_preprocessed:
                cropped = True
            else:
                image_array, cropped = _detect_and_crop_document(image_array)
            upscaled = False
            processed_longest = max(image_array.shape[:2])
            if 500 <= processed_longest < OCR_TARGET_DIMENSION:
                scale = OCR_TARGET_DIMENSION / processed_longest
                image_array = cv2.resize(
                    image_array,
                    (
                        max(1, round(image_array.shape[1] * scale)),
                        max(1, round(image_array.shape[0] * scale)),
                    ),
                    interpolation=cv2.INTER_LANCZOS4,
                )
                upscaled = True
            if not camera_preprocessed:
                image_array = _enhance_document(image_array)
            encoded_image = _encode_png(image_array) if encode_result else b""
            return encoded_image, image_array, {
                "cropped": cropped,
                "upscaled_for_ocr": upscaled,
                "enhanced": True,
                "camera_preprocessed": camera_preprocessed,
                "rotation_degrees": 0,
                "source_width": source_width,
                "source_height": source_height,
                "processed_width": int(image_array.shape[1]),
                "processed_height": int(image_array.shape[0]),
            }
    except IdentityOcrError:
        raise
    except (UnidentifiedImageError, OSError, ValueError) as exc:
        raise IdentityOcrError("Use a clear PNG, JPEG, or WebP image.") from exc


def validated_identity_image_data_url(data_url: str) -> str:
    """Validate a previously processed image without enhancing it a second time."""
    import numpy as np

    raw = _decode_data_url(data_url)
    try:
        with Image.open(io.BytesIO(raw)) as source:
            if source.width * source.height > MAX_IMAGE_PIXELS:
                raise IdentityOcrError("The identity image resolution is too large.")
            image = ImageOps.exif_transpose(source).convert("RGB")
            longest = max(image.size)
            if longest > MAX_OCR_DIMENSION:
                scale = MAX_OCR_DIMENSION / longest
                image = image.resize(
                    (max(1, round(image.width * scale)), max(1, round(image.height * scale))),
                    Image.Resampling.LANCZOS,
                )
            return "data:image/png;base64," + base64.b64encode(
                _encode_png(np.asarray(image))
            ).decode("ascii")
    except IdentityOcrError:
        raise
    except (UnidentifiedImageError, OSError, ValueError) as exc:
        raise IdentityOcrError("Use a clear PNG, JPEG, or WebP image.") from exc


def _crop_identity_portrait(image_array, face_box):
    """Create a centered 4:5 profile crop around a detected ID portrait."""
    import numpy as np

    height, width = image_array.shape[:2]
    x, y, face_width, face_height = [int(value) for value in face_box]
    crop_width = max(48, int(round(max(face_width * 1.55, face_height * 1.15))))
    crop_height = int(round(crop_width * 1.25))
    crop_width = min(crop_width, width)
    crop_height = min(crop_height, height)
    center_x = x + face_width / 2
    left = int(round(center_x - crop_width / 2))
    # YuNet's face box starts below the hairline on many identity photos.
    # Anchor above it instead of around the face centre so the top of the head
    # is preserved while the lower part of the document stays outside.
    top = int(round(y - face_height * 0.28))
    left = max(0, min(left, width - crop_width))
    top = max(0, min(top, height - crop_height))
    crop = image_array[top:top + crop_height, left:left + crop_width]
    if crop.size == 0:
        return None
    return np.ascontiguousarray(crop)


def _crop_lto_portrait_search_region(image_array):
    """Return a broad LTO portrait search region for small-face fallback detection."""
    import numpy as np

    height, width = image_array.shape[:2]
    # This is not the final profile crop. Keep generous margins so variations
    # of the LTO layout cannot cut the hairline before face detection.
    left, right = round(width * 0.040), round(width * 0.340)
    top, bottom = round(height * 0.240), round(height * 0.840)
    portrait = image_array[top:bottom, left:right]
    if portrait.size == 0:
        return None
    return np.ascontiguousarray(portrait)


def _detect_yunet_faces(image_array):
    """Detect small printed portraits with the official lightweight YuNet model."""
    import cv2

    if not os.path.isfile(YUNET_MODEL_PATH) or not hasattr(cv2, "FaceDetectorYN"):
        return []
    height, width = image_array.shape[:2]
    scale = min(1.0, 1280.0 / max(height, width))
    detection_image = cv2.cvtColor(image_array, cv2.COLOR_RGB2BGR)
    if scale < 1.0:
        detection_image = cv2.resize(
            detection_image,
            (max(1, round(width * scale)), max(1, round(height * scale))),
            interpolation=cv2.INTER_AREA,
        )
    detector = cv2.FaceDetectorYN.create(
        YUNET_MODEL_PATH,
        "",
        (detection_image.shape[1], detection_image.shape[0]),
        0.58,
        0.30,
        500,
    )
    _, detected = detector.detect(detection_image)
    if detected is None:
        return []
    candidates = []
    for row in detected:
        values = [float(value) for value in row]
        if len(values) < 15 or values[14] < 0.58:
            continue
        x, y, face_width, face_height = values[:4]
        if face_width <= 0 or face_height <= 0:
            continue
        landmarks = [(values[index], values[index + 1]) for index in range(4, 14, 2)]
        inside = sum(
            x - face_width * 0.15 <= point_x <= x + face_width * 1.15
            and y - face_height * 0.15 <= point_y <= y + face_height * 1.15
            for point_x, point_y in landmarks
        )
        eye_distance = abs(landmarks[0][0] - landmarks[1][0])
        if inside < 4 or eye_distance < face_width * 0.12:
            continue
        candidates.append((
            round(x / scale), round(y / scale),
            round(face_width / scale), round(face_height / scale),
            values[14],
        ))
    return candidates


def extract_identity_portrait(data_url: str, document_type: str = "") -> str:
    """Extract a sufficiently clear face from an ID front; return empty if unsure."""
    import numpy as np

    try:
        raw = _decode_data_url(data_url)
    except IdentityOcrError:
        return ""
    try:
        with Image.open(io.BytesIO(raw)) as source:
            image = ImageOps.exif_transpose(source).convert("RGB")
            if image.width * image.height > MAX_IMAGE_PIXELS:
                return ""
            image_array = np.asarray(image)
    except (UnidentifiedImageError, OSError, ValueError):
        return ""

    portrait = None
    try:
        candidates = _detect_yunet_faces(image_array)
    except Exception:
        candidates = []

    if candidates:
        face = max(candidates, key=lambda item: item[2] * item[3] * (0.5 + item[4]))
        if face[2] * face[3] >= image_array.shape[0] * image_array.shape[1] * 0.004:
            portrait = _crop_identity_portrait(image_array, face[:4])

    # A very small LTO portrait can be missed on the full card. The public
    # layout is used only to enlarge the search area; the resulting crop is
    # still positioned dynamically from the detected face.
    if portrait is None and document_type == "Philippine Driver's License":
        lto_region = _crop_lto_portrait_search_region(image_array)
        if lto_region is not None:
            try:
                local_candidates = _detect_yunet_faces(lto_region)
            except Exception:
                local_candidates = []
            if local_candidates:
                local_face = max(
                    local_candidates,
                    key=lambda item: item[2] * item[3] * (0.5 + item[4]),
                )
                portrait = _crop_identity_portrait(lto_region, local_face[:4])

    if portrait is None:
        try:
            import logger as app_logger
            app_logger.info("Identity portrait extraction: no reliable face detected")
        except Exception:
            pass
        return ""

    output = ImageOps.fit(
        Image.fromarray(portrait),
        (512, 640),
        method=Image.Resampling.LANCZOS,
        centering=(0.5, 0.46),
    )
    buffer = io.BytesIO()
    output.save(buffer, format="PNG", optimize=True)
    try:
        import logger as app_logger
        app_logger.info("Identity portrait extraction: profile crop ready source=%sx%s", image.width, image.height)
    except Exception:
        pass
    return "data:image/png;base64," + base64.b64encode(buffer.getvalue()).decode("ascii")


def validated_profile_portrait_data_url(data_url: str) -> str:
    """Validate and normalize an internally proposed client portrait."""
    raw = _decode_data_url(data_url)
    try:
        with Image.open(io.BytesIO(raw)) as source:
            if source.width < 96 or source.height < 120 or source.width * source.height > MAX_IMAGE_PIXELS:
                raise IdentityOcrError("The extracted profile portrait is not usable.")
            image = ImageOps.fit(
                ImageOps.exif_transpose(source).convert("RGB"),
                (512, 640),
                method=Image.Resampling.LANCZOS,
            )
            buffer = io.BytesIO()
            image.save(buffer, format="PNG", optimize=True)
            return "data:image/png;base64," + base64.b64encode(buffer.getvalue()).decode("ascii")
    except IdentityOcrError:
        raise
    except (UnidentifiedImageError, OSError, ValueError) as exc:
        raise IdentityOcrError("The extracted profile portrait is not a valid image.") from exc


def _get_engine():
    global _ENGINE
    with _ENGINE_LOCK:
        if _ENGINE is None:
            try:
                from rapidocr import RapidOCR
            except ImportError as exc:
                raise IdentityOcrError(
                    "The local OCR engine is not installed. Reinstall Lending Pro Freeware."
                ) from exc
            try:
                _ENGINE = RapidOCR()
            except Exception as exc:
                raise IdentityOcrError("The local OCR engine could not start.") from exc
        return _ENGINE


def release_ocr_engine() -> None:
    """Release the lazy OCR engine during coordinated application shutdown."""
    global _ENGINE
    with _ENGINE_LOCK:
        _ENGINE = None
    gc.collect()


def _ocr_result(image_array, *, use_cls: bool = True):
    with _ENGINE_LOCK:
        # RapidOCR stores this option on the engine instance. Always pass it
        # explicitly so an orientation probe cannot affect the final OCR pass.
        return _get_engine()(image_array, use_cls=use_cls)


def _ocr_lines(result, side: str) -> list[OcrLine]:
    texts = tuple(getattr(result, "txts", ()) or ())
    scores = tuple(getattr(result, "scores", ()) or ())
    boxes_value = getattr(result, "boxes", None)
    boxes = tuple(boxes_value) if boxes_value is not None else ()
    return [
        OcrLine(
            _clean_value(str(text)),
            float(scores[index]),
            side,
            tuple(tuple(float(coordinate) for coordinate in point) for point in boxes[index])
            if index < len(boxes) else None,
        )
        for index, text in enumerate(texts)
        if _clean_value(str(text))
    ]


def _recognize_lto_template_zones(image_array, side: str) -> list[OcrLine]:
    """Read the fixed data bands from the public LTO driver's licence specimen."""
    import cv2

    height, width = image_array.shape[:2]
    # Ratios derived from the redacted specimen in the official Filipino
    # Driver's Manual: name, demographics, then address/licence bands.
    zones = ((0.29, 0.20, 0.985, 0.80),)
    recognized = []
    for left_ratio, top_ratio, right_ratio, bottom_ratio in zones:
        left, top = round(width * left_ratio), round(height * top_ratio)
        right, bottom = round(width * right_ratio), round(height * bottom_ratio)
        region = image_array[top:bottom, left:right]
        if region.size == 0:
            continue
        target_width = max(region.shape[1], 1400)
        scale = target_width / region.shape[1]
        if scale > 1.0:
            region = cv2.resize(
                region,
                (target_width, max(1, round(region.shape[0] * scale))),
                interpolation=cv2.INTER_LANCZOS4,
            )
        gray = cv2.cvtColor(region, cv2.COLOR_RGB2GRAY)
        gray = cv2.createCLAHE(clipLimit=1.9, tileGridSize=(8, 8)).apply(gray)
        region = cv2.cvtColor(gray, cv2.COLOR_GRAY2RGB)
        for line in _ocr_lines(_ocr_result(region), side):
            translated_box = None
            if line.box:
                translated_box = tuple(
                    (left + point[0] / scale, top + point[1] / scale)
                    for point in line.box
                )
            recognized.append(OcrLine(line.text, line.confidence, side, translated_box))
    return recognized


def _merge_spatial_ocr_lines(primary: list[OcrLine], additional: list[OcrLine]) -> list[OcrLine]:
    """Merge repeated OCR passes while preserving the best spatial candidate."""
    merged: dict[tuple[str, int, int], OcrLine] = {}
    unboxed = []
    for line in [*primary, *additional]:
        if not line.box:
            unboxed.append(line)
            continue
        center_x = sum(point[0] for point in line.box) / len(line.box)
        center_y = sum(point[1] for point in line.box) / len(line.box)
        key = (
            re.sub(r"[^A-Z0-9]", "", _plain(line.text)),
            round(center_x / 30),
            round(center_y / 20),
        )
        existing = merged.get(key)
        if existing is None or line.confidence > existing.confidence:
            merged[key] = line
    result = [*merged.values(), *unboxed]
    return sorted(
        result,
        key=lambda line: (
            sum(point[1] for point in line.box) / len(line.box) if line.box else float("inf"),
            min(point[0] for point in line.box) if line.box else float("inf"),
        ),
    )


def recognize_document_page(image: Image.Image, page_label: str = "page") -> dict:
    """Recognize a general document page locally without card-specific cropping."""
    import numpy as np

    prepared = ImageOps.exif_transpose(image).convert("RGB")
    if prepared.width * prepared.height > MAX_IMAGE_PIXELS:
        raise IdentityOcrError("The document page resolution is too large.")
    longest = max(prepared.size)
    if longest > MAX_OCR_DIMENSION:
        scale = MAX_OCR_DIMENSION / longest
        prepared = prepared.resize(
            (max(1, round(prepared.width * scale)), max(1, round(prepared.height * scale))),
            Image.Resampling.LANCZOS,
        )
    elif 500 <= longest < OCR_TARGET_DIMENSION:
        scale = OCR_TARGET_DIMENSION / longest
        prepared = prepared.resize(
            (max(1, round(prepared.width * scale)), max(1, round(prepared.height * scale))),
            Image.Resampling.LANCZOS,
        )
    image_array = np.asarray(prepared)
    try:
        baseline = _ocr_lines(_ocr_result(image_array), page_label)
        readable_characters = sum(len(line.text) for line in baseline if line.confidence >= 0.45)
        if readable_characters >= 24:
            lines, rotation = baseline, 0
        else:
            _, lines, rotation = _orient_with_ocr(image_array, page_label)
    except IdentityOcrError:
        raise
    except Exception as exc:
        raise IdentityOcrError("Text recognition failed on a document page.") from exc
    confidence = (
        sum(line.confidence for line in lines) / len(lines)
        if lines else 0.0
    )
    return {
        "text": "\n".join(line.text for line in lines),
        "confidence": round(confidence, 4),
        "rotation_degrees": rotation,
        "line_count": len(lines),
    }


def _orientation_score(result, image_array) -> float:
    texts = tuple(getattr(result, "txts", ()) or ())
    scores = tuple(getattr(result, "scores", ()) or ())
    boxes_value = getattr(result, "boxes", None)
    boxes = tuple(boxes_value) if boxes_value is not None else ()
    height, width = image_array.shape[:2]
    score = 0.0
    top_markers = (
        "REPUBLIC", "PASSPORT", "PASSEPORT", "IDENTIFICATION CARD",
        "IDENTITY CARD", "DRIVER", "UMID", "SOCIAL SECURITY",
    )
    for index, text in enumerate(texts):
        clean = _plain(str(text))
        confidence = float(scores[index]) if index < len(scores) else 0.0
        score += max(0.0, confidence - 0.35) * min(len(clean), 42)
        if index < len(boxes):
            try:
                center_y = sum(float(point[1]) for point in boxes[index]) / 4 / max(height, 1)
            except (TypeError, ValueError, IndexError):
                center_y = 0.5
            if any(marker in clean for marker in top_markers):
                score += (1.0 - center_y) * 22
            mrz = _mrz_line(clean)
            if len(mrz) >= 28 and "<" in mrz:
                score += center_y * 30
    if width >= height:
        score += 4
    return score


def _orient_with_ocr(image_array, side: str):
    import cv2
    import numpy as np

    height, width = image_array.shape[:2]
    scale = min(1.0, ORIENTATION_TEST_DIMENSION / max(height, width))
    test_image = image_array
    if scale < 1.0:
        test_image = cv2.resize(
            image_array,
            (round(width * scale), round(height * scale)),
            interpolation=cv2.INTER_AREA,
        )

    candidates = []
    # The OCR line classifier can read each text line after silently turning it
    # by 180 degrees. That is useful for recognition, but it used to hide an
    # upside-down *document* from this orientation selector. Disable only that
    # per-line correction while comparing whole-document rotations.
    baseline_result = _ocr_result(test_image, use_cls=False)
    baseline_score = _orientation_score(baseline_result, test_image)
    baseline_texts = tuple(getattr(baseline_result, "txts", ()) or ())
    baseline_scores = tuple(getattr(baseline_result, "scores", ()) or ())
    baseline_readable = sum(
        1 for index, text in enumerate(baseline_texts)
        if len(_clean_value(str(text))) >= 2
        and (float(baseline_scores[index]) if index < len(baseline_scores) else 0.0) >= 0.65
    )
    if (
        width >= height
        and baseline_score >= ORIENTATION_FAST_PATH_SCORE
        and baseline_readable >= 6
    ):
        candidates.append((baseline_score, 0, 0, baseline_result))
    else:
        candidates.append((baseline_score, 0, 0, baseline_result))
        for turns, degrees in ((3, 90), (2, 180), (1, 270)):
            rotated = np.rot90(test_image, turns).copy()
            result = _ocr_result(rotated, use_cls=False)
            candidates.append((_orientation_score(result, rotated), degrees, turns, result))
    baseline = candidates[0]
    best = max(candidates, key=lambda item: item[0])
    score_margin = best[0] - baseline[0]
    if best[1] and (best[0] < 12 or score_margin < max(6, abs(baseline[0]) * 0.08)):
        best = baseline
    _, degrees, turns, _ = best
    oriented = np.rot90(image_array, turns).copy() if turns else image_array
    # Run one final classified pass on the selected full-resolution image.
    # This restores RapidOCR's useful per-line correction without allowing it
    # to mask the document orientation decision above.
    result = _ocr_result(oriented, use_cls=True)
    return oriented, _ocr_lines(result, side), degrees


def _detect_document_side(lines: list[OcrLine], image_array) -> tuple[str, float]:
    import cv2

    joined = "\n".join(_plain(line.text) for line in lines)
    front_markers = (
        "SURNAME", "GIVEN NAME", "FIRST NAME", "DATE OF BIRTH", "BIRTH DATE",
        "PASSPORT", "IDENTIFICATION CARD", "IDENTITY CARD", "SEX", "NATIONALITY",
        "DRIVER'S LICENSE", "DRIVERS LICENSE",
    )
    back_markers = (
        "PERMANENT ADDRESS", "RESIDENTIAL ADDRESS", "DATE OF ISSUE", "PLACE OF ISSUE",
        "BLOOD TYPE", "EMERGENCY", "IF FOUND", "SIGNATURE", "RESTRICTIONS",
        "CONDITIONS", "AUTHORITY",
    )
    front_score = sum(2 if marker in joined else 0 for marker in front_markers)
    back_score = sum(2 if marker in joined else 0 for marker in back_markers)
    if "ADDRESS" in joined:
        back_score += 1
    try:
        qr_detected, _ = cv2.QRCodeDetector().detect(
            cv2.cvtColor(image_array, cv2.COLOR_RGB2GRAY)
        )
        # A QR code is common on a back side but also appears on modern fronts.
        # Treat it only as supporting evidence; it must never classify an
        # otherwise unreadable image as a back side by itself.
        if qr_detected and back_score:
            back_score += 1
    except Exception:
        pass
    total = front_score + back_score
    if total < 2 or abs(front_score - back_score) < 2:
        return "unknown", 0.0 if not total else round(abs(front_score - back_score) / total, 3)
    detected = "front" if front_score > back_score else "back"
    return detected, round(abs(front_score - back_score) / total, 3)


def recognize_side(data_url: str, side: str) -> dict:
    """Prepare, auto-orient and recognize one identity-document side."""
    started = time.monotonic()
    camera_preprocessed = (
        isinstance(data_url, str)
        and CAPTURE_PROCESSED_MARKER in data_url.split(",", 1)[0].lower()
    )
    storage_array = None
    if camera_preprocessed:
        try:
            import numpy as np
            with Image.open(io.BytesIO(_decode_data_url(data_url))) as source:
                storage_array = np.asarray(ImageOps.exif_transpose(source).convert("RGB"))
        except (IdentityOcrError, UnidentifiedImageError, OSError, ValueError):
            storage_array = None
    _, image_array, processing = normalize_identity_image(
        data_url,
        encode_result=False,
    )
    try:
        oriented, lines, degrees = _orient_with_ocr(image_array, side)
        joined = "\n".join(_plain(line.text) for line in lines)
        lto_template_pass = bool(
            "LAND TRANSPORTATION OFFICE" in joined
            or "DRIVER'S LICENSE" in joined
            or "DRIVERS LICENSE" in joined
        )
        if lto_template_pass:
            template_started = time.monotonic()
            template_lines = _recognize_lto_template_zones(oriented, side)
            before_merge = len(lines)
            lines = _merge_spatial_ocr_lines(lines, template_lines)
            try:
                import logger as app_logger
                app_logger.info(
                    "LTO template OCR side=%s base_lines=%s zone_lines=%s merged_lines=%s elapsed_ms=%s",
                    side, before_merge, len(template_lines), len(lines),
                    round((time.monotonic() - template_started) * 1000),
                )
            except Exception:
                pass
    except IdentityOcrError:
        raise
    except Exception as exc:
        raise IdentityOcrError(f"Text recognition failed on the {side} image.") from exc

    processing["rotation_degrees"] = degrees
    processing["template_layout"] = "ph_lto_public_specimen" if lto_template_pass else "generic"
    detected_side, side_confidence = _detect_document_side(lines, oriented)
    normalized_array = oriented
    if storage_array is not None:
        import numpy as np
        turns_by_degrees = {0: 0, 90: 3, 180: 2, 270: 1}
        storage_turns = turns_by_degrees.get(degrees, 0)
        normalized_array = (
            np.rot90(storage_array, storage_turns).copy()
            if storage_turns else storage_array
        )
        processing["stored_width"] = int(normalized_array.shape[1])
        processing["stored_height"] = int(normalized_array.shape[0])
    try:
        import logger as app_logger
        average_confidence = sum(line.confidence for line in lines) / len(lines) if lines else 0.0
        app_logger.info(
            "Identity OCR side=%s source=%sx%s processed=%sx%s crop=%s rotation=%s lines=%s avg_conf=%.3f detected_side=%s side_conf=%.3f elapsed_ms=%s",
            side,
            processing.get("source_width"), processing.get("source_height"),
            int(oriented.shape[1]), int(oriented.shape[0]), processing.get("cropped"),
            degrees, len(lines), average_confidence, detected_side, side_confidence,
            round((time.monotonic() - started) * 1000),
        )
    except Exception:
        pass
    normalized = "data:image/png;base64," + base64.b64encode(
        _encode_png(normalized_array)
    ).decode("ascii")
    return {
        "lines": lines,
        "normalized": normalized,
        "processing": processing,
        "detected_side": detected_side,
        "side_confidence": side_confidence,
    }


def _label_value(lines: list[OcrLine], field: str) -> tuple[str, float]:
    labels = LABELS[field]
    for index, line in enumerate(lines):
        plain = _plain(line.text)
        for label in labels:
            match = re.search(rf"(?:^|\b){label}\b\s*[:#./-]*\s*(.*)$", plain, re.IGNORECASE)
            if not match:
                continue
            raw_match = re.search(
                rf"(?:^|\b){label}\b\s*[:#./-]*\s*(.*)$", line.text, re.IGNORECASE
            )
            value = _clean_value(raw_match.group(1) if raw_match else match.group(1))
            if not value and line.box:
                spatial_value, spatial_confidence = _spatial_value(lines, index)
                if spatial_value:
                    return spatial_value, spatial_confidence
            if not value and index + 1 < len(lines):
                candidate = _clean_value(lines[index + 1].text)
                if candidate and not _is_identity_label_text(candidate):
                    return candidate, min(line.confidence, lines[index + 1].confidence)
            if value:
                return value, line.confidence

    # OCR often introduces one-character errors in small labels. Fuzzy matching
    # is restricted to known field names and never guesses the value itself.
    from difflib import SequenceMatcher

    aliases = FUZZY_LABEL_ALIASES[field]
    normalized_aliases = [re.sub(r"[^A-Z0-9]", "", _plain(alias)) for alias in aliases]
    for index, line in enumerate(lines):
        parts = re.split(r"\s*[:|]\s*", line.text, maxsplit=1)
        label_text = parts[0]
        normalized = re.sub(r"[^A-Z0-9]", "", _plain(label_text))
        if not normalized or len(normalized) > 28:
            continue
        if not any(SequenceMatcher(None, normalized, alias).ratio() >= 0.84 for alias in normalized_aliases):
            continue
        inline = _clean_value(parts[1]) if len(parts) == 2 else ""
        if inline and not _is_identity_label_text(inline):
            return inline, line.confidence
        if line.box:
            spatial_value, spatial_confidence = _spatial_value(lines, index)
            if spatial_value:
                return spatial_value, spatial_confidence
        if index + 1 < len(lines):
            candidate = _clean_value(lines[index + 1].text)
            if candidate and not _is_identity_label_text(candidate):
                return candidate, min(line.confidence, lines[index + 1].confidence)
    return "", 0.0


def _spatial_value(lines: list[OcrLine], label_index: int) -> tuple[str, float]:
    """Find the nearest non-label OCR value to the right or below a label."""
    label = lines[label_index]
    if not label.box:
        return "", 0.0
    label_x1 = min(point[0] for point in label.box)
    label_y1 = min(point[1] for point in label.box)
    label_x2 = max(point[0] for point in label.box)
    label_y2 = max(point[1] for point in label.box)
    label_height = max(1.0, label_y2 - label_y1)
    label_center_x = (label_x1 + label_x2) / 2
    candidates = []
    for index, candidate in enumerate(lines):
        if index == label_index or not candidate.box or _is_identity_label_text(candidate.text):
            continue
        x1 = min(point[0] for point in candidate.box)
        y1 = min(point[1] for point in candidate.box)
        x2 = max(point[0] for point in candidate.box)
        y2 = max(point[1] for point in candidate.box)
        vertical_overlap = max(0.0, min(label_y2, y2) - max(label_y1, y1))
        if x1 >= label_x2 - 2 and vertical_overlap >= label_height * 0.35:
            candidates.append((x1 - label_x2, candidate))
            continue
        candidate_center_x = (x1 + x2) / 2
        if y1 >= label_y2 - 2 and y1 - label_y2 <= label_height * 3.5:
            if abs(candidate_center_x - label_center_x) <= max(label_x2 - label_x1, x2 - x1):
                candidates.append((1000 + y1 - label_y2, candidate))
    if not candidates:
        return "", 0.0
    _, best = min(candidates, key=lambda item: item[0])
    return _clean_value(best.text), min(label.confidence, best.confidence)


def _is_identity_label_text(value: str) -> bool:
    from difflib import SequenceMatcher

    plain = re.sub(r"[^A-Z0-9]", "", _plain(value))
    known = {
        "LASTNAME", "SURNAME", "FIRSTNAME", "FIRETNAME", "GIVENNAME",
        "MIDDLENAME", "NATIONALITY", "SEX", "DATEOFBIRTH", "BIRTHDATE",
        "WEIGHTKG", "HEIGHTM", "ADDRESS", "LICENSENO", "LICENCENO",
        "EXPIRATIONDATE", "EXPIRYDATE", "AGENCYCODE", "CADE", "CODE", "BLOODTYPE",
        "EYESCOLOR", "CONDITIONS", "FULLNAME", "IDNUMBER", "DOCUMENTNUMBER",
        "ACRNUMBER", "ACRICARDNUMBER", "REGISTRATIONNUMBER", "VISATYPE",
        "IMMIGRATIONSTATUS", "VALIDUNTIL", "PLACEOFBIRTH", "DATEOFISSUE",
        "ISSUEDBY", "AUTHORITY", "CATEGORIES",
    }
    if plain in known:
        return True
    aliases = tuple(known) + tuple(FUZZY_NORMALIZED_ALIASES)
    if plain in aliases:
        return True
    if not 4 <= len(plain) <= 32:
        plain_match = False
    else:
        plain_match = any(
            abs(len(plain) - len(alias)) <= 4
            and SequenceMatcher(None, plain, alias).ratio() >= 0.76
            for alias in aliases
        )
    if plain_match:
        return True
    words = re.findall(r"[A-Z0-9]+", _plain(value))
    windows = {
        "".join(words[start:start + size])
        for size in (1, 2, 3)
        for start in range(max(0, len(words) - size + 1))
    }
    return any(
        abs(len(window) - len(alias)) <= 3
        and SequenceMatcher(None, window, alias).ratio() >= 0.78
        for window in windows
        for alias in aliases
    )


def _is_plausible_field_value(field: str, value: str) -> bool:
    """Reject labels and structurally impossible values before autofill."""
    cleaned = _clean_value(value)
    if not cleaned or _is_identity_label_text(cleaned):
        return False
    plain = _plain(cleaned)
    if field in {"first_name", "last_name", "full_name"}:
        if re.search(r"\d", cleaned) or len(cleaned) > 90:
            return False
        letters = sum(character.isalpha() for character in cleaned)
        return letters >= 2 and letters / max(1, len(cleaned)) >= 0.55
    if field == "id_number":
        compact = re.sub(r"[\s.-]", "", plain)
        return 4 <= len(compact) <= 32 and any(character.isdigit() for character in compact)
    if field == "nationality":
        return not re.search(r"\d", cleaned) and len(cleaned) <= 40
    if field == "gender":
        return plain[:1] in {"F", "M", "X"}
    if field == "address":
        return len(cleaned) >= 5
    return True


def _find_fuzzy_label(lines: list[OcrLine], candidates: tuple[str, ...]) -> int | None:
    from difflib import SequenceMatcher

    normalized_candidates = [re.sub(r"[^A-Z0-9]", "", _plain(item)) for item in candidates]
    for index, line in enumerate(lines):
        normalized = re.sub(r"[^A-Z0-9]", "", _plain(line.text))
        words = re.findall(r"[A-Z0-9]+", _plain(line.text))
        windows = {
            "".join(words[start:start + size])
            for size in (1, 2, 3, 4)
            for start in range(max(0, len(words) - size + 1))
        }
        if any(
            normalized == candidate
            or SequenceMatcher(None, normalized, candidate).ratio() >= 0.76
            or any(
                abs(len(window) - len(candidate)) <= 3
                and SequenceMatcher(None, window, candidate).ratio() >= 0.76
                for window in windows
            )
            for candidate in normalized_candidates
        ):
            return index
    return None


def _block_values(lines: list[OcrLine], label_indices: list[int], stop_index: int | None) -> list[OcrLine]:
    if not label_indices:
        return []
    start = max(label_indices) + 1
    end = stop_index if stop_index is not None and stop_index > start else min(len(lines), start + len(label_indices) + 8)
    return [line for line in lines[start:end] if not _is_identity_label_text(line.text)]


def _recover_lto_name_row(
    lines: list[OcrLine], start_index: int, stop_index: int
) -> list[OcrLine]:
    """Recover the LTO surname/given/middle value row from OCR geometry."""
    excluded = (
        "REPUBLIC", "PHILIPPINES", "DEPARTMENT", "TRANSPORTATION",
        "OFFICE", "DRIVER", "LICENSE", "LICENCE",
    )
    candidates = [
        line for line in lines[max(0, start_index):max(start_index, stop_index)]
        if _is_plausible_field_value("first_name", line.text)
        and not any(marker in _plain(line.text) for marker in excluded)
    ]
    boxed = [line for line in candidates if line.box]
    if boxed:
        rows: list[list[OcrLine]] = []
        for line in sorted(
            boxed,
            key=lambda item: (
                sum(point[1] for point in item.box or ()) / max(1, len(item.box or ())),
                min(point[0] for point in item.box or ((0, 0),)),
            ),
        ):
            center_y = sum(point[1] for point in line.box or ()) / max(1, len(line.box or ()))
            height = max(point[1] for point in line.box or ()) - min(point[1] for point in line.box or ())
            matched_row = None
            for row in rows:
                reference = row[0]
                reference_y = sum(point[1] for point in reference.box or ()) / max(1, len(reference.box or ()))
                reference_height = max(point[1] for point in reference.box or ()) - min(point[1] for point in reference.box or ())
                if abs(center_y - reference_y) <= max(8.0, height, reference_height) * 0.8:
                    matched_row = row
                    break
            (matched_row if matched_row is not None else rows.append([line]))
            if matched_row is not None:
                matched_row.append(line)
        usable_rows = [row for row in rows if 2 <= len(row) <= 4]
        if usable_rows:
            chosen = usable_rows[-1]
            return sorted(chosen, key=lambda item: min(point[0] for point in item.box or ((0, 0),)))[:3]
    return candidates[-3:] if len(candidates) >= 3 else candidates


def _parse_philippine_driver_license(lines: list[OcrLine]) -> tuple[dict, dict, list[str]]:
    """Parse the columnar LTO card layout where labels precede value rows."""
    joined = "\n".join(_plain(line.text) for line in lines)
    if "LAND TRANSPORTATION OFFICE" not in joined and "DRIVER'S LICENSE" not in joined and "DRIVERS LICENSE" not in joined:
        return {}, {}, []

    fields = {"id_type": "Philippine Driver's License"}
    confidences = {"id_type": sum(line.confidence for line in lines) / max(1, len(lines))}
    warnings = []

    last_index = _find_fuzzy_label(lines, ("Last Name", "Surname"))
    first_index = _find_fuzzy_label(lines, ("First Name", "Given Name"))
    middle_index = _find_fuzzy_label(lines, ("Middle Name",))
    nationality_index = _find_fuzzy_label(lines, ("Nationality",))
    name_indices = [index for index in (last_index, first_index, middle_index) if index is not None]
    name_values = _block_values(lines, name_indices, nationality_index)
    combined_name = next(
        (
            value for value in name_values
            if "," in value.text and _is_plausible_field_value("full_name", value.text)
        ),
        None,
    )
    if combined_name is not None:
        surname, given_and_middle = combined_name.text.split(",", 1)
        if (
            _is_plausible_field_value("last_name", surname)
            and _is_plausible_field_value("first_name", given_and_middle)
        ):
            fields["last_name"] = _title_name(surname)
            fields["first_name"] = _title_name(given_and_middle)
            confidences["last_name"] = combined_name.confidence
            confidences["first_name"] = combined_name.confidence
    spatial_last = _spatial_value(lines, last_index) if last_index is not None else ("", 0.0)
    spatial_first = _spatial_value(lines, first_index) if first_index is not None else ("", 0.0)
    spatial_middle = _spatial_value(lines, middle_index) if middle_index is not None else ("", 0.0)
    if spatial_last[0] and spatial_first[0] and spatial_last[0] != spatial_first[0]:
        spatial_names = [spatial_first[0]]
        if spatial_middle[0] and spatial_middle[0] != spatial_first[0]:
            spatial_names.append(spatial_middle[0])
        if not any(_is_identity_label_text(value) or re.search(r"\d", value) for value in [spatial_last[0], *spatial_names]):
            fields["last_name"] = _title_name(spatial_last[0])
            fields["first_name"] = _title_name(" ".join(spatial_names))
            confidences["last_name"] = spatial_last[1]
            confidences["first_name"] = min(spatial_first[1], spatial_middle[1] or 1.0)
    if last_index is not None and first_index is not None and len(name_values) >= 2:
        fallback_last = name_values[0].text
        given_parts = [name_values[1].text]
        if middle_index is not None and len(name_values) >= 3:
            given_parts.append(name_values[2].text)
        fallback_first = " ".join(given_parts)
        if _is_plausible_field_value("last_name", fallback_last):
            fields.setdefault("last_name", _title_name(fallback_last))
            confidences.setdefault("last_name", min(lines[last_index].confidence, name_values[0].confidence))
        if _is_plausible_field_value("first_name", fallback_first):
            fields.setdefault("first_name", _title_name(fallback_first))
            confidences.setdefault("first_name", min(
                lines[first_index].confidence,
                *(value.confidence for value in name_values[1:len(given_parts) + 1]),
            ))
    if not fields.get("first_name") or not fields.get("last_name"):
        header_index = max(
            (index for index, line in enumerate(lines) if "DRIVER" in _plain(line.text) and "LICEN" in _plain(line.text)),
            default=-1,
        )
        recovery_start = max(name_indices) + 1 if name_indices else header_index + 1
        recovery_stop = nationality_index if nationality_index is not None else min(len(lines), recovery_start + 10)
        recovered_names = _recover_lto_name_row(lines, recovery_start, recovery_stop)
        if len(recovered_names) >= 2:
            recovered_last = recovered_names[0]
            recovered_first = recovered_names[1]
            recovered_middle = recovered_names[2] if len(recovered_names) >= 3 else None
            fields["last_name"] = _title_name(recovered_last.text)
            fields["first_name"] = _title_name(" ".join(
                value.text for value in (recovered_first, recovered_middle) if value is not None
            ))
            confidences["last_name"] = recovered_last.confidence
            confidences["first_name"] = min(
                value.confidence for value in (recovered_first, recovered_middle) if value is not None
            )

    sex_index = _find_fuzzy_label(lines, ("Sex",))
    birth_index = _find_fuzzy_label(lines, ("Date of Birth", "Birth Date"))
    weight_index = _find_fuzzy_label(lines, ("Weight kg", "Weight (kg)"))
    height_index = _find_fuzzy_label(lines, ("Height m", "Height(m)"))
    address_index = _find_fuzzy_label(lines, ("Address",))
    detail_indices = [index for index in (nationality_index, sex_index, birth_index, weight_index, height_index) if index is not None]
    detail_values = _block_values(lines, detail_indices, address_index)
    if nationality_index is not None and detail_values:
        nationality_code = re.sub(r"[^A-Z]", "", _plain(detail_values[0].text))[:3]
        fields["nationality"] = COUNTRY_NAMES.get(nationality_code, _title_name(detail_values[0].text))
        confidences["nationality"] = min(lines[nationality_index].confidence, detail_values[0].confidence)
    if sex_index is not None and len(detail_values) >= 2:
        sex = _plain(detail_values[1].text)
        fields["gender"] = "female" if sex.startswith("F") else "male" if sex.startswith("M") else ""
        confidences["gender"] = min(lines[sex_index].confidence, detail_values[1].confidence)
    if birth_index is not None and len(detail_values) >= 3:
        birth_date = _parse_date(detail_values[2].text)
        if birth_date:
            fields["date_of_birth"] = birth_date
            confidences["date_of_birth"] = min(lines[birth_index].confidence, detail_values[2].confidence)

    license_index = _find_fuzzy_label(lines, ("License No", "Licence No", "License Number"))
    expiry_index = _find_fuzzy_label(lines, ("Expiration Date", "Expiry Date"))
    agency_index = _find_fuzzy_label(lines, ("Agency Code", "Code", "Cade"))
    license_indices = [index for index in (license_index, expiry_index) if index is not None]
    license_values = _block_values(lines, license_indices, agency_index)
    spatial_license = _spatial_value(lines, license_index) if license_index is not None else ("", 0.0)
    spatial_expiry = _spatial_value(lines, expiry_index) if expiry_index is not None else ("", 0.0)
    if spatial_license[0]:
        candidate = _clean_value(spatial_license[0]).upper()
        if re.fullmatch(r"[A-Z0-9]{1,4}(?:-[A-Z0-9]{2,8}){1,3}", candidate):
            fields["id_number"] = candidate
            confidences["id_number"] = spatial_license[1]
    if spatial_expiry[0]:
        expiry_date = _parse_date(spatial_expiry[0])
        if expiry_date:
            fields["id_expiry_date"] = expiry_date
            confidences["id_expiry_date"] = spatial_expiry[1]
    if license_index is not None and license_values:
        candidate = _clean_value(license_values[0].text).upper()
        if "id_number" not in fields and re.fullmatch(r"[A-Z0-9]{1,4}(?:-[A-Z0-9]{2,8}){1,3}", candidate):
            fields["id_number"] = candidate
            confidences["id_number"] = min(lines[license_index].confidence, license_values[0].confidence)
    if "id_expiry_date" not in fields and expiry_index is not None and len(license_values) >= 2:
        expiry_date = _parse_date(license_values[1].text)
        if expiry_date:
            fields["id_expiry_date"] = expiry_date
            confidences["id_expiry_date"] = min(lines[expiry_index].confidence, license_values[1].confidence)

    # Final LTO semantic recovery does not depend on imperfect printed labels.
    today = date.today()
    discovered_dates = []
    for line in lines:
        compact = re.sub(r"\s+", "", _plain(line.text))
        if "id_number" not in fields and re.fullmatch(r"[A-Z]\d{2}-\d{2}-\d{6}", compact):
            fields["id_number"] = compact
            confidences["id_number"] = line.confidence
        parsed_date = _parse_date(line.text)
        if parsed_date:
            discovered_dates.append((date.fromisoformat(parsed_date), line.confidence))
    if "date_of_birth" not in fields:
        birth_candidates = [
            item for item in discovered_dates
            if 16 <= (today - item[0]).days / 365.2425 <= 110
        ]
        if birth_candidates:
            birth, confidence = max(birth_candidates, key=lambda item: item[0])
            fields["date_of_birth"] = birth.isoformat()
            confidences["date_of_birth"] = confidence
    if "id_expiry_date" not in fields:
        expiry_candidates = [item for item in discovered_dates if item[0] > today]
        if expiry_candidates:
            expiry, confidence = max(expiry_candidates, key=lambda item: item[0])
            fields["id_expiry_date"] = expiry.isoformat()
            confidences["id_expiry_date"] = confidence

    if address_index is not None:
        stop = min(
            [index for index in (license_index, expiry_index, agency_index) if index is not None and index > address_index],
            default=None,
        )
        address_values = _block_values(lines, [address_index], stop)
        if address_values:
            fields["address"] = " ".join(value.text for value in address_values)
            confidences["address"] = min(lines[address_index].confidence, *(value.confidence for value in address_values))

    fields = {key: value for key, value in fields.items() if value}
    return fields, confidences, warnings


def _parse_philippine_acr_card(lines: list[OcrLine]) -> tuple[dict, dict, list[str]]:
    """Parse the variable-layout Philippine Bureau of Immigration ACR I-Card."""
    joined = "\n".join(_plain(line.text) for line in lines)
    compact = re.sub(r"[^A-Z0-9]", "", joined)
    if not (
        "ACRICARD" in compact
        or "ALIENCERTIFICATEOFREGISTRATION" in compact
        or ("BUREAUOFIMMIGRATION" in compact and ("ALIEN" in joined or "ACR" in joined))
    ):
        return {}, {}, []

    average = sum(line.confidence for line in lines) / max(1, len(lines))
    fields = {"id_type": "Philippine ACR I-Card"}
    confidences = {"id_type": average}
    warnings = []

    full_name, name_confidence = _label_value(lines, "full_name")
    if full_name and "," in full_name and _is_plausible_field_value("full_name", full_name):
        surname, given = full_name.split(",", 1)
        if _is_plausible_field_value("last_name", surname):
            fields["last_name"] = _title_name(surname)
            confidences["last_name"] = name_confidence
        if _is_plausible_field_value("first_name", given):
            fields["first_name"] = _title_name(given)
            confidences["first_name"] = name_confidence

    for field in ("first_name", "last_name", "id_number", "nationality", "gender", "address"):
        if fields.get(field):
            continue
        value, confidence = _label_value(lines, field)
        if not value or not _is_plausible_field_value(field, value):
            continue
        if field in {"first_name", "last_name"}:
            value = _title_name(value)
        elif field == "nationality":
            code = re.sub(r"[^A-Z]", "", _plain(value))[:3]
            value = COUNTRY_NAMES.get(code, _title_name(value))
        elif field == "gender":
            value = "female" if _plain(value).startswith("F") else "male" if _plain(value).startswith("M") else ""
        if value:
            fields[field] = value
            confidences[field] = confidence

    if not fields.get("id_number"):
        for line in lines:
            line_compact = re.sub(r"[^A-Z0-9]", "", _plain(line.text))
            match = re.search(r"(?:ACR|CRN|SSRN)(?:NO|NUMBER)?([A-Z]{0,3}\d{6,14})$", line_compact)
            if not match and re.fullmatch(r"[A-Z]{1,3}\d{7,14}", line_compact):
                match = re.match(r"(.+)", line_compact)
            if match:
                fields["id_number"] = match.group(1)
                confidences["id_number"] = line.confidence
                break

    discovered_dates = []
    for line in lines:
        parsed_date = _parse_date(line.text)
        if parsed_date:
            discovered_dates.append((date.fromisoformat(parsed_date), line.confidence))
    today = date.today()
    for field, predicate, chooser in (
        ("date_of_birth", lambda value: 0 <= (today - value).days / 365.2425 <= 120, min),
        ("id_expiry_date", lambda value: value >= date(today.year - 10, 1, 1), max),
    ):
        raw_value, confidence = _label_value(lines, field)
        parsed_value = _parse_date(raw_value) if raw_value else ""
        if parsed_value:
            fields[field] = parsed_value
            confidences[field] = confidence
            continue
        candidates = [item for item in discovered_dates if predicate(item[0])]
        if candidates:
            chosen = chooser(candidates, key=lambda item: item[0])
            fields[field] = chosen[0].isoformat()
            confidences[field] = chosen[1]

    return {key: value for key, value in fields.items() if value}, confidences, warnings


def _numbered_value(lines: list[OcrLine], number: str) -> tuple[str, float]:
    """Read a numbered Swiss licence field without treating dates as labels."""
    pattern = re.compile(
        rf"^\s*{re.escape(number)}\s*[.)]?\s*[:\-]?\s*(.+?)\s*$",
        re.IGNORECASE,
    )
    for index, line in enumerate(lines):
        match = pattern.match(line.text)
        if not match:
            continue
        value = _clean_value(match.group(1))
        if value:
            return value, line.confidence
        if index + 1 < len(lines):
            candidate = _clean_value(lines[index + 1].text)
            if candidate and not re.match(
                r"^\s*(?:[1-9]|4[abc])\s*[.)]", candidate, re.IGNORECASE
            ):
                return candidate, min(line.confidence, lines[index + 1].confidence)
    return "", 0.0


def _parse_swiss_driving_licence(lines: list[OcrLine]) -> tuple[dict, dict, list[str]]:
    """Parse the numbered fields defined for the Swiss credit-card licence."""
    joined = "\n".join(_plain(line.text) for line in lines)
    markers = (
        "FUHRERAUSWEIS", "PERMIS DE CONDUIRE", "LICENZA DI CONDURRE",
        "DRIVING LICENCE", "SCHWEIZERISCHE EIDGENOSSENSCHAFT",
        "CONFEDERATION SUISSE", "CONFEDERAZIONE SVIZZERA",
    )
    if not any(marker in joined for marker in markers):
        return {}, {}, []

    average = sum(line.confidence for line in lines) / max(1, len(lines))
    fields = {"id_type": "Swiss Driving Licence", "nationality": "Switzerland"}
    confidences = {"id_type": average, "nationality": average}
    for number, field in (("1", "last_name"), ("2", "first_name"), ("5", "id_number")):
        value, confidence = _numbered_value(lines, number)
        if value:
            fields[field] = _title_name(value) if field.endswith("name") else value.upper()
            confidences[field] = confidence
    birth, confidence = _numbered_value(lines, "3")
    if birth:
        parsed = _parse_date(birth)
        if parsed:
            fields["date_of_birth"] = parsed
            confidences["date_of_birth"] = confidence
    expiry, confidence = _numbered_value(lines, "4b")
    if expiry:
        parsed = _parse_date(expiry)
        if parsed:
            fields["id_expiry_date"] = parsed
            confidences["id_expiry_date"] = confidence
    return fields, confidences, []


def _parse_date(value: str, *, mrz: bool = False) -> str:
    text = _plain(value)
    if mrz and re.fullmatch(r"\d{6}", text):
        year, month, day = int(text[:2]), int(text[2:4]), int(text[4:6])
        today = date.today()
        candidates = []
        for century in (1900, 2000):
            try:
                candidate = date(century + year, month, day)
            except ValueError:
                continue
            age = (today - candidate).days / 365.2425
            if 0 <= age <= 120:
                candidates.append(candidate)
        if candidates:
            return max(candidates).isoformat()
        return ""

    month_names = {
        "JAN": 1, "FEB": 2, "MAR": 3, "APR": 4, "MAY": 5, "JUN": 6,
        "JUL": 7, "AUG": 8, "SEP": 9, "SEPT": 9, "OCT": 10, "NOV": 11, "DEC": 12,
    }
    named = re.search(r"\b(\d{1,2})\s+([A-Z]{3,4})\s+(\d{4})\b", text)
    if named and named.group(2) in month_names:
        try:
            return date(int(named.group(3)), month_names[named.group(2)], int(named.group(1))).isoformat()
        except ValueError:
            return ""
    named = re.search(r"\b([A-Z]{3,4})\s+(\d{1,2})[,]?\s+(\d{4})\b", text)
    if named and named.group(1) in month_names:
        try:
            return date(int(named.group(3)), month_names[named.group(1)], int(named.group(2))).isoformat()
        except ValueError:
            return ""

    iso = re.search(r"\b(19\d{2}|20\d{2})[./-](\d{1,2})[./-](\d{1,2})\b", text)
    if iso:
        try:
            return date(int(iso.group(1)), int(iso.group(2)), int(iso.group(3))).isoformat()
        except ValueError:
            return ""

    numeric = re.search(r"\b(\d{1,2})[./-](\d{1,2})[./-](19\d{2}|20\d{2})\b", text)
    if numeric:
        first, second, year = map(int, numeric.groups())
        if first <= 12 and second <= 12:
            return ""  # Ambiguous international date: require human confirmation.
        day, month = (first, second) if first > 12 else (second, first)
        try:
            return date(year, month, day).isoformat()
        except ValueError:
            return ""
    return ""


def _mrz_check(value: str, check: str) -> bool:
    values = {str(number): number for number in range(10)}
    values.update({chr(code): code - 55 for code in range(ord("A"), ord("Z") + 1)})
    values["<"] = 0
    if check not in "0123456789" or any(char not in values for char in value):
        return False
    weights = (7, 3, 1)
    return str(sum(values[char] * weights[index % 3] for index, char in enumerate(value)) % 10) == check


def _mrz_line(value: str) -> str:
    return re.sub(r"[^A-Z0-9<]", "", _plain(value).replace(" ", ""))


def _parse_mrz(lines: list[OcrLine]) -> tuple[dict, dict, list[str]]:
    candidates = [(line, _mrz_line(line.text)) for line in lines]
    candidates = [(line, value) for line, value in candidates if len(value) >= 28 and "<" in value]
    warnings = []

    for index in range(len(candidates) - 1):
        first_line, first = candidates[index]
        second_line, second = candidates[index + 1]
        if first[:1] not in {"P", "V"} or len(first) < 36 or len(second) < 36:
            continue
        first = first.ljust(44, "<")[:44]
        second = second.ljust(44, "<")[:44]
        number_valid = _mrz_check(second[0:9], second[9])
        birth_valid = _mrz_check(second[13:19], second[19])
        expiry_valid = _mrz_check(second[21:27], second[27])
        if sum((number_valid, birth_valid, expiry_valid)) < 2:
            continue
        names = first[5:].split("<<", 1)
        surname = _title_name(names[0])
        given = _title_name(names[1] if len(names) > 1 else "")
        confidence = min(first_line.confidence, second_line.confidence)
        fields = {
            "first_name": given,
            "last_name": surname,
            "nationality": COUNTRY_NAMES.get(second[10:13], second[10:13].replace("<", "")),
            "gender": {"M": "male", "F": "female", "X": "non_binary"}.get(second[20], ""),
            "id_type": "Passport" if first.startswith("P") else "Visa",
        }
        if number_valid:
            fields["id_number"] = second[:9].replace("<", "").strip()
        else:
            warnings.append("The MRZ document number check failed; confirm it manually.")
        if birth_valid:
            fields["date_of_birth"] = _parse_date(second[13:19], mrz=True)
        else:
            warnings.append("The MRZ birth date check failed; confirm it manually.")
        expiry = _parse_mrz_expiry(second[21:27]) if expiry_valid else ""
        if expiry:
            fields["id_expiry_date"] = expiry
        elif not expiry_valid:
            warnings.append("The MRZ expiry date check failed; confirm it manually.")
        confidences = {key: confidence for key, value in fields.items() if value}
        return fields, confidences, warnings

    for index in range(len(candidates) - 2):
        first_line, first = candidates[index]
        second_line, second = candidates[index + 1]
        third_line, third = candidates[index + 2]
        if not first.startswith("I") or min(len(first), len(second), len(third)) < 28:
            continue
        first = first.ljust(30, "<")[:30]
        second = second.ljust(30, "<")[:30]
        third = third.ljust(30, "<")[:30]
        number_valid = _mrz_check(first[5:14], first[14])
        birth_valid = _mrz_check(second[0:6], second[6])
        expiry_valid = _mrz_check(second[8:14], second[14])
        if sum((number_valid, birth_valid, expiry_valid)) < 2:
            continue
        names = third.split("<<", 1)
        confidence = min(first_line.confidence, second_line.confidence, third_line.confidence)
        fields = {
            "first_name": _title_name(names[1] if len(names) > 1 else ""),
            "last_name": _title_name(names[0]),
            "nationality": COUNTRY_NAMES.get(second[15:18], second[15:18].replace("<", "")),
            "gender": {"M": "male", "F": "female", "X": "non_binary"}.get(second[7], ""),
            "id_type": "National ID",
        }
        if number_valid:
            fields["id_number"] = first[5:14].replace("<", "").strip()
        else:
            warnings.append("The MRZ document number check failed; confirm it manually.")
        if birth_valid:
            fields["date_of_birth"] = _parse_date(second[0:6], mrz=True)
        else:
            warnings.append("The MRZ birth date check failed; confirm it manually.")
        expiry = _parse_mrz_expiry(second[8:14]) if expiry_valid else ""
        if expiry:
            fields["id_expiry_date"] = expiry
        elif not expiry_valid:
            warnings.append("The MRZ expiry date check failed; confirm it manually.")
        confidences = {key: confidence for key, value in fields.items() if value}
        return fields, confidences, warnings

    return {}, {}, warnings


def _parse_mrz_expiry(value: str) -> str:
    if not re.fullmatch(r"\d{6}", value):
        return ""
    year, month, day = int(value[:2]), int(value[2:4]), int(value[4:6])
    today = date.today()
    candidates = []
    for century in (2000, 2100):
        try:
            candidate = date(century + year, month, day)
        except ValueError:
            continue
        if candidate >= date(today.year - 20, 1, 1):
            candidates.append(candidate)
    return min(candidates).isoformat() if candidates else ""


def _detect_document_type(lines: Iterable[OcrLine]) -> tuple[str, float]:
    line_list = list(lines)
    joined = "\n".join(_plain(line.text) for line in line_list)
    average = sum(line.confidence for line in line_list) / max(1, len(line_list))
    compact = re.sub(r"[^A-Z0-9]", "", joined)
    if (
        "ACRICARD" in compact
        or "ALIENCERTIFICATEOFREGISTRATION" in compact
        or ("BUREAUOFIMMIGRATION" in compact and ("ALIEN" in joined or "ACR" in joined))
    ):
        return "Philippine ACR I-Card", average
    rules = (
        ("Philippine National ID", ("PHILIPPINE IDENTIFICATION CARD", "PHILSYS", "PHILID", "PERSONAL SERIAL NUMBER")),
        ("Philippine Driver's License", ("LAND TRANSPORTATION OFFICE", "DRIVER'S LICENSE", "DRIVERS LICENSE")),
        ("Philippine ACR I-Card", ("ALIEN CERTIFICATE OF REGISTRATION", "ACR I-CARD", "ACR I CARD")),
        ("UMID", ("UNIFIED MULTI-PURPOSE ID", "UNIFIED MULTIPURPOSE ID", "UMID")),
        ("SSS ID", ("SOCIAL SECURITY SYSTEM", "SSS NUMBER", "SSS NO")),
        ("PRC ID", ("PROFESSIONAL REGULATION COMMISSION", "PRC ID")),
        ("Passport", ("PASSPORT", "PASSEPORT", "PASAPORTE")),
        ("Visa", (" VISA ", "VISA NO", "VISA NUMBER")),
        ("Swiss Driving Licence", ("FUHRERAUSWEIS", "PERMIS DE CONDUIRE", "LICENZA DI CONDURRE")),
        ("Swiss Residence Permit", ("AUFENTHALTSTITEL", "TITRE DE SEJOUR", "PERMESSO DI SOGGIORNO", "AUSLANDERAUSWEIS")),
        ("Swiss Identity Card", ("IDENTITATSKARTE", "CARTE D'IDENTITE SUISSE", "CARTA D'IDENTITA SVIZZERA", "SWISS IDENTITY CARD")),
        ("National ID", ("IDENTIFICATION CARD", "IDENTITY CARD", "NATIONAL ID")),
    )
    padded = f" {joined} "
    for document_type, markers in rules:
        if any(marker in padded for marker in markers):
            return document_type, average
    return "Identity document", average


def parse_identity_lines(lines: Iterable[OcrLine]) -> dict:
    """Extract reviewable client fields from recognized front/back lines."""
    line_list = list(lines)
    if not line_list:
        return {
            "fields": {}, "field_confidence": {}, "confidence": 0.0,
            "document_type": "Identity document",
            "warnings": ["No readable text was found. Retake the images in brighter, even light."],
        }

    fields, confidences, warnings = _parse_mrz(line_list)
    document_type, type_confidence = _detect_document_type(line_list)
    if document_type == "Philippine Driver's License":
        driver_fields, driver_confidences, driver_warnings = _parse_philippine_driver_license(line_list)
        fields.update({key: value for key, value in driver_fields.items() if value})
        confidences.update(driver_confidences)
        warnings.extend(driver_warnings)
    if document_type == "Philippine ACR I-Card":
        acr_fields, acr_confidences, acr_warnings = _parse_philippine_acr_card(line_list)
        fields.update({key: value for key, value in acr_fields.items() if value})
        confidences.update(acr_confidences)
        warnings.extend(acr_warnings)
    if document_type == "Swiss Driving Licence":
        swiss_fields, swiss_confidences, swiss_warnings = _parse_swiss_driving_licence(line_list)
        fields.update({key: value for key, value in swiss_fields.items() if value})
        confidences.update(swiss_confidences)
        warnings.extend(swiss_warnings)
    if document_type in {"Swiss Identity Card", "Swiss Residence Permit"}:
        fields["id_type"] = document_type
        confidences["id_type"] = type_confidence
    if document_type == "Swiss Identity Card":
        fields.setdefault("nationality", "Switzerland")
        confidences.setdefault("nationality", type_confidence)
    for candidate_field in ("first_name", "last_name", "id_number", "nationality", "gender", "address"):
        if fields.get(candidate_field) and not _is_plausible_field_value(candidate_field, fields[candidate_field]):
            fields.pop(candidate_field, None)
            confidences.pop(candidate_field, None)
    if fields.get("id_type"):
        document_type = fields["id_type"]
    else:
        fields["id_type"] = document_type
        confidences["id_type"] = type_confidence

    for field in ("first_name", "last_name", "id_number", "nationality", "gender", "address"):
        if fields.get(field):
            continue
        value, confidence = _label_value(line_list, field)
        if not value or not _is_plausible_field_value(field, value):
            continue
        if field in {"first_name", "last_name"}:
            value = _title_name(value)
        elif field == "gender":
            plain = _plain(value)
            value = "female" if plain.startswith("F") else "male" if plain.startswith("M") else ""
        elif field == "nationality":
            nationality_code = re.sub(r"[^A-Z]", "", _plain(value))[:3]
            value = COUNTRY_NAMES.get(nationality_code, _title_name(value))
        fields[field] = value
        confidences[field] = confidence

    if not fields.get("first_name") or not fields.get("last_name"):
        full_name, confidence = _label_value(line_list, "full_name")
        if full_name and "," in full_name and _is_plausible_field_value("full_name", full_name):
            surname, given = full_name.split(",", 1)
            fields.setdefault("last_name", _title_name(surname))
            fields.setdefault("first_name", _title_name(given))
            confidences.setdefault("last_name", confidence)
            confidences.setdefault("first_name", confidence)

    for field in ("date_of_birth", "id_expiry_date"):
        if fields.get(field):
            continue
        raw_value, confidence = _label_value(line_list, field)
        if raw_value:
            parsed = _parse_date(raw_value)
            if parsed:
                fields[field] = parsed
                confidences[field] = confidence
            elif re.search(r"\d", raw_value):
                warnings.append(f"The detected {field.replace('_', ' ')} is ambiguous; enter it manually.")

    fields = {key: value for key, value in fields.items() if value}
    for candidate_field in ("first_name", "last_name", "id_number", "nationality", "gender", "address"):
        if fields.get(candidate_field) and not _is_plausible_field_value(candidate_field, fields[candidate_field]):
            fields.pop(candidate_field, None)
            confidences.pop(candidate_field, None)
    confidences = {key: round(float(confidences.get(key, 0.0)), 3) for key in fields}
    useful_confidences = [value for key, value in confidences.items() if key != "id_type"]
    overall = sum(useful_confidences) / len(useful_confidences) if useful_confidences else 0.0
    if overall and overall < 0.80:
        warnings.append("Some recognized fields have low confidence. Review every value before saving.")
    if not fields.get("first_name") or not fields.get("last_name"):
        warnings.append("The full client name could not be confirmed automatically.")
    if not fields.get("id_number"):
        warnings.append("The document number could not be confirmed automatically.")

    try:
        import logger as app_logger
        app_logger.info(
            "Identity parse type=%s fields=%s overall_conf=%.3f warnings=%s lines=%s",
            document_type, ",".join(sorted(fields)), overall, len(warnings), len(line_list),
        )
    except Exception:
        pass

    return {
        "fields": fields,
        "field_confidence": confidences,
        "confidence": round(overall, 3),
        "document_type": document_type,
        "warnings": list(dict.fromkeys(warnings)),
    }


def scan_identity_images(front_data: str, back_data: str = "") -> dict:
    """OCR one or two identity-document sides and return reviewable fields."""
    front_result = recognize_side(front_data, "front")
    back_result = recognize_side(back_data, "back") if back_data else None
    swapped = bool(
        back_result
        and front_result["detected_side"] == "back"
        and back_result["detected_side"] == "front"
    )
    single_back = not back_result and front_result["detected_side"] == "back"
    semantic_front = None if single_back else (back_result if swapped else front_result)
    semantic_back = front_result if (swapped or single_back) else back_result

    def relabel(result, side):
        if not result:
            return []
        return [OcrLine(line.text, line.confidence, side, line.box) for line in result["lines"]]

    all_lines: list[OcrLine] = relabel(semantic_front, "front")
    all_lines.extend(relabel(semantic_back, "back"))
    normalized_images = {}
    if semantic_front:
        normalized_images["front"] = semantic_front["normalized"]
    if semantic_back:
        normalized_images["back"] = semantic_back["normalized"]

    parsed = parse_identity_lines(all_lines)
    if swapped:
        parsed["warnings"].insert(0, "Front and back were detected in reverse order and corrected automatically.")
    elif single_back:
        parsed["warnings"].insert(0, "This image appears to be the back side; it was relabeled as Back. Scan the front side too.")
    elif back_result and {
        front_result["detected_side"], back_result["detected_side"]
    } != {"front", "back"}:
        parsed["warnings"].append(
            "Front/back detection was uncertain; confirm the two saved side labels."
        )
    parsed["normalized_images"] = normalized_images
    parsed["profile_portrait"] = (
        extract_identity_portrait(
            normalized_images["front"],
            parsed.get("document_type", ""),
        )
        if normalized_images.get("front") else ""
    )
    parsed["recognized_line_count"] = len(all_lines)
    parsed["side_detection"] = {
        "front_input": front_result["detected_side"],
        "front_confidence": front_result["side_confidence"],
        "back_input": back_result["detected_side"] if back_result else "missing",
        "back_confidence": back_result["side_confidence"] if back_result else 0.0,
        "swapped": swapped,
        "single_reassigned": single_back,
    }
    parsed["image_processing"] = {}
    if semantic_front:
        parsed["image_processing"]["front"] = semantic_front["processing"]
    if semantic_back:
        parsed["image_processing"]["back"] = semantic_back["processing"]
    return parsed
