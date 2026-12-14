#!/usr/bin/env python3
"""
make_docx.py — 把 _submission.html（與 PDF 同源）轉成格式可控的 Word .docx。

為什麼不用 pandoc：pandoc HTML→docx 會丢掉全部樣式（表格無框線、欄寬錯亂、
標題全藍同級、跨頁錯位），實測輸出 17 頁且版面鬆散。本脚本直接照 make_pdf.py
的 CSS 規格用 python-docx 重建，維持兩份交付物外觀一致。

版型規格（對應 make_pdf.py 的 CSS）：
  頁面 A4、margin 16mm/14mm；內文 10.5pt；h1 17pt、h2 12.5pt 加底線；
  表格框線 #999、表頭底 #f0f0f0 且佔 30% 寬；圖片 max 182mm 寬／165mm 高；
  圖說 9pt #555；程式碼區 7.6pt 等寬＋淺底框線；行內 code 9pt 等寬＋灰底。
"""
import os
import re
import sys
from typing import Any, cast

from lxml import html as LH
from lxml.etree import QName
from PIL import Image
from docx import Document
from docx.shared import Pt, Mm, RGBColor
from docx.enum.text import WD_ALIGN_PARAGRAPH
from docx.oxml.ns import qn
from docx.oxml import OxmlElement

BASE = os.path.dirname(os.path.abspath(__file__))
SRC = os.path.join(BASE, '_submission.html')
OUT = os.path.join(BASE, '112021073_hwyuen_作業2A.docx')

UI_FONT = 'Microsoft JhengHei'      # 微軟正黑體（Windows/Word 內建）
MONO_FONT = 'Consolas'              # 等寬（程式碼、行內 code）
CONTENT_W_MM = 182.0                # 210 - 14*2
CONTENT_H_MM = 165.0                # 圖片高度上限（同 PDF）
TH_W_MM = CONTENT_W_MM * 0.30       # 表頭欄寬 30%


# ---------------------------------------------------------------- 底层工具
def set_run_font(run, size=None, bold=None, color=None, mono=False):
    """同時設定 ascii/hAnsi/eastAsia 字型，避免 Word 中文被 substitutes 成新細明體。"""
    name = MONO_FONT if mono else UI_FONT
    run.font.name = name
    rpr = run._element.get_or_add_rPr()
    rfonts = rpr.find(qn('w:rFonts'))
    if rfonts is None:
        rfonts = OxmlElement('w:rFonts')
        rpr.append(rfonts)
    for attr in ('w:ascii', 'w:hAnsi', 'w:eastAsia', 'w:cs'):
        rfonts.set(qn(attr), name)
    if size is not None:
        run.font.size = Pt(size)
    if bold is not None:
        run.font.bold = bold
    if color is not None:
        run.font.color.rgb = RGBColor.from_string(color)


def shade(pr, fill):
    """替已取好的属性节点（tcPr / rPr / pPr）加底纹 w:shd。

    注意 OOXML 的子元素顺序：pPr 要 pBdr 在前、rPr 的 shd 接近尾端，
    所以呼叫端必须先做框线/字型、再呼叫 shade()。
    """
    shd = OxmlElement('w:shd')
    shd.set(qn('w:val'), 'clear')
    shd.set(qn('w:color'), 'auto')
    shd.set(qn('w:fill'), fill)
    pr.append(shd)


def para_border(par, color='333333', sz='12', edges=('bottom',)):
    """替段落加框線（PDF 的 h2 底線、pre 的外框）。sz 单位 1/8 pt。"""
    ppr = par._p.get_or_add_pPr()
    pbdr = OxmlElement('w:pBdr')
    for e in edges:
        el = OxmlElement('w:' + e)
        el.set(qn('w:val'), 'single')
        el.set(qn('w:sz'), sz)
        el.set(qn('w:space'), '2')
        el.set(qn('w:color'), color)
        pbdr.append(el)
    ppr.append(pbdr)


def table_borders(tbl, color='999999', sz='5'):
    tblpr = tbl._tbl.tblPr
    borders = OxmlElement('w:tblBorders')
    for e in ('top', 'left', 'bottom', 'right', 'insideH', 'insideV'):
        el = OxmlElement('w:' + e)
        el.set(qn('w:val'), 'single')
        el.set(qn('w:sz'), sz)
        el.set(qn('w:space'), '0')
        el.set(qn('w:color'), color)
        borders.append(el)
    tblpr.append(borders)


