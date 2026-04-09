#!/usr/bin/env python3
"""Validate PPTX quality checks without requiring LibreOffice.

Usage:
    python validate_pptx.py output.pptx
"""

from __future__ import annotations

import argparse
import json
import re
import sys
import zipfile
from pathlib import Path

from pptx import Presentation


EMU_PER_INCH = 914400
EXPECTED_RATIO = 16 / 9
BOUNDARY_MAX_X = 10.0
BOUNDARY_MAX_Y = 5.625
PLACEHOLDER_RE = re.compile(r"(xxxx|lorem|ipsum|todo|입력해)", re.IGNORECASE)


def emu_to_inches(value: int) -> float:
    return round(value / EMU_PER_INCH, 4)


def hex_brightness(hex_color: str) -> int:
    """Return sum of R+G+B (0–765) for a 6-char hex color string."""
    h = hex_color.lstrip("#")
    if len(h) != 6:
        return -1
    try:
        r, g, b = int(h[0:2], 16), int(h[2:4], 16), int(h[4:6], 16)
        return r + g + b
    except ValueError:
        return -1


def shape_name(shape) -> str:
    return getattr(shape, "name", None) or f"shape-{shape.shape_id}"


def collect_text_and_fonts(shape, slide_index: int, out_texts: list, fonts: set[str]) -> None:
    if hasattr(shape, "has_text_frame") and shape.has_text_frame:
        for paragraph in shape.text_frame.paragraphs:
            for run in paragraph.runs:
                text = run.text or ""
                if text:
                    out_texts.append(
                        {
                            "slide": slide_index,
                            "shape": shape_name(shape),
                            "text": text,
                        }
                    )
                font_name = getattr(run.font, "name", None)
                if font_name:
                    fonts.add(font_name)

            if not paragraph.runs:
                text = paragraph.text or ""
                if text:
                    out_texts.append(
                        {
                            "slide": slide_index,
                            "shape": shape_name(shape),
                            "text": text,
                        }
                    )

    if shape.shape_type == 6:
        for child in shape.shapes:
            collect_text_and_fonts(child, slide_index, out_texts, fonts)


def collect_hyperlinks(shape, slide_index: int, out_links: list) -> None:
    if hasattr(shape, "has_text_frame") and shape.has_text_frame:
        for paragraph in shape.text_frame.paragraphs:
            for run in paragraph.runs:
                address = getattr(getattr(run, "hyperlink", None), "address", None)
                if address:
                    out_links.append(
                        {
                            "slide": slide_index,
                            "shape": shape_name(shape),
                            "address": address,
                        }
                    )

    click_action = getattr(shape, "click_action", None)
    hyperlink = getattr(click_action, "hyperlink", None) if click_action else None
    address = getattr(hyperlink, "address", None) if hyperlink else None
    if address:
        out_links.append(
            {
                "slide": slide_index,
                "shape": shape_name(shape),
                "address": address,
            }
        )

    if shape.shape_type == 6:
        for child in shape.shapes:
            collect_hyperlinks(child, slide_index, out_links)


def collect_boundary_warnings(shape, slide_index: int, out_warnings: list) -> None:
    try:
        x = emu_to_inches(shape.left)
        y = emu_to_inches(shape.top)
        w = emu_to_inches(shape.width)
        h = emu_to_inches(shape.height)
        if x + w > BOUNDARY_MAX_X or y + h > BOUNDARY_MAX_Y:
            out_warnings.append(
                {
                    "slide": slide_index,
                    "shape": shape_name(shape),
                    "x": x,
                    "y": y,
                    "w": w,
                    "h": h,
                    "max_x": BOUNDARY_MAX_X,
                    "max_y": BOUNDARY_MAX_Y,
                }
            )
    except Exception:
        pass

    if shape.shape_type == 6:
        for child in shape.shapes:
            collect_boundary_warnings(child, slide_index, out_warnings)


def _get_shape_fill_hex(shape) -> str | None:
    """Try to extract the solid fill color hex from a shape."""
    try:
        fmt = shape.fill
        if fmt.type is not None:
            fc = fmt.fore_color
            if fc and fc.type is not None:
                return str(fc.rgb)
    except Exception:
        pass
    return None


