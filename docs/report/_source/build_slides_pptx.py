# -*- coding: utf-8 -*-
r"""Генератор PowerPoint-презентации к защите магистерской работы «Negative Review Guard».

Запуск из корня проекта:
    .venv\Scripts\python.exe docs\report\build_slides_pptx.py

Тексты и цифры взяты из docs/report/slides_outline.md (план из 15 слайдов).
Результат: docs/report/Negative_Review_Guard_slides.pptx — 16:9 (13.333 × 7.5 in).
Шрифты — стандартные шрифты Windows: Segoe UI, Segoe UI Semibold, Consolas.
Графики — нативные (редактируются в PowerPoint), заметки докладчика — на каждом слайде.
"""
from __future__ import annotations

import datetime as dt
import os
from pathlib import Path

from lxml import etree
from PIL import ImageFont
from pptx import Presentation
from pptx.chart.data import CategoryChartData
from pptx.dml.color import RGBColor
from pptx.enum.chart import XL_CHART_TYPE, XL_LABEL_POSITION, XL_TICK_MARK
from pptx.enum.shapes import MSO_CONNECTOR, MSO_SHAPE
from pptx.enum.text import MSO_ANCHOR, MSO_AUTO_SIZE, PP_ALIGN
from pptx.opc.constants import RELATIONSHIP_TYPE as RT
from pptx.oxml.ns import qn
from pptx.util import Emu, Inches, Pt

HERE = Path(__file__).resolve().parent
ROOT = HERE.parents[2]
OUT = HERE.parent / "extra" / "Negative_Review_Guard_slides.pptx"
IMG = ROOT / "docs" / "img"
FONTS_DIR = Path(os.environ.get("WINDIR", r"C:\Windows")) / "Fonts"

# ----------------------------------------------------------------------------- палитра
BG_DARK, DARK2, BG = "111827", "172033", "F5F3EE"
CARD, BORDER = "FFFDF8", "E2DED5"
ORANGE, ORANGE_D, BLUE, BLUE_D = "B34A16", "F2894E", "2F5FD0", "7EA6F7"
TEXT, TEXT2, TEXT2_D, WHITE = "111827", "4A5363", "C9CED8", "FFFFFF"
ROW_ALT, HL_ORANGE, HL_BLUE, TRACK = "F1EEE7", "FBE3D3", "E4EBFB", "E7E3DA"
GRAY, GRAY_L = "9AA1AD", "C9CED8"

F_HEAD, F_BODY, F_MONO = "Segoe UI Semibold", "Segoe UI", "Consolas"

# ----------------------------------------------------------------------------- сетка (дюймы)
SW, SH = 13.333, 7.5
ML = 0.6                      # поля слева и справа
CW = SW - 2 * ML              # ширина контента
EYEBROW_Y = 0.5
TITLE_Y, TITLE_SIZE, TITLE_LS = 0.84, 30, 0.92
TITLE_W = CW + 0.1
CONTENT_GAP = 0.36            # от заголовка до контента
BOTTOM = 6.72                 # нижняя граница контента
FOOT_Y = 6.98

NBSP = "\u00a0"


def nb(s: str) -> str:
    """Неразрывные пробелы внутри чисел и единиц: «8 140», «50 k$», «15 с»."""
    return s.replace(" ", NBSP)


# ----------------------------------------------------------------------------- измерение текста
_FILES = {
    ("Segoe UI", False): "segoeui.ttf", ("Segoe UI", True): "segoeuib.ttf",
    ("Segoe UI Semibold", False): "seguisb.ttf", ("Segoe UI Semibold", True): "segoeuib.ttf",
    ("Consolas", False): "consola.ttf", ("Consolas", True): "consolab.ttf",
}
_LINE_K = {"Segoe UI": 1.335, "Segoe UI Semibold": 1.335, "Consolas": 1.17}
_PIL: dict = {}
WARN: list[str] = []
CUR = {"slide": 0}


def _pil(font: str, bold: bool = False):
    key = (font, bool(bold))
    if key not in _PIL:
        _PIL[key] = ImageFont.truetype(str(FONTS_DIR / _FILES[key]), 200)
    return _PIL[key]


def text_w(s: str, font: str, size: float, bold: bool = False) -> float:
    """Ширина строки в дюймах."""
    return _pil(font, bold).getlength(s) * size / 200 / 72


def _tokens(runs):
    toks, new_word = [], True
    for text, st in runs:
        for j, part in enumerate(text.split(" ")):
            if j > 0:
                new_word = True
            if part == "":
                continue
            if new_word or not toks:
                toks.append([(part, st)])
            else:
                toks[-1].append((part, st))
            new_word = False
    return toks


def _wrap(runs, width):
    """Жадный перенос по словам; возвращает список максимальных кеглей строк."""
    lines, cur, cur_size, started = [], 0.0, 0, False
    for tok in _tokens(runs):
        tw = sum(text_w(t, st["font"], st["size"], st.get("bold")) for t, st in tok)
        ts = max(st["size"] for _, st in tok)
        sw = text_w(" ", tok[0][1]["font"], tok[0][1]["size"])
        if not started:
            cur, cur_size, started = tw, ts, True
        elif cur + sw + tw <= width:
            cur, cur_size = cur + sw + tw, max(cur_size, ts)
        else:
            lines.append(cur_size)
            cur, cur_size = tw, ts
        if tw > width:
            WARN.append(f"слайд {CUR['slide']}: слово «{''.join(t for t, _ in tok)}» шире блока ({tw:.2f} > {width:.2f} in)")
    lines.append(cur_size if started else (runs[0][1]["size"] if runs else 12))
    return lines


def text_height(norm, width) -> float:
    total = 0.0
    for pst, runs in norm:
        ls = pst.get("ls") or 1.0
        font = runs[0][1]["font"] if runs else F_BODY
        sizes = _wrap(runs, width * 0.97)
        total += sum(sz * _LINE_K[font] * ls for sz in sizes) / 72
        total += (pst.get("sb", 0) + pst.get("sa", 0)) / 72
    return total


def n_lines(norm, width) -> int:
    return sum(len(_wrap(runs, width * 0.97)) for _, runs in norm)


def check_fit(name, norm, w, h):
    need = text_height(norm, w)
    if need > h + 0.02:
        WARN.append(f"слайд {CUR['slide']}: «{name}» — тексту нужно {need:.2f} in, а в блоке {h:.2f} in")


# ----------------------------------------------------------------------------- текст
ALIGN = {"l": PP_ALIGN.LEFT, "c": PP_ALIGN.CENTER, "r": PP_ALIGN.RIGHT}
ANCHOR = {"t": MSO_ANCHOR.TOP, "m": MSO_ANCHOR.MIDDLE, "b": MSO_ANCHOR.BOTTOM}
BASE = dict(font=F_BODY, size=16, color=TEXT, bold=False, italic=False, align="l", ls=None, sb=0, sa=0,
            spc=None, link=None)


def _norm(paras, base):
    """str | (text, style) | dict | list of those  ->  [(paragraph_style, [(text, run_style), ...]), ...]

    На верхнем уровне список = абзацы; абзац-список = прогоны (runs) одного абзаца.
    """
    if paras is None:
        paras = [""]
    if isinstance(paras, (str, tuple, dict)):
        paras = [paras]
    out = []
    for p in paras:
        pst = dict(base)
        if isinstance(p, dict):
            pst.update({k: v for k, v in p.items() if k != "runs"})
            runs = p.get("runs", "")
        else:
            runs = p
        if isinstance(runs, (str, tuple)):
            runs = [runs]
        rl = []
        for r in runs:
            if isinstance(r, str):
                rl.append((r, dict(pst)))
            else:
                t, o = r
                st = dict(pst)
                st.update(o)
                rl.append((t, st))
        out.append((pst, rl))
    return out


def _style_run(r, text, st):
    r.text = text
    f = r.font
    f.name = st["font"]
    f.size = Pt(st["size"])
    f.bold = bool(st.get("bold"))
    f.italic = bool(st.get("italic"))
    f.color.rgb = RGBColor.from_string(st["color"])
    rPr = r._r.get_or_add_rPr()
    rPr.set("lang", "ru-RU")
    if st.get("spc"):
        rPr.set("spc", str(int(st["spc"])))
    if st.get("link"):
        r.hyperlink.address = st["link"]


def fill_tf(tf, paras, *, margins=(0, 0, 0, 0), anchor="t", in_cell=False, **style):
    if not in_cell:
        tf.word_wrap = True
        tf.auto_size = MSO_AUTO_SIZE.NONE
        l, t, r, b = margins
        tf.margin_left, tf.margin_top = Inches(l), Inches(t)
        tf.margin_right, tf.margin_bottom = Inches(r), Inches(b)
        tf.vertical_anchor = ANCHOR[anchor]
    base = dict(BASE)
    base.update(style)
    norm = _norm(paras, base)
    tx = tf._txBody
    ps = tx.findall(qn("a:p"))
    for p in ps[1:]:
        tx.remove(p)
    for ch in list(ps[0]):
        ps[0].remove(ch)
    for i, (pst, runs) in enumerate(norm):
        para = tf.paragraphs[0] if i == 0 else tf.add_paragraph()
        para.alignment = ALIGN[pst["align"]]
        if pst.get("ls"):
            para.line_spacing = pst["ls"]
        if pst.get("sb"):
            para.space_before = Pt(pst["sb"])
        if pst.get("sa"):
            para.space_after = Pt(pst["sa"])
        for text, st in runs:
            _style_run(para.add_run(), text, st)
        end = para._p.get_or_add_endParaRPr()
        end.set("lang", "ru-RU")
        if runs:
            end.set("sz", str(int(runs[0][1]["size"] * 100)))
    return norm


def tbox(c, x, y, w, h, paras, *, name=None, margins=(0, 0, 0, 0), anchor="t", check=True, **style):
    shp = c.shapes.add_textbox(Inches(x), Inches(y), Inches(w), Inches(h))
    if name:
        shp.name = name
    norm = fill_tf(shp.text_frame, paras, margins=margins, anchor=anchor, **style)
    if check:
        check_fit(name or shp.name, norm, w - margins[0] - margins[2], h - margins[1] - margins[3])
    return shp


def measure_lines(paras, width, **style) -> int:
    base = dict(BASE)
    base.update(style)
    return n_lines(_norm(paras, base), width)


