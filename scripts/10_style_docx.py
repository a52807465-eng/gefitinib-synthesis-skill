"""pandoc 으로 만든 DOCX 의 서식을 보고서용으로 정리한다.
본문 11pt, 표 9.5pt, 그림은 가로 폭을 제한해 한 쪽에 여러 개가 들어가게 한다.
사용법: python scripts/10_style_docx.py results/REPORT.docx
"""
import sys
from docx import Document
from docx.shared import Pt, Cm
from docx.oxml.ns import qn

FONT = "Apple SD Gothic Neo"   # 윈도우에서 열면 맑은 고딕으로 대체된다

def set_font(style, size, bold=None):
    style.font.size = Pt(size)
    style.font.name = FONT
    if bold is not None:
        style.font.bold = bold
    rf = style.element.get_or_add_rPr().get_or_add_rFonts()
    for k in ("w:ascii", "w:hAnsi", "w:eastAsia", "w:cs"):
        rf.set(qn(k), FONT)

def main(path):
    doc = Document(path)

    for s in doc.sections:
        s.top_margin = s.bottom_margin = Cm(1.6)
        s.left_margin = s.right_margin = Cm(1.6)

    normal = doc.styles["Normal"]
    set_font(normal, 11)
    normal.paragraph_format.line_spacing = 1.08
    normal.paragraph_format.space_after = Pt(3)

    for name, size in [("Heading 1", 16), ("Heading 2", 13.5),
                       ("Heading 3", 12), ("Heading 4", 11)]:
        try:
            set_font(doc.styles[name], size, bold=True)
        except KeyError:
            pass

    wide = narrow = 0
    for sh in doc.inline_shapes:
        if not sh.height:
            continue
        aspect = sh.width / sh.height
        target = Cm(9.5) if aspect > 1.8 else Cm(4.2)
        sh.width = int(target)
        sh.height = int(target / aspect)
        if aspect > 1.8:
            wide += 1
        else:
            narrow += 1

    for t in doc.tables:
        for row in t.rows:
            for cell in row.cells:
                for p in cell.paragraphs:
                    p.paragraph_format.space_after = Pt(2)
                    for r in p.runs:
                        r.font.size = Pt(8.5)

    doc.save(path)
    print(f"서식 정리 완료: 본문 11pt, 표 9.5pt")
    print(f"그림 {wide + narrow}장 (반응식 13cm {wide}장, 단일 구조 6cm {narrow}장)")

if __name__ == "__main__":
    main(sys.argv[1] if len(sys.argv) > 1 else "results/REPORT.docx")