def cell_margins(tbl, top=60, left=100, bottom=60, right=100):
    """储存格内距（同 CSS padding 1.8mm 2.4mm；1mm ≈ 57 twip）。"""
    tblpr = tbl._tbl.tblPr
    mar = OxmlElement('w:tblCellMar')
    for name, val in (('top', top), ('left', left), ('bottom', bottom), ('right', right)):
        el = OxmlElement('w:' + name)
        el.set(qn('w:w'), str(val))
        el.set(qn('w:type'), 'dxa')
        mar.append(el)
    tblpr.append(mar)


def set_table_width(tbl, total_mm):
    """表格總寬要写成 dxa 固定值。

    python-docx 預設留下 <w:tblW w:type="auto" w:w="0"/>，與 w:tblLayout=fixed
    互相矛盾，LibreOffice／Word 會自行算欄寬while 文字溢出储存格，实測在长段落
    产生叠印。1 twip = 635 EMU，1 mm = 56.699 twip（不是 57）。
    """
    tblpr = tbl._tbl.tblPr
    tw = tblpr.find(qn('w:tblW'))
    if tw is None:
        tw = OxmlElement('w:tblW')
        tblpr.append(tw)
    tw.set(qn('w:type'), 'dxa')
    tw.set(qn('w:w'), str(int(Mm(total_mm).twips)))

def fixed_layout(tbl):
    tblpr = tbl._tbl.tblPr
    lay = OxmlElement('w:tblLayout')
    lay.set(qn('w:type'), 'fixed')
    tblpr.append(lay)


def add_hyperlink(par, url, text, size=10.0):
    part = par.part
    r_id = part.relate_to(url, ('http://schemas.openxmlformats.org/officeDocument/2006/relationships'
                                '/hyperlink'), is_external=True)
    hlink = OxmlElement('w:hyperlink')
    hlink.set(qn('r:id'), r_id)
    run = OxmlElement('w:r')
    rpr = OxmlElement('w:rPr')
    fonts = OxmlElement('w:rFonts')
    for attr in ('w:ascii', 'w:hAnsi', 'w:eastAsia', 'w:cs'):
        fonts.set(qn(attr), UI_FONT)
    rpr.append(fonts)
    sz = OxmlElement('w:sz')
    sz.set(qn('w:val'), str(int(size * 2)))
    rpr.append(sz)
    u = OxmlElement('w:u')
    u.set(qn('w:val'), 'single')
    rpr.append(u)
    col = OxmlElement('w:color')
    col.set(qn('w:val'), '0563C1')
    rpr.append(col)
    run.append(rpr)
    t = OxmlElement('w:t')
    t.set(qn('xml:space'), 'preserve')
    t.text = text
    run.append(t)
    hlink.append(run)
    par._p.append(hlink)


# ---------------------------------------------------------------- 行内內容
def flat(text):
    """HTML 語意下，原始碼的換行與縮排只是 whitespace，收斂成單一空格。

    直接把 literal newline 寫進 <w:t> 時，Word／LibreOffice 會同時照排與斷行，
    實測會在該行產生疊印（兩層文字壓在一起）。
    """
    return re.sub(r'\s*\n\s*', ' ', text or '')


def add_inline(par, node, size=10.0, bold=False, color=None, mono=False):
    """走訪 HTML 行内節點，轉成 Word runs（處理 b/code/a/span.small/br）。"""
    if node.text:
        r = par.add_run(flat(node.text))
        set_run_font(r, size=size, bold=bold, color=color, mono=mono)
    for child in node:
        tag = QName(child).localname if isinstance(child.tag, str) else ''
        if tag == 'br':
            par.add_run().add_break()
        elif tag == 'a':
            href = child.get('href') or ''
            text = ''.join(child.itertext()).strip()
            if href:
                add_hyperlink(par, href, text, size=size)
            else:
                r = par.add_run(text)
                set_run_font(r, size=size, bold=bold, color=color, mono=mono)
        elif tag == 'code':
            r = par.add_run(''.join(child.itertext()))
            set_run_font(r, size=size - 1.0, bold=bold, color=color, mono=True)
            shade(r._element.get_or_add_rPr(), 'F2F2F2')
        elif tag in ('b', 'strong'):
            add_inline(par, child, size=size, bold=True, color=color, mono=mono)
        elif tag == 'span' and 'small' in (child.get('class') or ''):
            add_inline(par, child, size=size - 1.5, color='555555', mono=mono)
        else:
            add_inline(par, child, size=size, bold=bold, color=color, mono=mono)
        if child.tail:
            r = par.add_run(flat(child.tail))
            set_run_font(r, size=size, bold=bold, color=color, mono=mono)