# ----------------------------------------------------------------------------- фигуры
def _strip_style(shp):
    st = shp._element.find(qn("p:style"))
    if st is not None:
        shp._element.remove(st)


def rect(c, x, y, w, h, fill=None, line=None, line_w=1.0, radius=0.0, shape=None, name=None):
    kind = shape or (MSO_SHAPE.ROUNDED_RECTANGLE if radius > 0 else MSO_SHAPE.RECTANGLE)
    shp = c.shapes.add_shape(kind, Inches(x), Inches(y), Inches(w), Inches(h))
    _strip_style(shp)
    if kind == MSO_SHAPE.ROUNDED_RECTANGLE:
        shp.adjustments[0] = min(0.5, radius / min(w, h))
    if fill:
        shp.fill.solid()
        shp.fill.fore_color.rgb = RGBColor.from_string(fill)
    else:
        shp.fill.background()
    if line:
        shp.line.color.rgb = RGBColor.from_string(line)
        shp.line.width = Pt(line_w)
    else:
        shp.line.fill.background()
    if name:
        shp.name = name
    return shp


def card(c, x, y, w, h, dark=False, fill=None, line=None, name=None):
    if dark:
        return rect(c, x, y, w, h, fill=fill or DARK2, radius=0.12, name=name)
    return rect(c, x, y, w, h, fill=fill or CARD, line=line or BORDER, line_w=1.0, radius=0.12, name=name)


def circle(c, cx, cy, d, fill, name=None):
    return rect(c, cx - d / 2, cy - d / 2, d, d, fill=fill, shape=MSO_SHAPE.OVAL, name=name)


def badge(c, cx, cy, d, fill, text, size=14, font=F_MONO, color=WHITE, name=None):
    shp = circle(c, cx, cy, d, fill, name=name)
    fill_tf(shp.text_frame, text, anchor="m", font=font, size=size, color=color, bold=(font == F_MONO), align="c")
    return shp


def _arrow_head(line_fmt):
    ln = line_fmt._get_or_add_ln()
    tail = etree.SubElement(ln, qn("a:tailEnd"))
    tail.set("type", "triangle")
    tail.set("w", "med")
    tail.set("len", "med")


def arrow(c, x1, y1, x2, y2, color, w_pt=1.75, name=None):
    con = c.shapes.add_connector(MSO_CONNECTOR.STRAIGHT, Inches(x1), Inches(y1), Inches(x2), Inches(y2))
    _strip_style(con)
    con.line.color.rgb = RGBColor.from_string(color)
    con.line.width = Pt(w_pt)
    _arrow_head(con.line)
    if name:
        con.name = name
    return con


def polyline(c, pts, color, w_pt=1.5, head=True, name=None):
    b = c.shapes.build_freeform(int(Inches(pts[0][0])), int(Inches(pts[0][1])), scale=1.0)
    b.add_line_segments([(int(Inches(x)), int(Inches(y))) for x, y in pts[1:]], close=False)
    shp = b.convert_to_shape()
    _strip_style(shp)
    shp.fill.background()
    shp.line.color.rgb = RGBColor.from_string(color)
    shp.line.width = Pt(w_pt)
    if head:
        _arrow_head(shp.line)
    if name:
        shp.name = name
    return shp


def group(slide, name):
    g = slide.shapes.add_group_shape()
    g.name = name
    return g


def picture(c, path, x, y, w=None, h=None, name=None):
    pic = c.shapes.add_picture(str(path), Inches(x), Inches(y),
                               width=Inches(w) if w else None, height=Inches(h) if h else None)
    pic.line.color.rgb = RGBColor.from_string(BORDER)
    pic.line.width = Pt(1)
    if name:
        pic.name = name
    return pic


# ----------------------------------------------------------------------------- таблицы
NO_STYLE_TABLE = "{2D5ABB26-0587-4C30-8999-92F81FD0307C}"


def _ln(tcPr, tag, color, w_pt=0.75):
    el = etree.SubElement(tcPr, qn(tag))
    if color:
        el.set("w", str(int(Pt(w_pt))))
        el.set("cap", "flat")
        el.set("cmpd", "sng")
        el.set("algn", "ctr")
        sf = etree.SubElement(el, qn("a:solidFill"))
        etree.SubElement(sf, qn("a:srgbClr")).set("val", color)
        etree.SubElement(el, qn("a:prstDash")).set("val", "solid")
    else:
        el.set("w", "0")
        etree.SubElement(el, qn("a:noFill"))


def _cell_style(cell, fill, bottom=None):
    tcPr = cell._tc.get_or_add_tcPr()
    for ch in list(tcPr):
        tcPr.remove(ch)
    _ln(tcPr, "a:lnL", None)
    _ln(tcPr, "a:lnR", None)
    _ln(tcPr, "a:lnT", None)
    _ln(tcPr, "a:lnB", bottom)
    if fill:
        sf = etree.SubElement(tcPr, qn("a:solidFill"))
        etree.SubElement(sf, qn("a:srgbClr")).set("val", fill)
    else:
        etree.SubElement(tcPr, qn("a:noFill"))


def table(s, x, y, widths, heights, rows, *, fills, styles, aligns, name=None, mx=0.14, my=0.04, bottom=BORDER):
    gf = s.shapes.add_table(len(rows), len(widths), Inches(x), Inches(y), Inches(sum(widths)), Inches(sum(heights)))
    if name:
        gf.name = name
    tbl = gf.table
    tblPr = tbl._tbl.tblPr
    sid = tblPr.find(qn("a:tableStyleId"))
    if sid is None:
        sid = etree.SubElement(tblPr, qn("a:tableStyleId"))
    sid.text = NO_STYLE_TABLE
    tbl.first_row = True
    tbl.horz_banding = False
    for j, w in enumerate(widths):
        tbl.columns[j].width = Inches(w)
    for i, h in enumerate(heights):
        tbl.rows[i].height = Inches(h)
    for i, row in enumerate(rows):
        for j, content in enumerate(row):
            cell = tbl.cell(i, j)
            cell.margin_left = cell.margin_right = Inches(mx)
            cell.margin_top = cell.margin_bottom = Inches(my)
            cell.vertical_anchor = MSO_ANCHOR.MIDDLE
            st = dict(styles[i])
            st.setdefault("align", aligns[j])
            norm = fill_tf(cell.text_frame, content, in_cell=True, **st)
            need = text_height(norm, widths[j] - 2 * mx) + 2 * my
            if need > heights[i] + 0.01:
                WARN.append(f"слайд {CUR['slide']}: таблица «{name}», ячейка ({i},{j}) — нужно {need:.2f} in, "
                            f"строка {heights[i]:.2f} in")
            _cell_style(cell, fills[i], bottom=bottom if i < len(rows) - 1 else None)
    return gf


# ----------------------------------------------------------------------------- графики
def _nofill_sppr():
    sp = etree.Element(qn("c:spPr"))
    etree.SubElement(sp, qn("a:noFill"))
    ln = etree.SubElement(sp, qn("a:ln"))
    etree.SubElement(ln, qn("a:noFill"))
    return sp


def _chart_transparent(chart):
    cs = chart._chartSpace
    old = cs.find(qn("c:spPr"))
    if old is not None:
        cs.remove(old)
    cs.find(qn("c:chart")).addnext(_nofill_sppr())
    pa = cs.find(".//" + qn("c:plotArea"))
    old = pa.find(qn("c:spPr"))
    if old is not None:
        pa.remove(old)
    ext = pa.find(qn("c:extLst"))
    if ext is not None:
        ext.addprevious(_nofill_sppr())
    else:
        pa.append(_nofill_sppr())


def _plot_inner(chart, x, y, w, h):
    pa = chart._chartSpace.find(".//" + qn("c:plotArea"))
    lay = pa.find(qn("c:layout"))
    if lay is None:
        lay = etree.Element(qn("c:layout"))
        pa.insert(0, lay)
    for ch in list(lay):
        lay.remove(ch)
    ml = etree.SubElement(lay, qn("c:manualLayout"))
    for tag, val in (("layoutTarget", "inner"), ("xMode", "edge"), ("yMode", "edge"),
                     ("x", x), ("y", y), ("w", w), ("h", h)):
        etree.SubElement(ml, qn("c:" + tag)).set("val", str(round(val, 4)) if isinstance(val, float) else val)


def _fix_point_labels(series, fmt):
    for dLbl in series._element.iter(qn("c:dLbl")):
        if dLbl.find(qn("c:numFmt")) is None and dLbl.find(qn("c:tx")) is None:
            nf = etree.Element(qn("c:numFmt"))
            nf.set("formatCode", fmt)
            nf.set("sourceLinked", "0")
            dLbl.find(qn("c:idx")).addnext(nf)
        sv = dLbl.find(qn("c:showVal"))
        if sv is not None:
            sv.set("val", "1")


_CATAX_ORDER = ["axId", "scaling", "delete", "axPos", "majorGridlines", "minorGridlines", "title", "numFmt",
                "majorTickMark", "minorTickMark", "tickLblPos", "spPr", "txPr", "crossAx", "crosses", "crossesAt",
                "auto", "lblAlgn", "lblOffset", "tickLblSkip", "tickMarkSkip", "noMultiLvlLbl", "extLst"]


def _reorder_cat_ax(ax):
    kids = list(ax)
    kids.sort(key=lambda e: _CATAX_ORDER.index(etree.QName(e).localname))
    for k in kids:
        ax.append(k)