def collect_contrast_warnings(shape, slide_index: int, out_warnings: list) -> None:
    """Warn when light text sits on a light shape fill (both RGB sum > 600)."""
    fill_hex = _get_shape_fill_hex(shape)
    if fill_hex is None:
        fill_hex_val = -1
    else:
        fill_hex_val = hex_brightness(fill_hex)

    if hasattr(shape, "has_text_frame") and shape.has_text_frame:
        for paragraph in shape.text_frame.paragraphs:
            for run in paragraph.runs:
                font_color_hex = None
                try:
                    fc = run.font.color
                    if fc and fc.type is not None:
                        font_color_hex = str(fc.rgb)
                except Exception:
                    pass
                if font_color_hex is None:
                    continue
                text_bri = hex_brightness(font_color_hex)
                if text_bri > 600 and fill_hex_val > 600:
                    out_warnings.append(
                        {
                            "slide": slide_index,
                            "shape": shape_name(shape),
                            "text": (run.text or "")[:40],
                            "text_color": font_color_hex,
                            "fill_color": fill_hex,
                        }
                    )

    if shape.shape_type == 6:
        for child in shape.shapes:
            collect_contrast_warnings(child, slide_index, out_warnings)


def build_result() -> dict:
    return {
        "status": "pass",
        "file": None,
        "summary": {"pass": 0, "warn": 0, "fail": 0},
        "pass": [],
        "warn": [],
        "fail": [],
    }


def add_item(result: dict, level: str, check: str, message: str, details=None) -> None:
    item = {"check": check, "message": message}
    if details is not None:
        item["details"] = details
    result[level].append(item)
    result["summary"][level] += 1


def finalize_status(result: dict) -> None:
    if result["summary"]["fail"] > 0:
        result["status"] = "fail"
    elif result["summary"]["warn"] > 0:
        result["status"] = "warn"
    else:
        result["status"] = "pass"


