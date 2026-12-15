#!/usr/bin/env python3
"""README.md → DOCX 변환 스크립트 (python-docx 기반).

설치: pip install python-docx
실행: python scripts/markdown_to_docx.py results/REPORT.md results/REPORT.docx
"""

import sys
from pathlib import Path

from docx import Document
from docx.shared import Pt, Inches
from docx.enum.text import WD_ALIGN_PARAGRAPH


def add_heading(doc, text, level=1):
    h = doc.add_heading(text, level=level)
    return h


def add_paragraph(doc, text):
    p = doc.add_paragraph(text)
    return p


def add_table(doc, headers, rows):
    t = doc.add_table(rows=1, cols=len(headers))
    t.style = "Light Grid Accent 1"
    hdr_cells = t.rows[0].cells
    for i, h in enumerate(headers):
        hdr_cells[i].text = h
    for row in rows:
        cells = t.add_row().cells
        for i, cell_text in enumerate(row):
            cells[i].text = str(cell_text)
    return t


def add_image(doc, path, width_inches=5.0):
    p = doc.add_paragraph()
    p.alignment = WD_ALIGN_PARAGRAPH.CENTER
    r = p.add_run()
    try:
        r.add_picture(str(path), width=Inches(width_inches))
    except Exception as e:
        p.add_run(f"[이미지 로드 실패: {path} — {e}]")
    return p


def parse_markdown_blocks(text):
    """단순 마크다운 파서: 제목, 문단, 표, 이미지, 코드블록, 리스트 처리."""
    lines = text.split("\n")
    blocks = []
    i = 0
    in_code = False
    code_lines = []
    in_table = False
    table_lines = []
    in_olist = False
    ol_lines = []
    in_ulist = False
    ul_lines = []

    while i < len(lines):
        line = lines[i]

        if line.startswith("```"):
            if in_code:
                blocks.append(("code", "\n".join(code_lines)))
                code_lines = []
                in_code = False
            else:
                in_code = True
            i += 1
            continue

        if in_code:
            code_lines.append(line)
            i += 1
            continue

        if line.startswith("|") and line.endswith("|") and not in_code:
            if not in_table:
                in_table = True
                table_lines = [line]
            else:
                table_lines.append(line)
            i += 1
            continue

        if in_table:
            blocks.append(("table", table_lines))
            in_table = False
            table_lines = []
            continue

        if line.startswith("#"):
            level = line.count("#")
            content = line.strip("# ").strip()
            blocks.append(("heading", content, level))
            i += 1
            continue

        if line.startswith("!["):
            import re
            m = re.match(r"^!\[([^\]]*)\]\(([^)]+)\)$", line)
            if m:
                alt, src = m.groups()
                blocks.append(("image", src, alt))
            i += 1
            continue

        if line.startswith("- ") or line.startswith("+ ") or line.startswith("* "):
            if not in_ulist:
                if in_olist:
                    blocks.append(("olist", ol_lines))
                    ol_lines = []
                    in_olist = False
                in_ulist = True
                ul_lines = [line]
            else:
                ul_lines.append(line)
            i += 1
            continue

        if line and (line.startswith("1.") or line[0].isdigit() and len(line) > 1 and line[1] == "."):
            if not in_olist:
                if in_ulist:
                    blocks.append(("ulist", ul_lines))
                    ul_lines = []
                    in_ulist = False
                in_olist = True
                ol_lines = [line]
            else:
                ol_lines.append(line)
            i += 1
            continue

        if in_ulist:
            blocks.append(("ulist", ul_lines))
            in_ulist = False
            ul_lines = []
        if in_olist:
            blocks.append(("olist", ol_lines))
            in_olist = False
            ol_lines = []

        if line.strip() == "":
            i += 1
            continue

        if line.startswith(">"):
            blocks.append(("quote", line.strip("> ").strip()))
            i += 1
            continue

        if line.strip():
            blocks.append(("paragraph", line.strip()))
        i += 1

    if in_code:
        blocks.append(("code", "\n".join(code_lines)))
    if in_table:
        blocks.append(("table", table_lines))
    if in_ulist:
        blocks.append(("ulist", ul_lines))
    if in_olist:
        blocks.append(("olist", ol_lines))

    return blocks


def render_markdown(doc, text, base_dir=None):
    blocks = parse_markdown_blocks(text)
    for block in blocks:
        kind = block[0]
        if kind == "heading":
            _, content, level = block
            add_heading(doc, content, level=level)
        elif kind == "paragraph":
            add_paragraph(doc, block[1])
        elif kind == "code":
            p = doc.add_paragraph()
            run = p.add_run(block[1])
            run.font.name = "Courier New"
            run.font.size = Pt(9)
            p.paragraph_format.left_indent = Inches(0.3)
        elif kind == "image":
            _, src, alt = block
            src_path = Path(src) if base_dir is None else (Path(base_dir) / src)
            add_image(doc, src_path)
            cap = doc.add_paragraph(alt)
            cap.italic = True
            cap.paragraph_format.alignment = WD_ALIGN_PARAGRAPH.CENTER
        elif kind == "table":
            lines = block[1]
            if len(lines) < 2:
                add_paragraph(doc, "\n".join(lines))
                continue
            headers = [c.strip() for c in lines[0].split("|")[1:-1]]
            rows = []
            for ln in lines[2:]:
                if ln.strip().startswith("|") and ln.strip().endswith("|"):
                    cells = [c.strip() for c in ln.strip().split("|")[1:-1]]
                    rows.append(cells)
            add_table(doc, headers, rows)
        elif kind == "ulist":
            for item in block[1]:
                if item.startswith("- "):
                    p = doc.add_paragraph(item[2:], style="List Bullet")
                else:
                    p = doc.add_paragraph(item[2:], style="List Bullet")
        elif kind == "olist":
            for idx, item in enumerate(block[1]):
                if item[0].isdigit():
                    num = int(item.split(".")[0])
                    text = item.split(".", 1)[1].strip()
                    p = doc.add_paragraph(f"{num}. {text}", style="List Number")
                else:
                    p = doc.add_paragraph(item, style="List Number")
        elif kind == "quote":
            p = doc.add_paragraph(block[1])
            p.paragraph_format.left_indent = Inches(0.5)
            p.italic = True


def main():
    if len(sys.argv) < 3:
        print("사용법: python markdown_to_docx.py <입력.md> <출력.docx>")
        sys.exit(1)
    input_path = Path(sys.argv[1])
    output_path = Path(sys.argv[2])
    if not input_path.exists():
        print(f"입력 파일이 없습니다: {input_path}")
        sys.exit(1)
    text = input_path.read_text(encoding="utf-8")
    doc = Document()
    style = doc.styles["Normal"]
    style.font.name = "Apple SD Gothic Neo"
    style.font.size = Pt(11)
    base_dir = input_path.parent
    render_markdown(doc, text, base_dir=base_dir)
    output_path.parent.mkdir(parents=True, exist_ok=True)
    doc.save(str(output_path))
    print(f"DOCX 저장 완료: {output_path} ({output_path.stat().st_size} bytes)")


if __name__ == "__main__":
    main()