def bar_chart(s, x, y, w, h, cats, vals, colors, *, fmt="0.000", vmax=1.0, gap=60, cat_size=14, lbl_size=13,
              hi=None, show_cats=True, inner=None, name=None, title=None):
    """Нативная горизонтальная столбчатая диаграмма: одна серия, цвет каждого столбика задан отдельно."""
    cd = CategoryChartData(number_format=fmt)
    cd.categories = cats
    cd.add_series(title or "Значение", vals)
    gf = s.shapes.add_chart(XL_CHART_TYPE.BAR_CLUSTERED, Inches(x), Inches(y), Inches(w), Inches(h), cd)
    if name:
        gf.name = name
    ch = gf.chart
    ch.has_legend = False
    ch.has_title = False
    ch.font.name = F_BODY
    ch.font.size = Pt(cat_size)
    ch.font.color.rgb = RGBColor.from_string(TEXT)
    plot = ch.plots[0]
    plot.gap_width = gap
    plot.vary_by_categories = False
    ser = plot.series[0]
    ser.invert_if_negative = False
    ser.format.fill.solid()
    ser.format.fill.fore_color.rgb = RGBColor.from_string(GRAY)
    ser.format.line.fill.background()
    for i, col in enumerate(colors):
        pt = ser.points[i]
        pt.format.fill.solid()
        pt.format.fill.fore_color.rgb = RGBColor.from_string(col)
        pt.format.line.fill.background()
    dls = ser.data_labels
    dls.show_value = True
    dls.number_format = fmt
    dls.number_format_is_linked = False
    dls.position = XL_LABEL_POSITION.OUTSIDE_END
    dls.font.name = F_BODY
    dls.font.size = Pt(lbl_size)
    dls.font.color.rgb = RGBColor.from_string(TEXT)
    decimals = len(fmt.split(".")[1]) if "." in fmt else 0
    for i, v in enumerate(vals):   # подписи с точкой как в тексте слайдов (не зависят от локали Windows)
        dl = ser.points[i].data_label
        dl.position = XL_LABEL_POSITION.OUTSIDE_END
        tf = dl.text_frame
        tf.text = f"{v:.{decimals}f}"
        f = tf.paragraphs[0].runs[0].font
        f.name = F_HEAD if i == hi else F_BODY
        f.size = Pt(lbl_size)
        f.color.rgb = RGBColor.from_string(ORANGE if i == hi else TEXT)
    _fix_point_labels(ser, fmt)
    va = ch.value_axis
    va.minimum_scale = 0
    va.maximum_scale = vmax
    va.has_major_gridlines = False
    va.has_minor_gridlines = False
    va.visible = False
    ca = ch.category_axis
    ca.has_major_gridlines = False
    ca.major_tick_mark = XL_TICK_MARK.NONE
    ca.minor_tick_mark = XL_TICK_MARK.NONE
    ca.format.line.fill.background()
    if show_cats:
        ca.reverse_order = True
        skip = etree.SubElement(ca._element, qn("c:tickLblSkip"))
        skip.set("val", "1")
        _reorder_cat_ax(ca._element)          # первая категория — сверху
        ca.tick_labels.font.name = F_BODY
        ca.tick_labels.font.size = Pt(cat_size)
        ca.tick_labels.font.color.rgb = RGBColor.from_string(TEXT)
    else:
        ca.visible = False
    _chart_transparent(ch)
    if inner:
        _plot_inner(ch, *inner)
    return gf


# ----------------------------------------------------------------------------- рамка слайда
def set_bg(s, color):
    s.background.fill.solid()
    s.background.fill.fore_color.rgb = RGBColor.from_string(color)


def title_line_h(size=TITLE_SIZE, ls=TITLE_LS):
    return size * _LINE_K[F_HEAD] * ls / 72


def set_title(s, paras, color, x=ML, y=TITLE_Y, w=TITLE_W, size=TITLE_SIZE, ls=TITLE_LS):
    """Заголовок — в настоящем плейсхолдере заголовка (навигация, специальные возможности)."""
    base = dict(BASE, font=F_HEAD, size=size, color=color, ls=ls)
    lines = sum(len(_wrap(runs, w * 0.99 / 0.97)) for _, runs in _norm(paras, base))  # почти без запаса
    h = lines * title_line_h(size, ls) + 0.08
    t = s.shapes.title
    t.left, t.top, t.width, t.height = Inches(x), Inches(y), Inches(w), Inches(h)
    t.name = "Заголовок"
    fill_tf(t.text_frame, paras, font=F_HEAD, size=size, color=color, ls=ls)
    return lines


def slide_number(s, n, color):
    shp = s.shapes.add_textbox(Inches(SW - ML - 1.0), Inches(FOOT_Y), Inches(1.0), Inches(0.28))
    shp.name = "Номер слайда"
    tf = shp.text_frame
    tf.word_wrap = True
    tf.auto_size = MSO_AUTO_SIZE.NONE
    tf.margin_left = tf.margin_right = tf.margin_top = tf.margin_bottom = 0
    p = tf.paragraphs[0]
    p.alignment = PP_ALIGN.RIGHT
    fld = etree.SubElement(p._p, qn("a:fld"))
    fld.set("id", "{5E6B9C2A-3F41-4D8E-9A07-2C1B8E4F6D35}")
    fld.set("type", "slidenum")
    rPr = etree.SubElement(fld, qn("a:rPr"))
    rPr.set("lang", "ru-RU")
    rPr.set("sz", "1200")
    sf = etree.SubElement(rPr, qn("a:solidFill"))
    etree.SubElement(sf, qn("a:srgbClr")).set("val", color)
    etree.SubElement(rPr, qn("a:latin")).set("typeface", F_BODY)
    etree.SubElement(fld, qn("a:t")).text = str(n)


def footer(s, n, dark=False):
    col = TEXT2_D if dark else TEXT2
    tbox(s, ML, FOOT_Y, 4.0, 0.28, "Negative Review Guard", size=12, color=col, name="Нижний колонтитул")
    slide_number(s, n, col)


def eyebrow(s, text, x=ML, y=EYEBROW_Y, w=CW, color=ORANGE, size=14):
    tbox(s, x, y, w, 0.32, [[(text, dict(font=F_MONO, size=size, color=color, spc=120))]], name="Надзаголовок")


def frame(s, n, eyebrow_text, title):
    """Светлый слайд: фон, надзаголовок, заголовок-вывод, колонтитул. Возвращает верх зоны контента."""
    set_bg(s, BG)
    eyebrow(s, eyebrow_text)
    lines = set_title(s, title, TEXT)
    footer(s, n)
    return TITLE_Y + lines * title_line_h() + CONTENT_GAP


def label(c, x, y, w, text, color=TEXT2, size=13, name=None):
    return tbox(c, x, y, w, 0.3, [[(text, dict(font=F_MONO, size=size, color=color, spc=80))]], name=name or text)


def deco_grid(s, x0, y0, cols, rows, size, gap, accents):
    g = group(s, "Декор: сетка игр")
    for r in range(rows):
        for c in range(cols):
            col = accents.get((r, c), DARK2)
            rect(g, x0 + c * (size + gap), y0 + r * (size + gap), size, size, fill=col, radius=0.07)
    return g


# ============================================================================= слайды
def s01(s, n):
    set_bg(s, BG_DARK)
    deco_grid(s, 9.72, 0.78, cols=5, rows=7, size=0.5, gap=0.16,
              accents={(1, 3): ORANGE_D, (3, 1): ORANGE_D, (5, 2): BLUE_D})
    eyebrow(s, "МАГИСТЕРСКАЯ РАБОТА · MACHINE LEARNING", x=0.8, y=0.8, w=8.6, color=ORANGE_D, size=16)
    set_title(s, "Negative Review Guard", WHITE, x=0.8, y=2.2, w=8.7, size=54, ls=1.0)
    tbox(s, 0.8, 3.45, 8.3, 1.3,
         "Система прогнозирования негативных отзывов и автоматизированного выбора мер по их предотвращению",
         size=24, color=TEXT2_D, ls=1.08, name="Подзаголовок")
    tbox(s, 0.8, 6.0, 6.0, 0.8, ["[ФИО студента]", "Научный руководитель: [ФИО]"],
         size=16, color=TEXT2_D, ls=1.1, name="Автор и руководитель")
    tbox(s, SW - 0.8 - 4.0, 6.0, 4.0, 0.8, ["[Университет]", "2026"],
         size=16, color=TEXT2_D, ls=1.1, align="r", name="Университет и год")
    return ("Добрый день! Тема моей работы — Negative Review Guard. Это система, которая до релиза видеоигры "
            "предсказывает риск негативного отзыва критиков, объясняет причины, сама выбирает и запускает меры, "
            "а дорогие меры отправляет на согласование менеджеру. Дальше коротко покажу, как она устроена — "
            "от данных до действия.")


def s02(s, n):
    top = frame(s, n, "02 · ЗАДАЧА", "Плохой отзыв критиков снижает продажи — а узнаём о нём только после релиза")
    gap, cw = 0.3, (CW - 0.6) / 3
    y, ch = top + 0.02, 6.0 - (top + 0.02)
    pad = 0.35
    iw = cw - 2 * pad
    # 1 — 23 %
    x = ML
    g = group(s, "Карточка: 23%")
    card(g, x, y, cw, ch)
    tbox(g, x + pad, y + 0.28, iw, 0.95, "23%", font=F_HEAD, size=48, color=ORANGE)
    tbox(g, x + pad, y + 1.25, iw, 1.0, "игр получили оценку критиков ниже 60 («негативный отзыв»)",
         size=17, color=TEXT2, ls=1.05)
    by = y + ch - 0.95
    tbox(g, x + pad, by, iw / 2, 0.3, "оценка < 60", size=13, color=ORANGE)
    tbox(g, x + pad + iw / 2, by, iw / 2, 0.3, "остальные", size=13, color=TEXT2, align="r")
    rect(g, x + pad, by + 0.36, iw, 0.22, fill=TRACK, radius=0.11)
    rect(g, x + pad, by + 0.36, iw * 0.23, 0.22, fill=ORANGE, radius=0.11)
    # 2 — ×2.2
    x = ML + cw + gap
    g = group(s, "Карточка: ×2.2")
    card(g, x, y, cw, ch)
    tbox(g, x + pad, y + 0.28, iw, 0.95, "×2.2", font=F_HEAD, size=48, color=ORANGE)
    tbox(g, x + pad, y + 1.25, iw, 1.0, "ниже медианные продажи: 0.14" + NBSP + "млн копий против 0.31" + NBSP + "млн",
         size=17, color=TEXT2, ls=1.05)
    rows = [("негативные", 0.14, ORANGE), ("остальные", 0.31, GRAY)]
    by = y + ch - 1.42
    for k, (lab, v, col) in enumerate(rows):
        yy = by + k * 0.62
        tbox(g, x + pad, yy, iw, 0.3, [[(lab + "  ", dict(color=TEXT2)), (nb(f"{v:.2f} млн"), dict(font=F_HEAD))]],
             size=13)
        rect(g, x + pad, yy + 0.34, iw * v / 0.31, 0.2, fill=col, radius=0.1)
    # 3 — цель системы (тёмная)
    x = ML + 2 * (cw + gap)
    g = group(s, "Карточка: цель системы")
    card(g, x, y, cw, ch, dark=True)
    tbox(g, x + pad, y + 0.4, iw, 0.5, "Цель системы", font=F_HEAD, size=24, color=WHITE)
    tbox(g, x + pad, y + 1.1, iw, 2.2,
         "До релиза оценить риск, объяснить причины и запустить окупающиеся меры — дорогие только "
         "с согласия менеджера", size=19, color=TEXT2_D, ls=1.12)
    tbox(s, ML, 6.3, CW, 0.3,
         "Данные: Kaggle (VGChartz + Metacritic) + CORGIS · 8" + NBSP + "140 игр с оценкой, 31 платформа, 1980–2016",
         size=12, color=TEXT2, name="Источник данных")
    return ("Негативным отзывом я считаю оценку критиков ниже 60 — таких игр 23%. И продаются они заметно хуже: "
            "медианные продажи 0.14 млн копий против 0.31 млн, то есть в 2,2 раза меньше. Проблема в том, что "
            "оценка появляется только после релиза, когда исправлять уже поздно. Поэтому система работает до "
            "релиза и использует только то, что известно заранее.")