def validate_pptx(path: Path) -> dict:
    result = build_result()
    result["file"] = str(path)

    if not path.exists():
        add_item(result, "fail", "file_exists", "PPTX file does not exist.")
        finalize_status(result)
        return result

    if path.suffix.lower() != ".pptx":
        add_item(result, "fail", "file_extension", "Input file must use the .pptx extension.")
        finalize_status(result)
        return result

    if not zipfile.is_zipfile(path):
        add_item(result, "fail", "zip_integrity", "Input file is not a valid PPTX/ZIP container.")
        finalize_status(result)
        return result

    try:
        with zipfile.ZipFile(path, "r") as zf:
            zf.testzip()
        add_item(result, "pass", "zip_integrity", "PPTX ZIP container opened successfully.")
    except Exception as exc:
        add_item(result, "fail", "zip_integrity", "PPTX ZIP container is corrupted.", {"error": str(exc)})
        finalize_status(result)
        return result

    try:
        presentation = Presentation(str(path))
        slide_count = len(presentation.slides)
        add_item(result, "pass", "open_pptx", "PPTX opened with python-pptx.", {"slide_count": slide_count})
    except Exception as exc:
        add_item(result, "fail", "open_pptx", "Failed to open PPTX with python-pptx.", {"error": str(exc)})
        finalize_status(result)
        return result

    width_in = emu_to_inches(presentation.slide_width)
    height_in = emu_to_inches(presentation.slide_height)
    ratio = presentation.slide_width / presentation.slide_height if presentation.slide_height else 0
    if abs(ratio - EXPECTED_RATIO) < 0.01:
        add_item(
            result,
            "pass",
            "slide_size",
            "Slide size matches 16:9.",
            {"width_in": width_in, "height_in": height_in, "ratio": round(ratio, 4)},
        )
    else:
        add_item(
            result,
            "fail",
            "slide_size",
            "Slide size does not match 16:9.",
            {"width_in": width_in, "height_in": height_in, "ratio": round(ratio, 4)},
        )

    add_item(result, "pass", "slide_count", "Slide count collected.", {"count": len(presentation.slides)})

    all_texts = []
    fonts: set[str] = set()
    placeholder_hits = []
    boundary_warnings = []
    contrast_warnings = []
    empty_slides = []
    hyperlinks = []

    for slide_index, slide in enumerate(presentation.slides, start=1):
        shapes = list(slide.shapes)
        if not shapes:
            empty_slides.append({"slide": slide_index})

        for shape in shapes:
            collect_text_and_fonts(shape, slide_index, all_texts, fonts)
            collect_boundary_warnings(shape, slide_index, boundary_warnings)
            collect_contrast_warnings(shape, slide_index, contrast_warnings)
            collect_hyperlinks(shape, slide_index, hyperlinks)

    for entry in all_texts:
        if PLACEHOLDER_RE.search(entry["text"]):
            placeholder_hits.append(entry)

    if placeholder_hits:
        add_item(
            result,
            "warn",
            "placeholder_text",
            "Placeholder-like text remains in the deck.",
            {"matches": placeholder_hits},
        )
    else:
        add_item(result, "pass", "placeholder_text", "No placeholder-like text found.")

    if boundary_warnings:
        add_item(
            result,
            "warn",
            "shape_bounds",
            "Some shapes exceed the recommended 10 x 5.625 content boundary.",
            {"shapes": boundary_warnings},
        )
    else:
        add_item(result, "pass", "shape_bounds", "All shapes stay within the recommended content boundary.")

    if contrast_warnings:
        add_item(
            result,
            "warn",
            "color_contrast",
            "Light text on light background detected (both RGB sum > 600).",
            {"shapes": contrast_warnings},
        )
    else:
        add_item(result, "pass", "color_contrast", "No low-contrast text detected.")

    if empty_slides:
        add_item(
            result,
            "warn",
            "empty_slides",
            "One or more slides do not contain shapes.",
            {"slides": empty_slides},
        )
    else:
        add_item(result, "pass", "empty_slides", "No empty slides found.")

    sorted_fonts = sorted(fonts)
    if len(sorted_fonts) > 3:
        add_item(
            result,
            "warn",
            "font_consistency",
            "More than 3 font families were detected.",
            {"fonts": sorted_fonts, "count": len(sorted_fonts)},
        )
    else:
        add_item(
            result,
            "pass",
            "font_consistency",
            "Font usage is within the allowed range.",
            {"fonts": sorted_fonts, "count": len(sorted_fonts)},
        )

    if hyperlinks:
        add_item(
            result,
            "pass",
            "source_hyperlinks",
            "At least one hyperlink was found.",
            {"hyperlinks": hyperlinks},
        )
    else:
        add_item(result, "warn", "source_hyperlinks", "No hyperlinks were found in the deck.")

    # ── Check A: object_object_check ────────────────────────────────────────
    try:
        object_object_hits = []
        for slide_index, slide in enumerate(presentation.slides, start=1):
            for shape in slide.shapes:
                if hasattr(shape, "has_text_frame") and shape.has_text_frame:
                    for paragraph in shape.text_frame.paragraphs:
                        for run in paragraph.runs:
                            if "[object Object]" in (run.text or ""):
                                object_object_hits.append(
                                    {"slide": slide_index, "shape": shape_name(shape), "text": (run.text or "")[:80]}
                                )
        if object_object_hits:
            add_item(
                result,
                "fail",
                "object_object_check",
                "Literal '[object Object]' string found in slide text.",
                {"matches": object_object_hits},
            )
        else:
            add_item(result, "pass", "object_object_check", "No '[object Object]' strings found.")
    except Exception as exc:
        add_item(result, "warn", "object_object_check", "Could not complete object_object_check.", {"error": str(exc)})

    # ── Check B: text_density_check ─────────────────────────────────────────
    try:
        sparse_slides = []
        for slide_index, slide in enumerate(presentation.slides, start=1):
            # Exempt slide 1 (title slide)
            if slide_index == 1:
                continue
            # Collect all text on the slide
            total_chars = 0
            max_font_size = 0
            for shape in slide.shapes:
                if hasattr(shape, "has_text_frame") and shape.has_text_frame:
                    for paragraph in shape.text_frame.paragraphs:
                        for run in paragraph.runs:
                            total_chars += len(run.text or "")
                            try:
                                fs = run.font.size
                                if fs and fs > max_font_size:
                                    max_font_size = fs
                            except Exception:
                                pass
                        # Also count paragraph-level text (no runs)
                        if not paragraph.runs:
                            total_chars += len(paragraph.text or "")
            # Exempt slides with very large fonts (section dividers, ~36pt+ = 457200 EMU)
            if max_font_size > 457200:
                continue
            if total_chars < 15:
                sparse_slides.append({"slide": slide_index, "chars": total_chars})
        if sparse_slides:
            add_item(
                result,
                "warn",
                "text_density_check",
                "One or more slides have very little text (< 15 chars).",
                {"slides": sparse_slides},
            )
        else:
            add_item(result, "pass", "text_density_check", "All non-title slides have sufficient text density.")
    except Exception as exc:
        add_item(result, "warn", "text_density_check", "Could not complete text_density_check.", {"error": str(exc)})

    # ── Check C: numbers_in_content_check ───────────────────────────────────
    try:
        DIGIT_RE = re.compile(r"\d")
        no_numbers_slides = []
        for slide_index, slide in enumerate(presentation.slides, start=1):
            # Only check slides with multiple text frames (content slides)
            text_frame_count = sum(
                1 for shape in slide.shapes
                if hasattr(shape, "has_text_frame") and shape.has_text_frame
            )
            if text_frame_count < 2:
                continue
            # Collect all text
            all_slide_text = ""
            for shape in slide.shapes:
                if hasattr(shape, "has_text_frame") and shape.has_text_frame:
                    all_slide_text += shape.text_frame.text or ""
            if all_slide_text and not DIGIT_RE.search(all_slide_text):
                no_numbers_slides.append({"slide": slide_index})
        if no_numbers_slides:
            add_item(
                result,
                "warn",
                "numbers_in_content_check",
                "Content slides found with no numeric data.",
                {"slides": no_numbers_slides},
            )
        else:
            add_item(result, "pass", "numbers_in_content_check", "All multi-frame content slides contain numeric data.")
    except Exception as exc:
        add_item(result, "warn", "numbers_in_content_check", "Could not complete numbers_in_content_check.", {"error": str(exc)})

    # ── Check D: layout_repetition_check ────────────────────────────────────
    try:
        slides_json_path = path.parent / "slides.json"
        if slides_json_path.exists():
            with open(slides_json_path, "r", encoding="utf-8") as f:
                slides_data = json.load(f)
            slides_list = slides_data if isinstance(slides_data, list) else slides_data.get("slides", [])
            layouts = [str(s.get("layout", "")) for s in slides_list if isinstance(s, dict)]
            repetition_hits = []
            i = 0
            while i < len(layouts):
                j = i + 1
                while j < len(layouts) and layouts[j] == layouts[i]:
                    j += 1
                run_length = j - i
                if run_length >= 3:
                    repetition_hits.append(
                        {"layout": layouts[i], "start_index": i + 1, "count": run_length}
                    )
                i = j
            if repetition_hits:
                add_item(
                    result,
                    "fail",
                    "layout_repetition_check",
                    "3 or more consecutive identical layouts detected in slides.json.",
                    {"repetitions": repetition_hits},
                )
            else:
                add_item(result, "pass", "layout_repetition_check", "No excessive layout repetition detected.")
        else:
            add_item(result, "pass", "layout_repetition_check", "slides.json not found; layout repetition check skipped.")
    except Exception as exc:
        add_item(result, "warn", "layout_repetition_check", "Could not complete layout_repetition_check.", {"error": str(exc)})

    # ── Check E: source_url_check ────────────────────────────────────────────
    try:
        bad_urls = []
        for link in hyperlinks:
            address = link.get("address", "") or ""
            if address and not address.startswith("http://") and not address.startswith("https://"):
                bad_urls.append(link)
        if bad_urls:
            add_item(
                result,
                "warn",
                "source_url_check",
                "One or more hyperlinks do not start with http:// or https://.",
                {"links": bad_urls},
            )
        else:
            add_item(result, "pass", "source_url_check", "All hyperlinks use http:// or https:// scheme.")
    except Exception as exc:
        add_item(result, "warn", "source_url_check", "Could not complete source_url_check.", {"error": str(exc)})

    finalize_status(result)
    return result


def main() -> int:
    parser = argparse.ArgumentParser(description="Validate PPTX quality checks.")
    parser.add_argument("pptx_path", help="Path to the PPTX file to validate")
    args = parser.parse_args()

    result = validate_pptx(Path(args.pptx_path).expanduser())
    json.dump(result, sys.stdout, ensure_ascii=False, indent=2)
    sys.stdout.write("\n")
    return 1 if result["status"] == "fail" else 0


if __name__ == "__main__":
    raise SystemExit(main())