def new_par(doc, space_before=0, space_after=4, line=1.25):
    p = doc.add_paragraph()
    pf = p.paragraph_format
    pf.space_before = Pt(space_before)
    pf.space_after = Pt(space_after)
    pf.line_spacing = line
    return p


# ---------------------------------------------------------------- 區塊轉換
def add_heading(doc, text, level):
    p = new_par(doc, space_before=0 if level == 1 else 9, space_after=3 if level == 1 else 4)
    r = p.add_run(text)
    set_run_font(r, size=17 if level == 1 else 12.5, bold=True, color='111111')
    if level == 2:
        para_border(p, color='333333', sz='12')
    p.paragraph_format.keep_with_next = True
    return p


BLOCK_TAGS = {'ol', 'ul', 'p', 'div', 'pre', 'figure', 'table'}


def fill_cell(cell, c, bold=False):
    """把 th/td 内容填进储存格。

    行内内容（文字、b/code/a/span/br）集中在同一段落；遇到 <ol>/<ul>/<p>/<div>/<pre>
    等区块元素就各自开新段落。少了这一步，巢状清单会被串成一行（实测会挤在一起）。
    """
    has_block = any(isinstance(ch.tag, str) and QName(ch).localname in BLOCK_TAGS for ch in c)
    par = cell.paragraphs[0]

    def spacing(p, indent=None, hang=None):
        p.paragraph_format.space_after = Pt(1)
        p.paragraph_format.line_spacing = 1.2
        if indent is not None:
            p.paragraph_format.left_indent = Mm(indent)
        if hang is not None:
            p.paragraph_format.first_line_indent = Mm(-hang)

    spacing(par)
    if not has_block:
        add_inline(par, c, size=10.0, bold=bold)
        return

    def fresh():
        nonlocal par
        par = cell.add_paragraph()
        spacing(par)

    used = False
    for ch in c:
        if not isinstance(ch.tag, str):
            continue
        tag = QName(ch).localname
        if tag in ('ol', 'ul'):
            for k, li in enumerate(ch.xpath('./li'), start=1):
                if used:
                    fresh()
                used = True
                spacing(par, indent=5, hang=5)      # 悬挂缩排，编号不随内文跑
                r = par.add_run(f'{k}. ')
                set_run_font(r, size=10.0, bold=bold)
                add_inline(par, li, size=10.0, bold=bold)
        elif tag == 'pre':
            if used:
                fresh()
            used = True
            spacing(par)
            add_inline(par, ch, size=7.6, bold=bold, mono=True)
        else:                                        # p / div / figure：独立成段
            if used:
                fresh()
            used = True
            spacing(par)
            add_inline(par, ch, size=10.0, bold=bold)


def add_table(doc, tbl_el):
    rows = tbl_el.xpath('.//tr')
    t = doc.add_table(rows=len(rows), cols=2)
    t.style = doc.styles['Table Grid'] if 'Table Grid' in [s.name for s in doc.styles] else None
    fixed_layout(t)
    set_table_width(t, CONTENT_W_MM)
    table_borders(t)
    cell_margins(t)
    for i, tr in enumerate(rows):
        cells = tr.xpath('./th|./td')
        for j, c in enumerate(cells[:2]):
            cell = t.cell(i, j)
            cell.width = Mm(TH_W_MM if j == 0 else CONTENT_W_MM - TH_W_MM)
            is_th = QName(c).localname == 'th'
            chk = 'chk' in (c.get('class') or '')
            fill_cell(cell, c, bold=is_th or chk)
            if is_th:
                shade(cell._tc.get_or_add_tcPr(), 'F0F0F0')
            cell.vertical_alignment = 0  # top
    # 欄寬要寫進 tblGrid 才固定得住
    grid = t._tbl.find(qn('w:tblGrid'))
    if grid is not None:
        for gc, w in zip(grid.findall(qn('w:gridCol')), (TH_W_MM, CONTENT_W_MM - TH_W_MM)):
            gc.set(qn('w:w'), str(int(Mm(w).twips)))   # 与 cell.width 同一换算，避免互相矛盾
    return t