def s03(s, n):
    top = frame(s, n, "03 · РЕШЕНИЕ", "Шесть шагов от данных до действия")
    steps = [("01", "Данные", "2 источника → SQLite, 23 проверки качества, EDA"),
             ("02", "Модели", "11 моделей, подбор, ансамбли, AutoML (411 моделей)"),
             ("03", "SHAP", "почему риск высокий — для каждой игры"),
             ("04", "Меры", "what-if через модель, стоимость и выгода"),
             ("05", "AI-агент", "локальная LLM, 7 инструментов, RAG"),
             ("06", "n8n · RPA", "согласование, письма, автообновление данных")]
    gx = 0.62
    cw, ch = (CW - 2 * gx) / 3, 1.98
    rows_y = [top + 0.08, top + 0.08 + ch + 0.5]
    for k, (num, head, desc) in enumerate(steps):
        r, c = divmod(k, 3)
        x, y = ML + c * (cw + gx), rows_y[r]
        col = BLUE if r == 0 else ORANGE
        g = group(s, f"Шаг {num}: {head}")
        card(g, x, y, cw, ch)
        badge(g, x + 0.3 + 0.28, y + 0.3 + 0.28, 0.56, col, num, size=15)
        tbox(g, x + 1.04, y + 0.3, cw - 1.3, 0.56, head, font=F_HEAD, size=22, anchor="m")
        tbox(g, x + 0.3, y + 1.02, cw - 0.6, 0.88, desc, size=16, color=TEXT2, ls=1.02)
        if c < 2:
            arrow(s, x + cw + 0.13, y + ch / 2, x + cw + gx - 0.13, y + ch / 2, col, 2.0, name=f"Стрелка {k + 1}")
    x3 = ML + 2 * (cw + gx) + cw / 2
    x1 = ML + cw / 2
    ya, yb = rows_y[0] + ch, rows_y[1]
    ym = (ya + yb) / 2
    polyline(s, [(x3, ya + 0.04), (x3, ym), (x1, ym), (x1, yb - 0.04)], GRAY, 1.5, name="Стрелка 3 → 4")
    ly = rows_y[1] + ch + 0.3
    g = group(s, "Легенда")
    items = [(BLUE, "Шаги 1–3 — понять риск"), (ORANGE, "Шаги 4–6 — превратить прогноз в действие")]
    lx = ML
    for col, txt in items:
        circle(g, lx + 0.1, ly + 0.17, 0.2, col)
        tw = text_w(txt, F_BODY, 15) + 0.1
        tbox(g, lx + 0.3, ly, tw, 0.34, txt, size=15, color=TEXT2)
        lx += 0.3 + tw + 0.5
    return ("Решение — это цепочка из шести шагов. Первые три отвечают на вопрос, насколько рискованна игра "
            "и почему: данные из двух источников, сравнение моделей и объяснение через SHAP. Следующие три "
            "превращают прогноз в действие: меры проверяются через модель и считаются в деньгах, AI-агент с базой "
            "знаний собирает план, а n8n просит согласование, рассылает письма и сам подгружает новые данные.")


def s04(s, n):
    top = frame(s, n, "04 · ДАННЫЕ · ДВА ИСТОЧНИКА", "В 9 раз больше размеченных игр, чем в первой версии")
    widths = [3.3, 1.45, CW - 4.75]
    heights = [0.46, 0.74, 0.6, 0.74]
    head = dict(font=F_HEAD, size=14, color=WHITE)
    body = dict(size=15, color=TEXT)
    rows = [
        ["Источник", "Строк", "Что даёт"],
        ["Kaggle (VGChartz + Metacritic)", nb("16 719"),
         nb("оценка, жанр, издатель, разработчик, ESRB, продажи; 31 платформа, 1980–2016").replace(NBSP, " ")],
        ["CORGIS Video Games", nb("1 212"), "длина игры (HowLongToBeat), число игроков; 2004–2008"],
        [[("Объединено в SQLite", dict(font=F_HEAD))], [(nb("16 552"), dict(font=F_HEAD))],
         [[(nb("8 140") + " игр с оценкой", dict(font=F_HEAD, color=ORANGE)), (" (было 906); ", {}),
           (nb("1 099") + " совпали в обоих источниках", {})]]],
    ]
    table(s, ML, top + 0.02, widths, heights, rows, name="Таблица источников",
          fills=[DARK2, CARD, ROW_ALT, HL_ORANGE], styles=[head, body, body, body], aligns=["l", "r", "l"])
    y2 = top + 0.02 + sum(heights) + 0.34
    ch = BOTTOM - 0.05 - y2
    cw = (CW - 0.6) / 3
    mono = dict(font=F_MONO, color=TEXT, size=15)
    items = [
        ("Сопоставление", "название + платформа; оценки совпали в среднем до 0.14 балла"),
        ("23 проверки качества", "51% без оценки, ‘tbd’ в числах, 4 игры ‘из будущего’, дубли, "
                                 "6 константных колонок"),
        ("В базе как есть", [[("kaggle_raw", mono), (", ", {}), ("corgis_raw", mono), (" + объединённая ", {}),
                              ("games", mono)]]),
    ]
    for i, (h, t) in enumerate(items):
        x = ML + i * (cw + 0.3)
        g = group(s, f"Карточка: {h}")
        card(g, x, y2, cw, ch)
        tbox(g, x + 0.3, y2 + 0.22, cw - 0.6, 0.4, h, font=F_HEAD, size=18)
        tbox(g, x + 0.3, y2 + 0.68, cw - 0.6, ch - 0.85, t, size=15, color=TEXT2, ls=1.05)
    return ("В первой версии было всего 906 размеченных игр, теперь — 8 140, примерно в 9 раз больше. Основа — "
            "Kaggle: VGChartz плюс Metacritic, 16 719 строк; CORGIS добавляет длину игры и число игроков. Источники "
            "я сопоставил по названию и платформе: 1 099 игр нашлись в обоих, и оценки там совпали в среднем "
            "до 0.14 балла. До обучения прошли 23 проверки качества: например, у 51% строк нет оценки, а в числовых "
            "колонках встречается ‘tbd’. Сырые таблицы лежат в SQLite как есть, рядом — объединённая таблица games.")


def s05(s, n):
    top = frame(s, n, "05 · МЕТОДОЛОГИЯ ВЫБОРКИ И ЗАЩИТА ОТ УТЕЧКИ",
                "Модель видит только прошлое и только то, что известно до релиза")
    gap = 0.25
    cw, ch = (CW - 3 * gap) / 4, 2.78
    y = top + 0.02
    cards_ = [("Разбиение по времени", nb("обучение до 2012 (7 149 игр), тест 2013–2016 (991)")
               .replace(NBSP, " ").replace("7 149", nb("7 149"))),
              ("Стратифицированная 5-fold CV", "подбор и выбор модели, тест в выборе не участвует"),
              ("Исключено", "продажи, оценки и число отзывов игроков"),
              ("Только прошлое", "история издателя и студии по прошлым годам")]
    for i, (h, t) in enumerate(cards_):
        x = ML + i * (cw + gap)
        g = group(s, f"Карточка: {h}")
        card(g, x, y, cw, ch)
        badge(g, x + 0.25 + 0.19, y + 0.25 + 0.19, 0.38, BLUE if i < 2 else ORANGE, str(i + 1), size=13)
        tbox(g, x + 0.25, y + 0.76, cw - 0.5, 0.62, h, font=F_HEAD, size=16, ls=0.98)
        tbox(g, x + 0.25, y + 1.38, cw - 0.5, 0.86 if i == 0 else 1.1, t, size=15, color=TEXT2, ls=1.02)
        if i == 0:
            bw = cw - 0.5
            by = y + ch - 0.5
            tr = 7149 / (7149 + 991)
            rect(g, x + 0.25, by, bw * tr - 0.03, 0.16, fill=BLUE, radius=0.06)
            rect(g, x + 0.25 + bw * tr + 0.03, by, bw * (1 - tr) - 0.03, 0.16, fill=ORANGE, radius=0.06)
            tbox(g, x + 0.25, by + 0.19, bw * 0.6, 0.25, "обучение", size=12, color=BLUE)
            tbox(g, x + 0.25 + bw * 0.4, by + 0.19, bw * 0.6, 0.25, "тест", size=12, color=ORANGE, align="r")
    # дисбаланс
    y2 = y + ch + 0.22
    bh = 0.92
    g = group(s, "Дисбаланс классов")
    card(g, ML, y2, CW, bh)
    cy = y2 + bh / 2
    tbox(g, ML + 0.35, cy - 0.2, 1.6, 0.4, "Дисбаланс", font=F_HEAD, size=18, anchor="m")
    xk = ML + 2.05
    for num, txt in (("25%", "провалов в обучении"), ("14%", "в тесте")):
        nw = text_w(num, F_HEAD, 34) + 0.12
        tbox(g, xk, cy - 0.38, nw, 0.76, num, font=F_HEAD, size=34, color=ORANGE, anchor="m")
        tw = text_w(txt, F_BODY, 15) + 0.1
        tbox(g, xk + nw + 0.05, cy - 0.2, tw, 0.4, txt, size=15, color=TEXT2, anchor="m")
        xk += nw + 0.05 + tw + 0.45
    arrow(g, xk - 0.15, cy, xk + 0.45, cy, ORANGE, 2.0)
    tbox(g, xk + 0.65, cy - 0.3, ML + CW - 0.3 - (xk + 0.65), 0.6,
         "веса классов, метрика PR-AUC, порог подбирается отдельно", size=15, color=TEXT, anchor="m")
    # сезонность
    tbox(s, ML, y2 + bh + 0.16, CW, 0.34,
         [[("Сезонность: ", dict(font=F_HEAD, color=TEXT)),
           ("месяца в данных нет → цикл рынка = возраст платформы + тренд по годам", dict(color=TEXT2))]],
         size=15, name="Сезонность")
    return ("Главное правило — модель видит только прошлое и только то, что известно до релиза. Поэтому разбиение "
            "по времени: обучение на играх до 2012 года, это 7 149 игр, а тест — 2013–2016, 991 игра. Модель "
            "подбирается на стратифицированной 5-fold кросс-валидации, тест в выборе не участвует; продажи, оценки "
            "и число отзывов игроков исключены, а история издателя и студии считается только по прошлым годам. "
            "Провалов 25% в обучении и 14% в тесте, поэтому веса классов, метрика PR-AUC и отдельный подбор порога. "
            "Месяца релиза в данных нет, так что цикл рынка задают возраст платформы и тренд по годам.")


