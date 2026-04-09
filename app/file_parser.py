"""file_parser.py — 업로드 파일 텍스트 추출"""

import os
import subprocess


def extract_text(file_path: str) -> str:
    ext = os.path.splitext(file_path)[1].lower()

    if ext in (".txt", ".md"):
        try:
            with open(file_path, "r", encoding="utf-8") as f:
                return f.read()
        except Exception as e:
            print(f"[file_parser] txt/md error: {e}")
            return ""

    elif ext == ".pdf":
        try:
            result = subprocess.run(
                ["python3", "-m", "markitdown", file_path],
                capture_output=True,
                text=True,
            )
            return result.stdout[:10000]
        except Exception as e:
            print(f"[file_parser] pdf error: {e}")
            return ""

    elif ext == ".docx":
        try:
            from docx import Document

            doc = Document(file_path)
            return "\n".join(p.text for p in doc.paragraphs)
        except Exception as e:
            print(f"[file_parser] docx error: {e}")
            return ""

    elif ext == ".pptx":
        try:
            from pptx import Presentation

            prs = Presentation(file_path)
            slides = []
            for i, slide in enumerate(prs.slides, start=1):
                texts = []
                for shape in slide.shapes:
                    if shape.has_text_frame:
                        for para in shape.text_frame.paragraphs:
                            line = "".join(run.text for run in para.runs).strip()
                            if line:
                                texts.append(line)
                if texts:
                    slides.append(f"[Slide {i}] {' | '.join(texts)}")
            return "\n".join(slides)
        except Exception as e:
            print(f"[file_parser] pptx error: {e}")
            return ""

    elif ext == ".csv":
        try:
            with open(file_path, "r", encoding="utf-8") as f:
                return f.read()[:10000]
        except Exception as e:
            print(f"[file_parser] csv error: {e}")
            return ""

    elif ext == ".xlsx":
        try:
            from openpyxl import load_workbook

            wb = load_workbook(file_path, read_only=True, data_only=True)
            parts = []
            for sheet_name in wb.sheetnames[:3]:
                ws = wb[sheet_name]
                for row_idx, row in enumerate(ws.iter_rows(values_only=True)):
                    if row_idx >= 100:
                        break
                    row_str = ",".join("" if v is None else str(v) for v in row)
                    parts.append(row_str)
            return "\n".join(parts)[:10000]
        except Exception as e:
            print(f"[file_parser] xlsx error: {e}")
            return ""

    else:
        return ""