def add_figure(doc, fig):
    img = fig.find('.//img')
    cap = fig.find('.//figcaption')
    src = (img.get('src') if img is not None else '') or ''
    path = os.path.join(BASE, src)
    p = new_par(doc, space_before=4, space_after=1)
    p.alignment = WD_ALIGN_PARAGRAPH.CENTER
    if img is None or not os.path.exists(path):
        r = p.add_run('［缺圖：' + src + '］')
        set_run_font(r, size=9.5, color='AA0000')
    else:
        with Image.open(path) as im:
            w, h = im.size
        width = Mm(CONTENT_W_MM)
        height = int(width * h / w)
        max_h = Mm(CONTENT_H_MM)
        if height > max_h:                      # 等比縮到高度上限
            height = int(max_h)
            width = int(height * w / h)
        p.add_run().add_picture(path, width=int(width), height=int(height))
    if cap is not None and (cap.text or '').strip():
        cp = new_par(doc, space_before=0, space_after=6)
        cp.alignment = WD_ALIGN_PARAGRAPH.CENTER
        r = cp.add_run(cap.text.strip())
        set_run_font(r, size=9.0, color='555555')


def add_list(doc, ol):
    for i, li in enumerate(ol.xpath('./li'), start=1):
        p = new_par(doc, space_before=0, space_after=3, line=1.2)
        pf = p.paragraph_format
        pf.left_indent = Mm(6)
        pf.first_line_indent = Mm(-6)          # 悬挂缩排，编号不随内文跑
        r = p.add_run(f'{i}. ')
        set_run_font(r, size=10.0)
        add_inline(p, li, size=10.0)


def add_pre(doc, pre):
    text = pre.text_content().rstrip('\n')
    p = new_par(doc, space_before=3, space_after=6, line=1.15)
    para_border(p, color='BBBBBB', sz='5', edges=('top', 'left', 'bottom', 'right'))
    shade(p._p.get_or_add_pPr(), 'FAFAFA')
    pf = p.paragraph_format
    pf.left_indent = Mm(2)
    pf.right_indent = Mm(2)
    lines = text.split('\n')
    for k, ln in enumerate(lines):
        r = p.add_run(ln)
        set_run_font(r, size=7.6, mono=True)
        if k != len(lines) - 1:
            r.add_break()


def add_div(doc, div):
    cls = div.get('class') or ''
    p = new_par(doc, space_before=2, space_after=4)
    if 'sub' in cls:
        r = p.add_run(div.text_content().strip())
        set_run_font(r, size=9.5, color='555555')
    elif 'small' in cls:
        add_inline(p, div, size=9.0, color='555555')
    elif 'ph' in cls:
        r = p.add_run(div.text_content().strip())
        set_run_font(r, size=9.5, color='AA0000')
        shade(p._p.get_or_add_pPr(), 'FFF5F5')
    else:
        add_inline(p, div, size=10.0)


# ---------------------------------------------------------------- 主流程
def main():
    if not os.path.exists(SRC):
        sys.exit('找不到 _submission.html，请先跑 python3 make_pdf.py')
    tree = LH.parse(SRC)
    body = tree.getroot().body

    doc = Document()
    sec = doc.sections[0]
    sec.page_width, sec.page_height = Mm(210), Mm(297)
    sec.top_margin = sec.bottom_margin = Mm(16)
    sec.left_margin = sec.right_margin = Mm(14)

    normal = cast(Any, doc.styles['Normal'])   # python-docx 的 BaseStyle stub 沒宣告 font
    normal.font.name = UI_FONT
    normal.font.size = Pt(10.5)
    rpr = normal.element.get_or_add_rPr()
    rfonts = rpr.find(qn('w:rFonts'))
    if rfonts is None:
        rfonts = OxmlElement('w:rFonts')
        rpr.append(rfonts)
    for attr in ('w:ascii', 'w:hAnsi', 'w:eastAsia', 'w:cs'):
        rfonts.set(qn(attr), UI_FONT)

    for node in body:
        if not isinstance(node.tag, str):
            continue
        tag = QName(node).localname
        if tag == 'h1':
            add_heading(doc, node.text_content().strip(), 1)
        elif tag == 'h2':
            add_heading(doc, node.text_content().strip(), 2)
        elif tag == 'h3':
            add_heading(doc, node.text_content().strip(), 2)
        elif tag == 'table':
            add_table(doc, node)
        elif tag == 'figure':
            add_figure(doc, node)
        elif tag in ('ol', 'ul'):
            add_list(doc, node)
        elif tag == 'pre':
            add_pre(doc, node)
        elif tag == 'div':
            add_div(doc, node)
        elif tag == 'p':
            p = new_par(doc)
            add_inline(p, node, size=10.5)
        elif tag == 'style' or tag == 'meta':
            continue
        else:
            p = new_par(doc)
            add_inline(p, node, size=10.5)

    doc.save(OUT)
    print('✓ 已产生', OUT, f'{os.path.getsize(OUT):,} bytes')


if __name__ == '__main__':
    main()