MODELS = [  # (модель, CV PR-AUC, тест PR-AUC) — из slides_outline.md, слайд 6
    ("Baseline", 0.246, 0.142),
    ("Naive Bayes", 0.379, 0.204),
    ("Decision Tree", 0.441, 0.222),
    ("Logistic Regression", 0.467, 0.311),
    ("KNN", 0.470, 0.322),
    ("SVM", 0.503, 0.342),
    ("Random Forest", 0.539, 0.306),
    ("XGBoost", 0.540, 0.316),
    ("LightGBM", 0.550, 0.291),
    ("LightGBM после подбора — выбрана", 0.574, 0.294),
]


def s06(s, n):
    top = frame(s, n, "06 · МОДЕЛИ · 11 СЕМЕЙСТВ → ПОДБОР → ЛУЧШАЯ",
                "Бустинг после подбора параметров — лучший по кросс-валидации")
    widths = [3.75, 3.2, 1.45]
    hh, rh = 0.42, (BOTTOM - top - 0.02 - 0.42) / len(MODELS)
    heights = [hh] + [rh] * len(MODELS)
    head = dict(font=F_HEAD, size=13, color=WHITE)
    rows = [["Модель", "CV PR-AUC (5-fold)", "Тест PR-AUC"]]
    styles, fills = [head], [DARK2]
    for i, (m, cv, te) in enumerate(MODELS):
        sel = i == len(MODELS) - 1
        rows.append([m, "", f"{te:.3f}"])
        styles.append(dict(size=14, color=TEXT, font=F_HEAD if sel else F_BODY))
        fills.append(HL_ORANGE if sel else (CARD if i % 2 == 0 else ROW_ALT))
    ty = top + 0.02
    table(s, ML, ty, widths, heights, rows, name="Таблица моделей", fills=fills, styles=styles,
          aligns=["l", "l", "r"], my=0.03)
    # столбики CV PR-AUC — нативный график поверх второй колонки, строки совпадают со строками таблицы
    cx, cy = ML + widths[0], ty + hh
    cwid, chei = widths[1], rh * len(MODELS)
    pad_l, lbl_room = 0.14, 0.62
    rev = list(reversed(MODELS))
    bar_chart(s, cx, cy, cwid, chei, [m for m, _, _ in rev], [cv for _, cv, _ in rev],
              [ORANGE] + [GRAY] * (len(rev) - 1), fmt="0.000", vmax=0.6, gap=80, lbl_size=13, hi=0,
              show_cats=False, inner=(pad_l / cwid, 0.0, (cwid - pad_l - lbl_room) / cwid, 1.0),
              name="График: CV PR-AUC", title="CV PR-AUC")
    # KPI справа
    kx = ML + sum(widths) + 0.3
    kw = SW - ML - kx
    kh = (BOTTOM - ty - 2 * 0.22) / 3
    blocks = [
        ([("0.550 → ", dict(size=22, color=TEXT2)), ("0.574", dict(size=36, color=ORANGE))],
         "подбор гиперпараметров (RandomizedSearch)"),
        ([("68%", dict(size=36, color=ORANGE))], "провалов находит рабочий порог по F2 на тесте"),
        ([("86%", dict(size=36, color=TEXT2)), ("  vs  ", dict(font=F_BODY, size=18, color=TEXT2)),
          ("80%", dict(size=36, color=ORANGE))],
         "accuracy обманчива: «всегда не провал» vs лучшая модель"),
    ]
    for i, (num, txt) in enumerate(blocks):
        y = ty + i * (kh + 0.22)
        g = group(s, f"KPI {i + 1}")
        card(g, kx, y, kw, kh)
        tbox(g, kx + 0.28, y + 0.14, kw - 0.5, 0.68, [num], font=F_HEAD, size=36, anchor="b")
        tbox(g, kx + 0.28, y + 0.86, kw - 0.5, kh - 0.98, txt, size=14, color=TEXT2, ls=1.02)
    return ("Я сравнил 11 моделей разных семейств и выбирал по PR-AUC на кросс-валидации. Лучшим оказался бустинг "
            "LightGBM, а подбор гиперпараметров через RandomizedSearch поднял его с 0.550 до 0.574. На тесте у "
            "некоторых моделей PR-AUC чуть выше, но тест в выборе не участвует — это честная отложенная проверка. "
            "Рабочий порог по F2 находит 68% провалов на тесте. И важно: accuracy здесь обманчива — модель «всегда "
            "не провал» получает 86%, а лучшая модель 80%, хотя провалы находит только она.")


def s07(s, n):
    top = frame(s, n, "07 · АНСАМБЛИ · AUTOML · РЕГРЕССИЯ",
                "411 моделей упираются в один потолок — предел задают данные")
    gap = 0.3
    cw = (CW - 2 * gap) / 3
    y = top + 0.02
    ch = 2.42
    pad = 0.24
    iw = cw - 2 * pad
    # A — ансамбли
    x = ML
    g = group(s, "Карточка: ансамбли")
    card(g, x, y, cw, ch)
    tbox(g, x + pad, y + 0.18, iw, 0.4, "Ансамбли из 5 лучших", font=F_HEAD, size=18)
    ens = [("Голосование «3 из 5»", "0.488", "теряется уверенность моделей"),
           ("Усреднение вероятностей", "0.574", None),
           ("Стекинг", "0.486", None)]
    yy = y + 0.7
    for name, val, note in ens:
        hl = val == "0.574"
        tbox(g, x + pad, yy, iw - 0.8, 0.32, name, size=15, color=TEXT)
        tbox(g, x + cw - pad - 0.8, yy, 0.8, 0.32, val, font=F_HEAD, size=15, color=ORANGE if hl else TEXT,
             align="r")
        yy += 0.34
        if note:
            tbox(g, x + pad, yy - 0.02, iw, 0.3, note, size=13, color=TEXT2)
            yy += 0.3
        yy += 0.12
    # B — AutoML
    x = ML + cw + gap
    g = group(s, "Карточка: AutoML")
    card(g, x, y, cw, ch)
    tbox(g, x + pad, y + 0.18, iw, 0.4, "AutoML · 411 моделей", font=F_HEAD, size=18)
    tbox(g, x + pad, y + 0.7, iw, ch - 0.85,
         [nb("LazyPredict 64 + H2O 347 · плюс PyCaret ~24").replace(NBSP + "·" + NBSP, " · ")
          + " (бустинги, нейросети, ансамбли)",
          {"runs": [("Лучший ансамбль H2O — тест PR\u2011AUC ", {}), ("0.315", dict(font=F_HEAD)),
                    (", наша LightGBM ", {}), ("0.294", dict(font=F_HEAD, color=ORANGE))], "sb": 8}],
         size=14.5, color=TEXT2, ls=1.03)
    # C — регрессия (тёмная)
    x = ML + 2 * (cw + gap)
    g = group(s, "Карточка: регрессия")
    card(g, x, y, cw, ch, dark=True)
    tbox(g, x + pad, y + 0.18, iw, 0.4, "Регрессия оценки 0–100", font=F_HEAD, size=18, color=WHITE)
    tbox(g, x + pad, y + 0.7, iw, ch - 0.85,
         [[("Среднее 3 лучших регрессоров: ", {}), (nb("MAE 8.3 балла"), dict(font=F_HEAD, color=WHITE)),
           (" (CV), R² 0.42; линейная — 9.5 и 0.27", {})],
          {"runs": [("Ранжирует как классификатор (0.567), но «прогноз < 60» ловит лишь ", {}),
                    (nb("~20% провалов на тесте"), dict(font=F_HEAD, color=ORANGE_D))], "sb": 8}],
         size=14.5, color=TEXT2_D, ls=1.03)
    # нижний ряд: график теста + вывод
    y2 = y + ch + 0.3
    label(s, ML, y2, 6.0, "ТЕСТ PR-AUC · 2013–2016", name="Подпись графика")
    cats = ["Наша LightGBM", "PyCaret", "Усреднение", "LazyPredict", "H2O AutoML", "Baseline"]
    vals = [0.294, 0.297, 0.311, 0.311, 0.315, 0.142]
    cols = [ORANGE, GRAY, GRAY, GRAY, GRAY, GRAY_L]
    chart_w = 7.25
    bar_chart(s, ML, y2 + 0.32, chart_w, BOTTOM - (y2 + 0.32), cats, vals, cols, fmt="0.000", vmax=0.36,
              gap=45, cat_size=13, lbl_size=13, hi=0, inner=(1.75 / chart_w, 0.02, (chart_w - 1.75 - 0.7) / chart_w,
                                                              0.96),
              name="График: тест PR-AUC", title="Тест PR-AUC")
    x = ML + chart_w + 0.35
    w = SW - ML - x
    g = group(s, "Вывод")
    card(g, x, y2, w, BOTTOM - y2, fill=HL_ORANGE, line=HL_ORANGE)
    tbox(g, x + 0.3, y2 + 0.2, w - 0.6, 0.4, "Вывод", font=F_HEAD, size=18, color=ORANGE)
    tbox(g, x + 0.3, y2 + 0.6, w - 0.6, BOTTOM - y2 - 0.7,
         "В системе — классификатор с подобранным порогом; LightGBM оставлена: объяснима (SHAP) "
         "и быстра для what-if", size=15, color=TEXT, ls=1.0)
    return ("Дальше я проверил, можно ли выжать больше. Ансамбли из пяти лучших: голосование «3 из 5» дало 0.488 — "
            "теряется уверенность моделей, стекинг 0.486, а усреднение вероятностей 0.574, на уровне лучшей "
            "одиночной модели. В AutoML я прогнал PyCaret, LazyPredict и H2O — бустинги, нейросети, ансамбли, — и "
            "лучший ансамбль H2O на тесте дал 0.315 против 0.294 у нашей LightGBM: потолок задают данные, а не "
            "алгоритм. Регрессия оценки ранжирует почти как классификатор, но правило «прогноз ниже 60» ловит лишь "
            "около 20% провалов. Поэтому в системе — классификатор с подобранным порогом, а LightGBM оставлена: "
            "она объяснима через SHAP и быстра для what-if.")


def s08(s, n):
    top = frame(s, n, "08 · ОБЪЯСНИМОСТЬ · SHAP", "Главный фактор риска — история студии")
    y = top + 0.02
    label(s, ML, y, 7.0, "СРЕДНИЙ |SHAP| НА ТЕСТЕ", name="Подпись графика")
    cats = ["История студии (ср. оценка прошлых игр)", "Год релиза (тренд)", "Опыт студии", "Число платформ",
            "Сиквел", "Возраст платформы (цикл)", "Ср. оценка издателя"]
    vals = [0.86, 0.78, 0.35, 0.28, 0.27, 0.24, 0.20]
    chart_w = 6.85
    bar_chart(s, ML, y + 0.35, chart_w, BOTTOM - (y + 0.35), cats, vals, [ORANGE] + [GRAY] * 6, fmt="0.00",
              vmax=1.0, gap=55, cat_size=14, lbl_size=14, hi=0,
              inner=(3.35 / chart_w, 0.01, (chart_w - 3.35 - 0.6) / chart_w, 0.98),
              name="График: средний |SHAP|", title="Средний |SHAP|")
    # what-if (тёмная карточка)
    x = ML + chart_w + 0.4
    w = SW - ML - x
    h = BOTTOM - y
    g = group(s, "What-if вживую")
    card(g, x, y, w, h, dark=True)
    tbox(g, x + 0.35, y + 0.3, w - 0.7, 0.45, "What-if вживую", font=F_HEAD, size=22, color=WHITE)
    tbox(g, x + 0.35, y + 0.82, w - 0.7, 0.35, "та же игра:", size=15, color=TEXT2_D)
    rows = [("16%", 0.16, WHITE, "студия не указана"),
            ("6%", 0.06, BLUE_D, "Naughty Dog"),
            ("24%", 0.24, ORANGE_D, "слабая студия (FUN Labs)")]
    ry = y + 1.35
    step = (h - 1.35 - 0.25) / 3
    for num, v, col, txt in rows:
        tbox(g, x + 0.35, ry, 1.4, 0.75, num, font=F_HEAD, size=40, color=col, anchor="m")
        tbox(g, x + 1.8, ry + 0.05, w - 2.1, 0.36, txt, size=15, color=WHITE)
        rect(g, x + 1.8, ry + 0.48, (w - 2.1) * v / 0.24, 0.13, fill=col, radius=0.06)
        ry += step
    return ("Чтобы прогнозу можно было доверять, каждое предсказание объясняется через SHAP. Главный фактор "
            "риска — история студии, то есть средняя оценка её прошлых игр; за ней идут год релиза и опыт студии. "
            "Это легко показать вживую: берём одну и ту же игру и меняем только студию. Если студия не указана, "
            "риск 16%, с Naughty Dog — 6%, а со слабой студией FUN Labs — уже 24%.")


def s09(s, n):
    top = frame(s, n, "09 · МОДУЛЬ РЕШЕНИЙ", "Каждая мера оценивается в деньгах")
    y = top + 0.02
    fh = 1.12
    g = group(s, "Формула выгоды")
    card(g, ML, y, CW, fh, dark=True)
    tbox(g, ML + 0.4, y + 0.14, CW - 0.8, 0.5,
         [[("выгода", dict(color=ORANGE_D)), (" = (p до − p после) × выручка под риском", dict(color=WHITE))]],
         font=F_HEAD, size=24)
    tbox(g, ML + 0.4, y + 0.66, CW - 0.8, 0.34, "в план — до 3 мер с выгодой больше стоимости",
         size=16, color=TEXT2_D)
    ty = y + fh + 0.28
    widths = [4.25, 3.0, 2.2, CW - 9.45]
    head = dict(font=F_HEAD, size=14, color=WHITE)
    body = dict(size=15, color=TEXT)
    mgr = dict(font=F_HEAD, color=ORANGE)
    auto = dict(font=F_HEAD, color=BLUE)
    rows = [
        ["Мера", "Как оценивается эффект", "Стоимость", "Решает"],
        ["Расширить контент (+50% сюжета)", "what-if через модель", nb("180 k$"), [("менеджер", mgr)]],
        ["Мультиплеер / ещё платформа", "what-if", nb("120–250 k$"), [("менеджер", mgr)]],
        ["Перенос релиза 3 мес.", "допущение −25%", nb("300 k$"), [("менеджер", mgr)]],
        ["Расширенное QA", "−15%", nb("60 k$"), [("менеджер", mgr)]],
        ["Плейтест / превью для критиков", "−10% / −5%", nb("25 / 15 k$"), [("автоматически", auto)]],
    ]
    rh = (BOTTOM - 0.5 - ty - 0.46) / 5
    table(s, ML, ty, widths, [0.46] + [rh] * 5, rows, name="Таблица мер",
          fills=[DARK2, CARD, ROW_ALT, CARD, ROW_ALT, HL_BLUE], styles=[head] + [body] * 5,
          aligns=["l", "l", "r", "l"])
    tbox(s, ML, BOTTOM - 0.34, CW, 0.34,
         [[(nb("Порог согласования 50 k$"), dict(font=F_HEAD, color=TEXT)),
           ("; низкий риск → только мониторинг", dict(color=TEXT2))]], size=15, name="Порог согласования")
    return ("Прогноз сам по себе ничего не меняет, поэтому каждая мера оценивается в деньгах. Выгода — это "
            "снижение вероятности провала, умноженное на выручку под риском, и в план попадают до трёх мер, у "
            "которых выгода больше стоимости. Эффект контента, мультиплеера и новой платформы считается через "
            "what-if прямо в модели, а для переноса релиза, QA, плейтеста и превью это экспертные допущения. Всё "
            "дороже 50 k$ уходит на согласование менеджеру, дешёвые меры запускаются автоматически, а при низком "
            "риске остаётся только мониторинг.")


def s10(s, n):
    top = frame(s, n, "10 · AI-АГЕНТ И RAG", "LLM решает, инструменты и база знаний дают факты")
    y = top + 0.02
    callout_h = 0.66
    h = BOTTOM - callout_h - 0.28 - y
    # инструменты
    lw = 4.85
    g = group(s, "7 инструментов")
    card(g, ML, y, lw, h)
    tbox(g, ML + 0.32, y + 0.22, lw - 0.6, 0.42, "7 инструментов", font=F_HEAD, size=20)
    tools = ["get_prediction", "explain_prediction", "find_similar_games", "get_publisher_track_record",
             "evaluate_preventive_measures", "search_knowledge_base", "submit_action_plan"]
    ty = y + 0.8
    step = (h - 0.8 - 0.22) / len(tools)
    for i, t in enumerate(tools):
        runs = [(f"{i + 1:02d}  ", dict(color=ORANGE)), (t, dict(color=TEXT))]
        if t == "search_knowledge_base":
            runs.append((" (RAG)", dict(font=F_BODY, color=TEXT2)))
        tbox(g, ML + 0.32, ty + i * step, lw - 0.5, step, [runs], font=F_MONO, size=14, anchor="m")
    # три карточки справа
    rx = ML + lw + 0.3
    rw = SW - ML - rx
    gap = 0.22
    chh = (h - 2 * gap) / 3
    items = [("Модель", "Qwen2.5-Instruct (GGUF) через llama-cpp-python, локально на GPU", BLUE),
             ("RAG", "playbook мер, политика компании, факты из данных, прошлые решения менеджера; поиск TF-IDF",
              BLUE),
             ("Защиты", "только коды из каталога, план фиксируется всегда, низкий риск → мониторинг, без LLM — "
                        "rule-based агент", ORANGE)]
    for i, (hd, tx, col) in enumerate(items):
        yy = y + i * (chh + gap)
        g = group(s, f"Карточка: {hd}")
        card(g, rx, yy, rw, chh)
        circle(g, rx + 0.42, yy + 0.4, 0.2, col)
        tbox(g, rx + 0.65, yy + 0.2, rw - 0.95, 0.4, hd, font=F_HEAD, size=18)
        tbox(g, rx + 0.65, yy + 0.62, rw - 0.95, chh - 0.72, tx, size=15, color=TEXT2, ls=1.02)
    cy = BOTTOM - callout_h
    g = group(s, "Принцип: цифры из инструментов")
    card(g, ML, cy, CW, callout_h, dark=True)
    tbox(g, ML + 0.4, cy, CW - 0.8, callout_h,
         [[("Все цифры в отчёте берутся из инструментов и БД", dict(color=ORANGE_D)),
           (" — LLM их не пишет", dict(color=WHITE))]], font=F_HEAD, size=18, anchor="m")
    return ("Поверх модели работает AI-агент — локальная Qwen2.5-Instruct через llama-cpp-python на GPU. У него "
            "семь инструментов: прогноз, объяснение, похожие игры, история издателя, оценка мер, поиск по базе "
            "знаний и фиксация плана. База знаний — playbook мер, политика компании, факты из данных и прошлые "
            "решения менеджера, поиск по TF-IDF. Принцип простой: LLM решает и пишет текст, но все цифры в отчёте "
            "берутся из инструментов и базы данных. А защиты страхуют модель: только коды из каталога, план "
            "фиксируется всегда, при низком риске — мониторинг, а без LLM работает rule-based агент.")


def _flow_box(c, x, y, w, h, text, fill=CARD, line=BORDER, color=TEXT, size=14, font=F_BODY):
    shp = rect(c, x, y, w, h, fill=fill, line=line, line_w=1.0, radius=0.1)
    norm = fill_tf(shp.text_frame, text, margins=(0.12, 0.04, 0.12, 0.04), anchor="m", align="c",
                   size=size, color=color, font=font, ls=1.0)
    check_fit(f"блок «{text if isinstance(text, str) else '…'}»", norm, w - 0.24, h - 0.08)
    return shp


def s11(s, n):
    top = frame(s, n, "11 · АВТОМАТИЗАЦИЯ: n8n, ЧЕЛОВЕК В КОНТУРЕ, RPA",
                "Дорогие решения принимает человек, новые данные приходят сами")
    y = top + 0.0
    label(s, ML, y - 0.08, 8.0, "ЧЕЛОВЕК В КОНТУРЕ (HITL) · n8n", color=ORANGE, name="Подпись HITL")
    bh = 0.62
    up_y, lo_y = y + 0.3, y + 0.3 + bh + 0.26
    mid = (up_y + lo_y + bh) / 2
    g = group(s, "Схема HITL")
    xa, wa = ML, 1.3
    xb, wb = xa + wa + 0.42, 2.25
    xc, wc = xb + wb + 0.62, 3.35
    xd, wd = xc + wc + 0.42, 1.75
    xe = xd + wd + 0.42
    we = SW - ML - xe
    _flow_box(g, xa, mid - bh / 2, wa, bh, "Агент", font=F_HEAD, size=15)
    _flow_box(g, xb, mid - bh / 2, wb, bh, "Журнал (Google Sheets)")
    _flow_box(g, xc, up_y, wc, bh, [[("Дороже " + nb("50 k$") + ": ", dict(font=F_HEAD, color=ORANGE)),
                                     ("письмо менеджеру Approve / Reject", {})]], fill=HL_ORANGE, line=HL_ORANGE)
    _flow_box(g, xd, up_y, wd, bh, "API → n8n")
    _flow_box(g, xe, up_y, we, bh, "Задача команде")
    _flow_box(g, xc, lo_y, wc, bh, [[("Дешевле: ", dict(font=F_HEAD, color=BLUE)), ("запуск сразу", {})]],
              fill=HL_BLUE, line=HL_BLUE)
    _flow_box(g, xd, lo_y, wd + 0.42 + we, bh, "Письмо команде")
    arrow(g, xa + wa + 0.06, mid, xb - 0.06, mid, GRAY, 1.75)
    jx = xb + wb + 0.3
    polyline(g, [(xb + wb + 0.06, mid), (jx, mid), (jx, up_y + bh / 2), (xc - 0.06, up_y + bh / 2)], ORANGE, 1.75)
    polyline(g, [(jx, mid), (jx, lo_y + bh / 2), (xc - 0.06, lo_y + bh / 2)], BLUE, 1.75)
    arrow(g, xc + wc + 0.06, up_y + bh / 2, xd - 0.06, up_y + bh / 2, ORANGE, 1.75)
    arrow(g, xd + wd + 0.06, up_y + bh / 2, xe - 0.06, up_y + bh / 2, ORANGE, 1.75)
    arrow(g, xc + wc + 0.06, lo_y + bh / 2, xd - 0.06, lo_y + bh / 2, BLUE, 1.75)
    # RPA
    ry = lo_y + bh + 0.24
    label(s, ML, ry, 8.0, "RPA · КАЖДЫЙ ДЕНЬ 08:00", color=ORANGE, name="Подпись RPA")
    chips = ["CSV новых игр", "Проверка строк", "БД", "Прогноз", "Письмо о рискованных"]
    cy, chh = ry + 0.36, 0.52
    g = group(s, "Цепочка RPA")
    cx = ML
    for i, t in enumerate(chips):
        w = text_w(t, F_BODY, 14) + 0.42
        _flow_box(g, cx, cy, w, chh, t)
        if i < len(chips) - 1:
            arrow(g, cx + w + 0.05, cy + chh / 2, cx + w + 0.35, cy + chh / 2, GRAY, 1.5)
        cx += w + 0.4
    tbox(s, ML, cy + chh + 0.1, CW, 0.34,
         [[("Пример: ", dict(font=F_HEAD, color=TEXT)),
           (nb("9 строк") + " → " + nb("7 добавлено") + ", " + nb("2 отбраковано") + ", ", dict(color=TEXT2)),
           (nb("2 игры") + " с высоким риском", dict(font=F_HEAD, color=ORANGE))]],
         size=15, ls=1.0, name="Пример RPA")
    # Agentic AI
    ay = cy + chh + 0.56
    ah = BOTTOM - ay
    g = group(s, "AI-агент и Agentic AI")
    card(g, ML, ay, CW, ah)
    half = 4.3
    tbox(g, ML + 0.3, ay, half - 0.3, ah, [[("AI-агент", dict(font=F_HEAD, color=TEXT)),
                                             (" = одна LLM с инструментами", dict(color=TEXT2))]],
         size=15, anchor="m")
    tbox(g, ML + half + 0.1, ay, CW - half - 0.4, ah,
         [[("Agentic AI", dict(font=F_HEAD, color=ORANGE)),
           (" = вся система: событие → ML → агент → правила → n8n → человек → память", dict(color=TEXT2))]],
         size=15, anchor="m")
    return ("Дальше — автоматизация на n8n. Агент пишет план в журнал в Google Sheets; если мера дороже 50 k$, "
            "менеджер получает письмо с кнопками Approve и Reject, ответ через API уходит в n8n, и команда получает "
            "задачу, а дешёвые меры запускаются сразу. RPA каждый день в 08:00 забирает CSV новых игр, проверяет "
            "строки, пишет их в базу, делает прогноз и присылает письмо о рискованных. Например, из 9 строк 7 "
            "добавлено, 2 отбраковано, и 2 игры попали в высокий риск. Отсюда разница: AI-агент — это одна LLM с "
            "инструментами, а Agentic AI — вся система от события до человека и памяти.")


def s12(s, n):
    top = frame(s, n, "12 · ОЦЕНКА АГЕНТА · 30 ИГР 2013–2016", "LLM надёжна в процессе, но скромнее оптимума в выборе")
    y = top + 0.0
    tbox(s, ML, y, CW, 0.32, [[("Qwen2.5-3B · RTX 3060", dict(font=F_HEAD, color=TEXT)),
                               (" · 30 игр 2013–2016", dict(color=TEXT2))]], size=15, name="Условия оценки")
    lab_w = 1.75
    gap = 0.25
    tw = (CW - lab_w - 2 * gap) / 3
    concl_h = 0.78
    th = (BOTTOM - concl_h - 0.3 - (y + 0.5) - 0.25) / 2
    rows = [("ПРОЦЕСС", BLUE, [("15" + NBSP + "с", "время на игру"), ("30 из 30", "запуски в режиме LLM"),
                               ("30 из 30", "обращения к базе знаний")]),
            ("ВЫБОР", ORANGE, [("40%", "выгода плана от оптимума"), ("0.53", "совпадение мер (Jaccard)"),
                               ("10 из 10", "траты при низком риске заменены правилом")])]
    for r, (lab, col, tiles) in enumerate(rows):
        yy = y + 0.5 + r * (th + 0.25)
        label(s, ML, yy + th / 2 - 0.15, lab_w, lab, color=col, size=14, name=f"Ряд: {lab}")
        for k, (num, txt) in enumerate(tiles):
            x = ML + lab_w + k * (tw + gap)
            g = group(s, f"{lab}: {txt}")
            card(g, x, yy, tw, th)
            tbox(g, x + 0.3, yy + 0.16, tw - 0.6, 0.78, nb(num), font=F_HEAD, size=40, color=col, anchor="m")
            tbox(g, x + 0.3, yy + 0.98, tw - 0.6, th - 1.06, txt, size=15, color=TEXT2, ls=1.02)
    cy = BOTTOM - concl_h
    g = group(s, "Вывод")
    card(g, ML, cy, CW, concl_h, dark=True)
    tbox(g, ML + 0.4, cy, CW - 0.8, concl_h,
         [[("Вывод: ", dict(font=F_HEAD, color=ORANGE_D)),
           ("защиты нужны на практике, модуль решений — эталон, дорогие меры — за человеком",
            dict(color=WHITE))]], size=18, anchor="m")
    return ("Агента я проверил на 30 играх 2013–2016 годов с моделью Qwen2.5-3B на RTX 3060. По процессу всё "
            "надёжно: около 15 секунд на игру, все 30 запусков прошли в режиме LLM, и во всех 30 агент обращался к "
            "базе знаний. А вот выбор мер скромнее: выгода плана — 40% от оптимума, совпадение мер по Jaccard — "
            "0.53, и во всех 10 случаях с низким риском траты пришлось заменить правилом. Вывод: защиты нужны на "
            "практике, модуль решений — эталон, а дорогие меры остаются за человеком.")


def s13(s, n):
    top = frame(s, n, "13 · ВЕБ-ПРИЛОЖЕНИЕ", "Aliens: Colonial Marines (2013): риск 67%, реальная оценка 48")
    y = top + 0.0
    stack_h = 0.36
    stack_y = BOTTOM - stack_h
    cap_h = 0.5
    ih = stack_y - 0.28 - cap_h - y
    p1, p2 = IMG / "3_prediction.png", IMG / "4_agent.png"
    r1, r2 = 1440 / 1700, 1440 / 1100
    w1, w2 = ih * r1, ih * r2
    gap = 0.35
    x1 = ML
    x2 = x1 + w1 + gap
    picture(s, p1, x1, y, h=ih, name="Скриншот: прогноз")
    picture(s, p2, x2, y, h=ih, name="Скриншот: отчёт агента")
    tbox(s, x1, y + ih + 0.1, w1, cap_h, "Прогноз, SHAP-факторы и оценка мер в деньгах", size=13, color=TEXT2,
         ls=1.0, name="Подпись: прогноз")
    tbox(s, x2, y + ih + 0.1, w2, cap_h, "Отчёт агента: факты из инструментов и базы знаний, QA ждёт менеджера",
         size=13, color=TEXT2, ls=1.0, name="Подпись: отчёт агента")
    # KPI справа
    kx = x2 + w2 + 0.4
    kw = SW - ML - kx
    g = group(s, "Пример: риск и оценка")
    card(g, kx, y, kw, ih, dark=True)
    tbox(g, kx + 0.3, y + 0.3, kw - 0.6, 0.35, "Aliens: Colonial Marines", font=F_HEAD, size=15, color=TEXT2_D)
    half = (ih - 0.8) / 2
    for k, (num, col, txt) in enumerate((("67%", ORANGE_D, "риск по модели"),
                                         ("48", WHITE, "реальная оценка критиков"))):
        yy = y + 0.8 + k * half
        tbox(g, kx + 0.3, yy, kw - 0.6, 0.95, num, font=F_HEAD, size=48, color=col)
        tbox(g, kx + 0.3, yy + 0.92, kw - 0.6, 0.6, txt, size=15, color=WHITE)
    # стек
    stack = ["Docker Compose", "Streamlit RU/RO/EN", "FastAPI", nb("MLflow (102 запуска)"),
             nb("16 тестов") + " + GitHub Actions", nb("GPU RTX 3060")]
    g = group(s, "Технологический стек")
    sx = ML
    for t in stack:
        w = text_w(t, F_BODY, 13) + 0.36
        shp = rect(g, sx, stack_y, w, stack_h, fill=CARD, line=BORDER, radius=0.18)
        fill_tf(shp.text_frame, t, margins=(0.06, 0, 0.06, 0), anchor="m", align="c", size=13, color=TEXT)
        sx += w + 0.14
    if sx - 0.14 > SW - ML + 0.01:
        WARN.append(f"слайд 13: строка стека шире слайда ({sx - 0.14:.2f} in)")
    return ("Всё это собрано в веб-приложение. Пример — Aliens: Colonial Marines 2013 года: модель даёт риск 67%, "
            "и реальная оценка критиков действительно 48. Слева — прогноз, SHAP-факторы и оценка мер в деньгах; "
            "справа — отчёт агента, где факты взяты из инструментов и базы знаний, а QA ждёт решения менеджера. "
            "Под капотом Docker Compose, интерфейс Streamlit на трёх языках, FastAPI, MLflow со 102 запусками и "
            "16 тестов в GitHub Actions.")


def s14(s, n):
    top = frame(s, n, "14 · ОГРАНИЧЕНИЯ И РАЗВИТИЕ", "Инструмент приоритизации, а не оракул")
    y = top + 0.02
    h = BOTTOM - y
    gap = 0.3
    cw = (CW - gap) / 2
    cols = [
        ("Ограничения", False, ORANGE, "!", [
            "Только дорелизные признаки → тест PR\u2011AUC 0.29 (≈2× baseline)",
            "Длина игры известна для части игр, месяца релиза нет",
            "Эффект QA, плейтеста, PR — экспертные допущения",
            "What-if — корреляция, не причинность"]),
        ("Развитие", True, BLUE_D, "→", [
            "Свежие данные (после 2016) через RPA",
            "Дата релиза → настоящая сезонность",
            "Проверка мер на реальных исходах",
            "Переобучение по сигналу дрейфа"]),
    ]
    for i, (hd, dark, col, sym, items) in enumerate(cols):
        x = ML + i * (cw + gap)
        g = group(s, f"Колонка: {hd}")
        card(g, x, y, cw, h, dark=dark)
        tbox(g, x + 0.4, y + 0.3, cw - 0.8, 0.5, hd, font=F_HEAD, size=24, color=WHITE if dark else TEXT)
        iy = y + 1.05
        step = (h - 1.05 - 0.2) / len(items)
        for t in items:
            badge(g, x + 0.4 + 0.2, iy + 0.25, 0.4, col, sym, size=15, font=F_HEAD,
                  color=DARK2 if dark else WHITE)
            tbox(g, x + 0.85 + 0.15, iy + 0.02, cw - 1.4, step - 0.1, t, size=17,
                 color=WHITE if dark else TEXT, ls=1.05)
            iy += step
    return ("Теперь честно об ограничениях. Модель использует только дорелизные признаки, поэтому тест PR-AUC — "
            "0.29, это примерно вдвое лучше базовой линии, но не оракул, а инструмент приоритизации. Длина игры "
            "известна только для части игр, месяца релиза нет, эффект QA, плейтеста и PR — экспертные допущения, а "
            "what-if показывает корреляцию, а не причинность. Развитие: свежие данные после 2016 года через RPA, "
            "дата релиза для настоящей сезонности, проверка мер на реальных исходах и переобучение по сигналу "
            "дрейфа.")


def s15(s, n):
    set_bg(s, BG_DARK)
    deco_grid(s, 9.72, 0.78, cols=5, rows=7, size=0.5, gap=0.16,
              accents={(0, 2): ORANGE_D, (2, 4): BLUE_D, (4, 1): ORANGE_D})
    eyebrow(s, "15 · ИТОГ", x=0.8, y=0.8, w=8.0, color=ORANGE_D, size=16)
    arrow_st = dict(color=ORANGE_D)
    set_title(s, [[("Прогноз ", {}), ("→", arrow_st), (" объяснение ", {}), ("→", arrow_st)],
                  [("решение ", {}), ("→", arrow_st), (" действие", {})]],
              WHITE, x=0.8, y=1.75, w=8.7, size=44, ls=1.0)
    tbox(s, 0.8, 3.55, 8.5, 1.65,
         "Система находит рискованные игры в 2 раза лучше базовой линии, объясняет причины, запускает меры "
         "с человеком в контуре и сама получает новые данные", size=22, color=TEXT2_D, ls=1.12, name="Итог")
    tbox(s, 0.8, 5.55, 8.0, 0.65, "Спасибо! Вопросы?", font=F_HEAD, size=32, color=WHITE, name="Спасибо")
    tbox(s, 0.8, 6.3, 8.0, 0.4,
         [[("github.com/Dwarfpt/Machine-Learning-Master",
            dict(link="https://github.com/Dwarfpt/Machine-Learning-Master"))]],
         font=F_MONO, size=18, color=BLUE_D, name="Ссылка на репозиторий")
    return ("Итог: прогноз, объяснение, решение и действие собраны в одну систему. Она находит рискованные игры "
            "в 2 раза лучше базовой линии, объясняет причины, запускает меры с человеком в контуре и сама получает "
            "новые данные. Код открыт на GitHub. Спасибо за внимание — готов ответить на вопросы.")


SLIDES = [s01, s02, s03, s04, s05, s06, s07, s08, s09, s10, s11, s12, s13, s14, s15]


# ============================================================================= тема и свойства
def setup_theme(prs):
    part = prs.slide_master.part.part_related_by(RT.THEME)
    root = etree.fromstring(part.blob)
    a = "http://schemas.openxmlformats.org/drawingml/2006/main"
    ns = {"a": a}
    root.set("name", "Negative Review Guard")
    clr = root.find(".//a:clrScheme", ns)
    clr.set("name", "Negative Review Guard")
    scheme = {"dk1": TEXT, "lt1": WHITE, "dk2": DARK2, "lt2": BG, "accent1": ORANGE, "accent2": BLUE,
              "accent3": ORANGE_D, "accent4": BLUE_D, "accent5": TEXT2, "accent6": GRAY_L,
              "hlink": BLUE_D, "folHlink": TEXT2_D}
    for tag, val in scheme.items():
        el = clr.find(f"a:{tag}", ns)
        for ch in list(el):
            el.remove(ch)
        etree.SubElement(el, f"{{{a}}}srgbClr").set("val", val)
    fs = root.find(".//a:fontScheme", ns)
    fs.set("name", "Negative Review Guard")
    fs.find("a:majorFont/a:latin", ns).set("typeface", F_HEAD)
    fs.find("a:minorFont/a:latin", ns).set("typeface", F_BODY)
    part._blob = etree.tostring(root, xml_declaration=True, encoding="UTF-8", standalone=True)


def scale_masters(prs, k):
    """Шаблон python-pptx рассчитан на 4:3 — растягиваем макеты по ширине под 16:9."""
    masters = [prs.slide_master] + list(prs.slide_layouts)
    for m in masters:
        for shp in m.shapes:
            if shp.left is not None and shp.width is not None:
                shp.left = int(shp.left * k)
                shp.width = int(shp.width * k)
    prs.slide_master.background.fill.solid()
    prs.slide_master.background.fill.fore_color.rgb = RGBColor.from_string(BG)


def core_props(prs):
    cp = prs.core_properties
    now = dt.datetime.now().replace(microsecond=0)
    cp.author = "[ФИО студента]"
    cp.last_modified_by = "[ФИО студента]"
    cp.title = "Negative Review Guard — защита магистерской работы"
    cp.subject = ("Система прогнозирования негативных отзывов и автоматизированного выбора мер по их "
                  "предотвращению")
    cp.keywords = "машинное обучение; LightGBM; SHAP; AI-агент; RAG; n8n; RPA"
    cp.comments = ""
    cp.category = "Магистерская работа"
    cp.language = "ru-RU"
    cp.revision = 1
    cp.created = now
    cp.modified = now


def main():
    prs = Presentation()
    old_w = prs.slide_width
    prs.slide_width, prs.slide_height = Emu(12192000), Emu(6858000)
    setup_theme(prs)
    scale_masters(prs, 12192000 / old_w)
    layout = prs.slide_layouts[5]  # «Только заголовок»
    for i, fn in enumerate(SLIDES, 1):
        CUR["slide"] = i
        s = prs.slides.add_slide(layout)
        notes = fn(s, i)
        s.notes_slide.notes_text_frame.text = notes
    core_props(prs)
    prs.save(OUT)
    print(f"Сохранено: {OUT} — слайдов: {len(prs.slides)}")
    if WARN:
        print("Предупреждения о вместимости текста:")
        for w in WARN:
            print("  -", w)
    else:
        print("Проверка вместимости текста: без замечаний")


if __name__ == "__main__":
    main()
