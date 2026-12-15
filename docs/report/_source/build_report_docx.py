# -*- coding: utf-8 -*-
"""Генератор пояснительной записки (ГОСТ 7.32-2017) к проекту Negative Review Guard.

Запуск из корня проекта:
    .venv\\Scripts\\python.exe docs\\report\\_source\\build_report_docx.py            # .docx + обновление оглавления и PDF в Word
    .venv\\Scripts\\python.exe docs\\report\\_source\\build_report_docx.py --no-word  # только .docx (оглавление не обновлено)

Все числа берутся из файлов проекта: artifacts/*.json, reports/*.json и *.csv, artifacts/model.joblib (метаданные),
data/games.db (только чтение), docs/DEMO.md. Рисунки строятся в docs/report/img/.
"""
from __future__ import annotations

import argparse
import json
import re
import sqlite3
import subprocess
import sys
from pathlib import Path
from xml.sax.saxutils import escape

import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt  # noqa: E402
import pandas as pd  # noqa: E402
from matplotlib.patches import FancyBboxPatch  # noqa: E402
from PIL import Image  # noqa: E402

from docx import Document  # noqa: E402
from docx.enum.table import WD_TABLE_ALIGNMENT, WD_CELL_VERTICAL_ALIGNMENT  # noqa: E402
from docx.enum.text import WD_ALIGN_PARAGRAPH, WD_LINE_SPACING, WD_TAB_ALIGNMENT  # noqa: E402
from docx.oxml import OxmlElement, parse_xml  # noqa: E402
from docx.oxml.ns import qn  # noqa: E402
from docx.shared import Cm, Mm, Pt, RGBColor  # noqa: E402

ROOT = Path(__file__).resolve().parents[3]
OUT_DIR = Path(__file__).resolve().parents[1]
IMG = Path(__file__).resolve().parent / "img"
DOCX = OUT_DIR / "Negative_Review_Guard_report.docx"
PDF = OUT_DIR / "pdf" / "Negative_Review_Guard_report.pdf"
sys.path.insert(0, str(ROOT))

TEXT_W_CM = 16.5  # 210 - 30 - 15 мм
W_NS = "http://schemas.openxmlformats.org/wordprocessingml/2006/main"
M_NS = "http://schemas.openxmlformats.org/officeDocument/2006/math"
FONT = "Times New Roman"


# ----------------------------------------------------------------------------------------------- данные
def jload(rel):
    return json.loads((ROOT / rel).read_text(encoding="utf-8"))


MC = {r["model"]: r for r in jload("artifacts/model_comparison.json")}
CURVES = jload("artifacts/curves.json")
REG = jload("artifacts/regression_comparison.json")
SHAP = {r["feature"]: r["mean_abs_shap"] for r in jload("artifacts/shap_global.json")}
DQ = jload("reports/data_quality.json")
INTEG = jload("reports/data_integration.json")
AGENT = jload("reports/agent_eval_3b.json")
AUTOML = jload("reports/automl_summary.json")
AUTOML2 = jload("reports/automl_more_summary.json")
PYC_CLF = pd.read_csv(ROOT / "reports/automl_classification.csv")
PYC_REG = pd.read_csv(ROOT / "reports/automl_regression.csv")
TRAIN_LOG = (ROOT / "reports/train_log.txt").read_text(encoding="utf-8", errors="replace")
DEMO_MD = (ROOT / "docs/DEMO.md").read_text(encoding="utf-8")


def load_model_meta():
    import joblib
    b = joblib.load(ROOT / "artifacts/model.joblib")
    return {k: v for k, v in b.items() if not hasattr(v, "predict") and not hasattr(v, "transform")}


META = load_model_meta()
CAL = {k.replace("test_", ""): v for k, v in META["calibrated_test_metrics"].items()}
THR = float(META["threshold"])

from nrg import config, i18n  # noqa: E402
from nrg.actions import CATALOG, requires_approval  # noqa: E402

FEAT_RU = {k: v[0] for k, v in i18n.FEATURES.items()}
MEAS_RU = {k: v[0][0] for k, v in i18n.MEASURES.items()}

m = re.search(r"Train <(\d+): (\d+) \(neg ([\d.]+)%\) \| Test \d+\+: (\d+) \(neg ([\d.]+)%\)", TRAIN_LOG)
TEST_YEAR, N_TRAIN, NEG_TRAIN, N_TEST, NEG_TEST = int(m[1]), int(m[2]), float(m[3]), int(m[4]), float(m[5])
N_POS_TEST = CURVES["Baseline (majority)"]["confusion"][1][0] + CURVES["Baseline (majority)"]["confusion"][1][1]
TP = round(CAL["recall"] * N_POS_TEST)
FP = round(TP / CAL["precision"]) - TP
FN = N_POS_TEST - TP
TN = N_TEST - N_POS_TEST - FP


def db_query(sql):
    con = sqlite3.connect(f"file:{(ROOT / 'data/games.db').as_posix()}?mode=ro", uri=True)
    try:
        return pd.read_sql_query(sql, con)
    finally:
        con.close()


SCORED = db_query("select release_year, release_console, metrics_review_score s, metrics_sales sales "
                  "from games where metrics_review_score is not null")
SCORED["neg"] = SCORED["s"] < config.NEGATIVE_THRESHOLD
MED_GOOD = SCORED.loc[~SCORED.neg & SCORED.sales.notna(), "sales"].median()
MED_NEG = SCORED.loc[SCORED.neg & SCORED.sales.notna(), "sales"].median()
BY_YEAR = SCORED.groupby("release_year").agg(n=("neg", "size"), neg=("neg", "mean")).reset_index()


def nf(x, d=3):
    """Число в русском формате (десятичная запятая)."""
    s = f"{x:.{d}f}"
    if s.lstrip("-").strip("0.") == "":
        s = s.lstrip("-")
    return s.replace(".", ",")


def pct(x, d=1):
    return f"{x * 100:.{d}f}".replace(".", ",") + " %"


def thousands(n):
    return f"{int(n):,}".replace(",", " ")


# ----------------------------------------------------------------------------------------------- рисунки
from matplotlib.ticker import FuncFormatter  # noqa: E402
COMMA = FuncFormatter(lambda v, _: f"{v:g}".replace(".", ","))
plt.rcParams.update({"font.family": FONT, "font.size": 10, "axes.spines.top": False, "axes.spines.right": False,
                     "savefig.dpi": 220, "axes.edgecolor": "#333333"})


def fig_years(path):
    d = BY_YEAR[(BY_YEAR.release_year >= 2000)]
    fig, ax = plt.subplots(figsize=(16 / 2.54, 5.8 / 2.54))
    ax2 = ax.twinx()
    ax2.bar(d.release_year, d.n, color="#d9d9d9", width=0.75, zorder=1)
    ax2.set_ylabel("Число игр с оценкой", color="#555555")
    ax2.spines["top"].set_visible(False)
    ax2.spines["right"].set_visible(True)
    ax2.set_ylim(0, 1000)
    ax.set_zorder(ax2.get_zorder() + 1)
    ax.patch.set_visible(False)
    ax.plot(d.release_year, d.neg * 100, color="black", marker="o", ms=3, lw=1.5)
    ax.axvline(TEST_YEAR - 0.5, color="black", ls="--", lw=1)
    ax.text(TEST_YEAR - 0.8, 46, f"обучение (до {TEST_YEAR} г.)", ha="right", fontsize=9)
    ax.text(TEST_YEAR - 0.2, 46, "тест", ha="left", fontsize=9)
    ax.set_ylim(0, 50)
    ax.set_ylabel("Доля оценок ниже 60, %")
    ax.set_xlabel("Год выпуска")
    ax.set_xticks(range(2000, 2017, 2))
    fig.tight_layout()
    fig.savefig(path)
    plt.close(fig)


CURVE_MODELS = [("LightGBM (tuned)", "LightGBM (настроенная)", "black", "-", 1.8),
                ("XGBoost (tuned)", "XGBoost (настроенная)", "#1f4e79", "--", 1.3),
                ("Random Forest (tuned)", "Random Forest (настроенная)", "#7f7f7f", "-.", 1.3),
                ("Logistic Regression", "Логистическая регрессия", "#a6a6a6", ":", 1.6)]


def fig_curves(path):
    fig, (a1, a2) = plt.subplots(1, 2, figsize=(16 / 2.54, 7 / 2.54))
    for key, label, col, ls, lw in CURVE_MODELS:
        c = CURVES[key]
        a1.plot(c["roc"]["fpr"], c["roc"]["tpr"], color=col, ls=ls, lw=lw,
                label=f"{label}: {nf(MC[key]['test_roc_auc'])}")
        a2.plot(c["pr"]["recall"], c["pr"]["precision"], color=col, ls=ls, lw=lw,
                label=f"{label}: {nf(MC[key]['test_pr_auc'])}")
    a1.plot([0, 1], [0, 1], color="#bfbfbf", lw=0.8)
    a2.axhline(N_POS_TEST / N_TEST, color="#bfbfbf", lw=0.8)
    a1.set(xlabel="Доля ложных срабатываний", ylabel="Полнота", title="а) ROC-кривые (ROC-AUC)")
    a2.set(xlabel="Полнота", ylabel="Точность", title="б) PR-кривые (PR-AUC)", ylim=(0, 1))
    for a in (a1, a2):
        a.xaxis.set_major_formatter(COMMA)
        a.yaxis.set_major_formatter(COMMA)
        a.title.set_fontsize(10)
        a.legend(fontsize=7, frameon=False, loc="lower right" if a is a1 else "upper right")
    fig.tight_layout()
    fig.savefig(path)
    plt.close(fig)


def fig_shap(path, top=12):
    items = sorted(SHAP.items(), key=lambda kv: kv[1], reverse=True)[:top]
    labels = [FEAT_RU.get(k, k) for k, _ in items][::-1]
    vals = [v for _, v in items][::-1]
    fig, ax = plt.subplots(figsize=(16 / 2.54, 7.2 / 2.54))
    ax.barh(labels, vals, color="#595959", height=0.65)
    for y, v in enumerate(vals):
        ax.text(v + 0.01, y, nf(v), va="center", fontsize=8)
    ax.set_xlabel("Среднее |SHAP| (вклад в логит вероятности)")
    ax.xaxis.set_major_formatter(COMMA)
    ax.tick_params(axis="y", labelsize=9)
    fig.tight_layout()
    fig.savefig(path)
    plt.close(fig)


def fig_arch(path):
    fig, ax = plt.subplots(figsize=(16 / 2.54, 9.4 / 2.54))
    ax.set_xlim(0, 16)
    ax.set_ylim(0, 9.4)
    ax.axis("off")
    W, H = 4.0, 1.1
    X = (2.2, 8.0, 13.8)
    boxes = {
        "user": (8.0, 8.65, 15.4, "Пользователи: аналитик, менеджер"),
        "ui": (X[0], 6.7, W, "Streamlit (порт 8501)\nинтерфейс RU / RO / EN"),
        "api": (X[1], 6.7, W, "FastAPI (порт 8000)\nREST API, 13 методов"),
        "n8n": (X[2], 6.7, W, "n8n (порт 5678)\n3 сценария"),
        "agent": (X[0], 4.55, W, "AI-агент Qwen2.5-3B\nllama.cpp, GPU (порт 8081)"),
        "core": (X[1], 4.55, W, "Пакет nrg: признаки, модель,\nSHAP, модуль решений"),
        "mail": (X[2], 4.55, W, "Почта (SMTP, Mailpit),\nжурнал Google Sheets"),
        "kb": (X[0], 2.4, W, "База знаний (RAG)"),
        "db": (X[1], 2.4, W, "SQLite games.db\nигры, прогнозы, меры"),
        "ml": (X[2], 2.4, W, "model.joblib,\nMLflow (порт 5000)"),
        "src": (8.0, 0.55, 15.4, "Источники: Kaggle, CORGIS, входящие CSV-файлы (RPA)"),
    }
    for k, (x, y, w, t) in boxes.items():
        ax.add_patch(FancyBboxPatch((x - w / 2, y - H / 2), w, H, boxstyle="round,pad=0.02,rounding_size=0.15",
                                    fc="#d9d9d9" if k in ("api", "core") else "#f2f2f2", ec="black", lw=0.9))
        ax.text(x, y, t, ha="center", va="center", fontsize=8.5)

    def edge(k, side):
        x, y, w, _ = boxes[k]
        return {"l": (x - w / 2, y), "r": (x + w / 2, y), "t": (x, y + H / 2), "b": (x, y - H / 2)}[side]

    def arr(p1, p2, both=False, txt=None, off=(0, 0.22)):
        ax.annotate("", xy=p2, xytext=p1, arrowprops=dict(arrowstyle="<|-|>" if both else "-|>", color="black",
                                                          lw=0.9, shrinkA=0, shrinkB=0, mutation_scale=9))
        if txt:
            ax.text((p1[0] + p2[0]) / 2 + off[0], (p1[1] + p2[1]) / 2 + off[1], txt, ha="center", fontsize=7.5)

    top_user = 8.65 - H / 2
    arr((X[0], top_user), edge("ui", "t"), both=True)
    arr(edge("n8n", "t"), (X[2], top_user), txt="письма со ссылками", off=(1.3, 0))
    arr(edge("ui", "r"), edge("api", "l"), both=True)
    arr(edge("api", "r"), edge("n8n", "l"), both=True, txt="вебхуки")
    arr(edge("n8n", "b"), edge("mail", "t"))
    arr(edge("api", "b"), edge("core", "t"), both=True)
    arr((X[1] - 1.6, 6.7 - H / 2), (X[0] + 0.8, 4.55 + H / 2))
    arr(edge("agent", "r"), edge("core", "l"), both=True, txt="инструменты")
    arr(edge("agent", "b"), edge("kb", "t"), both=True)
    arr(edge("core", "b"), edge("db", "t"), both=True)
    arr((X[1] + 1.6, 4.55 - H / 2), (X[2] - 0.8, 2.4 + H / 2), both=True)
    arr((8.0, 0.55 + H / 2), edge("db", "b"))
    fig.tight_layout(pad=0.1)
    fig.savefig(path)
    plt.close(fig)


def crop(src, box, path):
    Image.open(ROOT / src).crop(box).save(path)


def build_figures():
    IMG.mkdir(exist_ok=True)
    fig_years(IMG / "fig_years.png")
    fig_curves(IMG / "fig_curves.png")
    fig_shap(IMG / "fig_shap.png")
    fig_arch(IMG / "fig_arch.png")
    crop("docs/img/3_prediction.png", (370, 525, 1370, 1140), IMG / "fig_ui_prediction.png")
    crop("docs/img/3_prediction.png", (370, 1172, 1370, 1548), IMG / "fig_ui_measures.png")


# ----------------------------------------------------------------------------------------------- docx-утилиты
def set_rfonts(rpr):
    rf = rpr.find(qn("w:rFonts"))
    if rf is None:
        rf = OxmlElement("w:rFonts")
        rpr.insert(0, rf)
    for a in ("asciiTheme", "hAnsiTheme", "eastAsiaTheme", "cstheme"):
        if rf.get(qn("w:" + a)) is not None:
            del rf.attrib[qn("w:" + a)]
    for a in ("ascii", "hAnsi", "eastAsia", "cs"):
        rf.set(qn("w:" + a), FONT)


def set_black(rpr):
    for c in rpr.findall(qn("w:color")):
        rpr.remove(c)
    col = OxmlElement("w:color")
    col.set(qn("w:val"), "000000")
    rpr.append(col)


def add_ppr_flag(ppr, tag):
    """Вставка элемента pPr с соблюдением порядка схемы."""
    seq = list(ppr._tag_seq) if hasattr(ppr, "_tag_seq") else []
    el = OxmlElement(tag)
    if tag in seq:
        ppr.insert_element_before(el, *seq[seq.index(tag) + 1:])
    else:
        ppr.append(el)
    return el


def add_field(par, instr, result="", size=None, bold=False):
    def run():
        r = par.add_run()
        if size:
            r.font.size = Pt(size)
        r.bold = bold
        return r
    r = run()
    fc = OxmlElement("w:fldChar")
    fc.set(qn("w:fldCharType"), "begin")
    r._r.append(fc)
    r = run()
    it = OxmlElement("w:instrText")
    it.set(qn("xml:space"), "preserve")
    it.text = f" {instr} "
    r._r.append(it)
    if result is not None:
        r = run()
        fc = OxmlElement("w:fldChar")
        fc.set(qn("w:fldCharType"), "separate")
        r._r.append(fc)
        r = run()
        r.text = result
    r = run()
    fc = OxmlElement("w:fldChar")
    fc.set(qn("w:fldCharType"), "end")
    r._r.append(fc)


def fmt(par, *, align=None, indent=None, left=None, before=None, after=None, spacing=None, keep_next=None,
        page_break=None, keep_together=None):
    pf = par.paragraph_format
    if align is not None:
        pf.alignment = align
    if indent is not None:
        pf.first_line_indent = indent
    if left is not None:
        pf.left_indent = left
    if before is not None:
        pf.space_before = Pt(before)
    if after is not None:
        pf.space_after = Pt(after)
    if spacing is not None:
        pf.line_spacing = spacing
    if keep_next is not None:
        pf.keep_with_next = keep_next
    if keep_together is not None:
        pf.keep_together = keep_together
    if page_break is not None:
        pf.page_break_before = page_break
    return par


class Report:
    def __init__(self):
        self.doc = Document()
        self.fig_n = 0
        self.tab_n = 0
        self.app_tab = {}
        self.formula_n = 0
        self.cites: dict[str, int] = {}
        self.appendix_n = 0
        self._setup()

    # ---------------------------------------------------------------- стили и страница
    def _setup(self):
        d = self.doc
        s = d.sections[0]
        s.page_width, s.page_height = Mm(210), Mm(297)
        s.left_margin, s.right_margin, s.top_margin, s.bottom_margin = Mm(30), Mm(15), Mm(20), Mm(20)
        s.header_distance, s.footer_distance = Mm(10), Mm(10)
        s.different_first_page_header_footer = True

        styles = d.styles.element
        rpr_def = styles.find(qn("w:docDefaults")).find(qn("w:rPrDefault")).find(qn("w:rPr"))
        set_rfonts(rpr_def)
        lang = rpr_def.find(qn("w:lang"))
        if lang is None:
            lang = OxmlElement("w:lang")
            rpr_def.append(lang)
        lang.set(qn("w:val"), "ru-RU")

        normal = d.styles["Normal"]
        normal.font.name = FONT
        normal.font.size = Pt(14)
        set_rfonts(normal.element.get_or_add_rPr())
        set_black(normal.element.get_or_add_rPr())
        pf = normal.paragraph_format
        pf.first_line_indent = Cm(1.25)
        pf.alignment = WD_ALIGN_PARAGRAPH.JUSTIFY
        pf.line_spacing_rule = WD_LINE_SPACING.ONE_POINT_FIVE
        pf.space_before = pf.space_after = Pt(0)
        pf.widow_control = True

        for name, pb in (("Heading 1", True), ("Heading 2", False)):
            h = d.styles[name]
            h.font.name = FONT
            h.font.size = Pt(14)
            h.font.bold = True
            h.font.italic = False
            rpr = h.element.get_or_add_rPr()
            set_rfonts(rpr)
            set_black(rpr)
            p = h.paragraph_format
            p.alignment = WD_ALIGN_PARAGRAPH.LEFT
            p.first_line_indent = Cm(1.25)
            p.left_indent = Cm(0)
            p.line_spacing_rule = WD_LINE_SPACING.ONE_POINT_FIVE
            p.space_before = Pt(0 if pb else 12)
            p.space_after = Pt(12)
            p.keep_with_next = True
            p.page_break_before = pb
            add_ppr_flag(h.element.get_or_add_pPr(), "w:suppressAutoHyphens")

        # стили оглавления (имена встроенных стилей Word: "toc 1", "toc 2")
        tab_pos = int(TEXT_W_CM / 2.54 * 1440)
        for lvl, left in ((1, 0), (2, 283)):
            styles.append(parse_xml(
                f'<w:style xmlns:w="{W_NS}" w:type="paragraph" w:styleId="TOC{lvl}"><w:name w:val="toc {lvl}"/>'
                f'<w:basedOn w:val="Normal"/><w:next w:val="Normal"/><w:uiPriority w:val="39"/><w:unhideWhenUsed/>'
                f'<w:pPr><w:tabs><w:tab w:val="right" w:leader="dot" w:pos="{tab_pos}"/></w:tabs>'
                f'<w:spacing w:before="0" w:after="0" w:line="360" w:lineRule="auto"/>'
                f'<w:ind w:left="{left}" w:right="567" w:hanging="0" w:firstLine="0"/><w:jc w:val="left"/></w:pPr>'
                f'</w:style>'))

        # автоматическая расстановка переносов
        st = d.settings.element
        dts = st.find(qn("w:defaultTabStop"))
        for tag in ("w:doNotHyphenateCaps", "w:autoHyphenation"):
            el = OxmlElement(tag)
            if dts is not None:
                dts.addnext(el)
            else:
                st.insert(0, el)

        cp = d.core_properties
        cp.author = "[ФИО студента]"
        cp.last_modified_by = "[ФИО студента]"
        cp.title = ("Система прогнозирования негативных отзывов критиков о видеоиграх и автоматизированного "
                    "выбора мер по их предотвращению (Negative Review Guard)")
        cp.subject = "Магистерская диссертация. Пояснительная записка"
        cp.keywords = "машинное обучение; видеоигры; оценки критиков; AI-агент; RAG; RPA"
        cp.comments = ""
        cp.category = ""

        # нижний колонтитул: номер страницы по центру; на титуле — город и год
        fp = s.footer.paragraphs[0]
        fmt(fp, align=WD_ALIGN_PARAGRAPH.CENTER, indent=Cm(0), spacing=1.0)
        add_field(fp, "PAGE", "1", size=12)
        ff = s.first_page_footer.paragraphs[0]
        fmt(ff, align=WD_ALIGN_PARAGRAPH.CENTER, indent=Cm(0), spacing=1.0)
        ff.add_run("[Город] – 2026")

    # ---------------------------------------------------------------- текст
    def cite(self, keys):
        nums = []
        for k in keys.split(","):
            k = k.strip()
            if k not in self.cites:
                self.cites[k] = len(self.cites) + 1
            nums.append(self.cites[k])
        return "[" + ", ".join(str(n) for n in sorted(nums)) + "]"

    def _expand(self, text):
        text = re.sub(r" (%|гг\.|г\.)", "\u00a0\\1", text)
        return re.sub(r"\{c:([^}]+)\}", lambda mm: self.cite(mm[1]), text)

    def p(self, text, **kw):
        par = self.doc.add_paragraph()
        self._runs(par, self._expand(text))
        return fmt(par, **kw)

    @staticmethod
    def _runs(par, text):
        """Поддержка *курсива* в тексте."""
        for i, part in enumerate(re.split(r"\*([^*]+)\*", text)):
            if part:
                r = par.add_run(part)
                r.italic = bool(i % 2)

    def items(self, lines, **kw):
        for t in lines:
            self.p("– " + t, **kw)

    def h1(self, text):
        return self.doc.add_paragraph(text, style="Heading 1")

    def h2(self, text):
        return self.doc.add_paragraph(text, style="Heading 2")

    def structural(self, text, toc=True):
        """Структурный элемент: прописными, полужирный, по центру, с новой страницы."""
        if toc:
            par = self.doc.add_paragraph(text, style="Heading 1")
        else:
            par = self.doc.add_paragraph()
            r = par.add_run(text)
            r.bold = True
            fmt(par, page_break=True, keep_next=True, after=12)
        return fmt(par, align=WD_ALIGN_PARAGRAPH.CENTER, indent=Cm(0))

    def appendix(self, title):
        letter = "АБВГДЕЖИК"[self.appendix_n]
        self.appendix_n += 1
        par = self.doc.add_paragraph()
        r = par.add_run(f"ПРИЛОЖЕНИЕ {letter}")
        r.bold = True
        add_field(par, f'TC "ПРИЛОЖЕНИЕ {letter} {title}" \\l 1', result=None)
        fmt(par, align=WD_ALIGN_PARAGRAPH.CENTER, indent=Cm(0), page_break=True, keep_next=True)
        add_ppr_flag(par._p.get_or_add_pPr(), "w:suppressAutoHyphens")
        t = self.doc.add_paragraph()
        t.add_run(title).bold = True
        fmt(t, align=WD_ALIGN_PARAGRAPH.CENTER, indent=Cm(0), after=12, keep_next=True)
        self.app_tab[letter] = 0
        return letter

    # ---------------------------------------------------------------- рисунки, таблицы, формулы
    def next_fig(self):
        return self.fig_n + 1

    def next_tab(self):
        return self.tab_n + 1

    def figure(self, path, caption, width_cm=16.0):
        self.fig_n += 1
        par = self.doc.add_paragraph()
        par.add_run().add_picture(str(path), width=Cm(width_cm))
        fmt(par, align=WD_ALIGN_PARAGRAPH.CENTER, indent=Cm(0), spacing=1.0, before=6, keep_next=True)
        cap = self.doc.add_paragraph(f"Рисунок {self.fig_n} – {caption}")
        fmt(cap, align=WD_ALIGN_PARAGRAPH.CENTER, indent=Cm(0), spacing=1.0, before=6, after=12, keep_together=True)
        add_ppr_flag(cap._p.get_or_add_pPr(), "w:suppressAutoHyphens")

    def table(self, title, header, rows, widths, align=None, letter=None, font=12):
        if letter:
            self.app_tab[letter] += 1
            num = f"{letter}.{self.app_tab[letter]}"
        else:
            self.tab_n += 1
            num = str(self.tab_n)
        self.total_tables = getattr(self, "total_tables", 0) + 1
        t = self.doc.add_paragraph(f"Таблица {num} – {title}")
        fmt(t, align=WD_ALIGN_PARAGRAPH.LEFT, indent=Cm(0), spacing=1.0, before=6, after=3, keep_next=True)
        add_ppr_flag(t._p.get_or_add_pPr(), "w:suppressAutoHyphens")
        tbl = self.doc.add_table(rows=1 + len(rows), cols=len(header))
        tbl.style = "Table Grid"
        tbl.alignment = WD_TABLE_ALIGNMENT.CENTER
        tbl.autofit = False
        scale = TEXT_W_CM / sum(widths)
        widths = [w * scale for w in widths]
        align = align or ["l"] + ["c"] * (len(header) - 1)
        amap = {"l": WD_ALIGN_PARAGRAPH.LEFT, "c": WD_ALIGN_PARAGRAPH.CENTER, "r": WD_ALIGN_PARAGRAPH.RIGHT}
        for ri, row in enumerate([header] + rows):
            tr = tbl.rows[ri]
            trpr = tr._tr.get_or_add_trPr()
            trpr.append(OxmlElement("w:cantSplit"))
            if ri == 0:
                trpr.append(OxmlElement("w:tblHeader"))
            last = ri == len(rows)
            for ci, val in enumerate(row):
                cell = tr.cells[ci]
                cell.width = Cm(widths[ci])
                cell.vertical_alignment = WD_CELL_VERTICAL_ALIGNMENT.CENTER
                par = cell.paragraphs[0]
                self._runs(par, str(val))
                for r in par.runs:
                    r.font.size = Pt(font)
                    if ri == 0:
                        r.bold = True
                fmt(par, align=WD_ALIGN_PARAGRAPH.CENTER if ri == 0 else amap[align[ci]], indent=Cm(0),
                    spacing=1.0, keep_next=not last)
                add_ppr_flag(par._p.get_or_add_pPr(), "w:suppressAutoHyphens") if ri == 0 else None
                if ri == 0:
                    tcpr = cell._tc.get_or_add_tcPr()
                    shd = OxmlElement("w:shd")
                    shd.set(qn("w:val"), "clear")
                    shd.set(qn("w:color"), "auto")
                    shd.set(qn("w:fill"), "E7E6E6")
                    tcpr.append(shd)
        for ci, w in enumerate(widths):
            tbl.columns[ci].width = Cm(w)
        sp = self.doc.add_paragraph()
        fmt(sp, indent=Cm(0), spacing=Pt(8), before=0, after=0)
        sp.paragraph_format.line_spacing_rule = WD_LINE_SPACING.EXACTLY
        return tbl

    def formula(self, omml, where=None):
        self.formula_n += 1
        tbl = self.doc.add_table(rows=1, cols=2)
        tbl.autofit = False
        tbl.alignment = WD_TABLE_ALIGNMENT.CENTER
        for cell, w in zip(tbl.rows[0].cells, (15.0, 1.5)):
            cell.width = Cm(w)
            cell.vertical_alignment = WD_CELL_VERTICAL_ALIGNMENT.CENTER
        for col, w in zip(tbl.columns, (15.0, 1.5)):
            col.width = Cm(w)
        c1, c2 = tbl.rows[0].cells
        p1 = c1.paragraphs[0]
        fmt(p1, indent=Cm(0), align=WD_ALIGN_PARAGRAPH.CENTER, spacing=1.0, before=4, after=4, keep_next=True)
        p1._p.append(parse_xml(f'<m:oMathPara xmlns:m="{M_NS}" xmlns:w="{W_NS}"><m:oMathParaPr><m:jc m:val="center"/>'
                               f'</m:oMathParaPr><m:oMath>{omml}</m:oMath></m:oMathPara>'))
        p2 = c2.paragraphs[0]
        p2.add_run(f"({self.formula_n})")
        fmt(p2, indent=Cm(0), align=WD_ALIGN_PARAGRAPH.RIGHT, spacing=1.0, keep_next=True)
        if where:
            self.p("где " + where, indent=Cm(0))
        return self.formula_n


# ------------------------------------------------------------------------------------------- OMML
def mr(t, plain=False):
    sty = '<m:rPr><m:sty m:val="p"/></m:rPr>' if plain else ""
    return (f'{sty.replace("</m:rPr>", "</m:rPr>")}' if False else "") + (
        f'<m:r>{sty}<w:rPr><w:rFonts w:ascii="Cambria Math" w:hAnsi="Cambria Math"/><w:sz w:val="28"/>'
        f'</w:rPr><m:t xml:space="preserve">{escape(t)}</m:t></m:r>')


def mf(n, d):
    return f"<m:f><m:num>{n}</m:num><m:den>{d}</m:den></m:f>"


def msub(b, s):
    return f"<m:sSub><m:e>{b}</m:e><m:sub>{s}</m:sub></m:sSub>"


def msup(b, s):
    return f"<m:sSup><m:e>{b}</m:e><m:sup>{s}</m:sup></m:sSup>"


def mpar(x):
    return f"<m:d><m:e>{x}</m:e></m:d>"


def msum(sub, body):
    return (f'<m:nary><m:naryPr><m:chr m:val="∑"/><m:supHide m:val="1"/></m:naryPr><m:sub>{sub}</m:sub><m:sup/>'
            f"<m:e>{body}</m:e></m:nary>")


def mfunc(name, arg):
    return f"<m:func><m:fName>{mr(name, plain=True)}</m:fName><m:e>{arg}</m:e></m:func>"


# ------------------------------------------------------------------------------------------- содержание
def build(rep: Report):
    d = rep.doc
    c = rep.cite
    lgb = MC["LightGBM (tuned)"]
    base = MC["Baseline (majority)"]
    stage1 = [r for k, r in MC.items() if r["stage"] == "1-compare" and r["family"] != "baseline"]
    families = sorted({r["family"] for r in stage1})
    n_neg = DQ["target"]["n_negative"]
    neg_rate = DQ["target"]["negative_rate"]
    sm = AGENT["summary"]
    runs = AGENT["runs"]
    rag_runs = sum("search_knowledge_base" in r["tools_called"] for r in runs)
    lazy, h2o = AUTOML2["lazypredict"], AUTOML2["h2o"]
    n_lazy = lazy["classification"]["n_models"] + lazy["regression"]["n_models"]
    n_h2o = h2o["classification"]["n_models"] + h2o["regression"]["n_models"]
    n_pyc = len(PYC_CLF) + len(PYC_REG)
    total_automl = AUTOML2["total_models_trained"]
    assert total_automl == n_lazy + n_h2o
    best_reg = min(REG, key=lambda r: r["cv_mae"])
    shap_sorted = sorted(SHAP.items(), key=lambda kv: kv[1], reverse=True)
    ratio = MED_GOOD / MED_NEG
    yr = BY_YEAR.set_index("release_year")["neg"]
    early = yr.loc[2006:2010]
    late = yr.loc[2013:2016]

    # ================================================================ ТИТУЛЬНЫЙ ЛИСТ
    def tp(text, *, bold=False, size=14, align=WD_ALIGN_PARAGRAPH.CENTER, left=None, before=0, caps=False):
        par = d.add_paragraph()
        r = par.add_run(text)
        r.bold = bold
        r.font.size = Pt(size)
        r.font.all_caps = caps
        fmt(par, align=align, indent=Cm(0), left=left, spacing=1.15, before=before)
        add_ppr_flag(par._p.get_or_add_pPr(), "w:suppressAutoHyphens")
        return par

    for t in ("[МИНИСТЕРСТВО …]", "[Полное название университета]", "[Факультет]", "[Кафедра]"):
        tp(t)
    L = Cm(9.0)
    tp("Допустить к защите", align=WD_ALIGN_PARAGRAPH.LEFT, left=L, before=42)
    tp("Заведующий кафедрой", align=WD_ALIGN_PARAGRAPH.LEFT, left=L)
    tp("________________ [ФИО]", align=WD_ALIGN_PARAGRAPH.LEFT, left=L, before=8)
    tp("«___» ______________ 2026 г.", align=WD_ALIGN_PARAGRAPH.LEFT, left=L, before=8)
    tp("МАГИСТЕРСКАЯ ДИССЕРТАЦИЯ", bold=True, size=18, before=84)
    tp("на тему:", before=12)
    tp("«Система прогнозирования негативных отзывов критиков о видеоиграх и автоматизированного выбора мер "
       "по их предотвращению (Negative\u00a0Review\u00a0Guard)»", bold=True, before=6)
    tp("Направление подготовки: [код и название]", before=18)
    tp("Выполнил: студент группы [___]", align=WD_ALIGN_PARAGRAPH.LEFT, left=L, before=96)
    tp("________________ [ФИО]", align=WD_ALIGN_PARAGRAPH.LEFT, left=L, before=8)
    tp("Научный руководитель:", align=WD_ALIGN_PARAGRAPH.LEFT, left=L, before=20)
    tp("[учёная степень, должность]", align=WD_ALIGN_PARAGRAPH.LEFT, left=L)
    tp("________________ [ФИО]", align=WD_ALIGN_PARAGRAPH.LEFT, left=L, before=8)

    # ================================================================ АННОТАЦИЯ
    rep.structural("АННОТАЦИЯ", toc=False)
    ann = d.add_paragraph()
    ann.add_run("Работа содержит ")
    add_field(ann, "NUMPAGES", "30")
    counts_run = ann.add_run(" с., {FIG} рис., {TAB} табл., {SRC} источн., {APP} прил.")
    rep.p("МАШИННОЕ ОБУЧЕНИЕ, ПРОГНОЗИРОВАНИЕ ОЦЕНОК КРИТИКОВ, ВИДЕОИГРЫ, ГРАДИЕНТНЫЙ БУСТИНГ, КАЛИБРОВКА "
          "ВЕРОЯТНОСТЕЙ, SHAP, AI-АГЕНТ, RAG, RPA, ЧЕЛОВЕК В КОНТУРЕ", align=WD_ALIGN_PARAGRAPH.LEFT)
    rep.p("Объект исследования – процесс подготовки видеоигры к выпуску и формирования оценок профессиональных "
          "критиков. Цель работы – разработка системы, которая до релиза оценивает вероятность негативного отзыва "
          f"критиков (оценка Metacritic ниже {config.NEGATIVE_THRESHOLD} баллов), объясняет прогноз и предлагает "
          "экономически обоснованные меры по снижению риска с согласованием дорогих мер человеком.")
    rep.p(f"В работе объединены два открытых набора данных ({thousands(INTEG['games_rows'])} игр, из них "
          f"{thousands(INTEG['with_critic_score'])} с оценкой критиков), выполнены {len(DQ['issues'])} проверки "
          f"качества данных, сравнены {len(stage1)} моделей классификации из {len(families)} семейств, ансамбли, "
          f"регрессионные модели и {total_automl + n_pyc} моделей средств автоматизированного машинного обучения. "
          f"Итоговая модель LightGBM с калибровкой Платта на отложенных играх {TEST_YEAR}–2016 гг. достигает "
          f"PR-AUC {nf(lgb['test_pr_auc'])} и ROC-AUC {nf(lgb['test_roc_auc'])} при доле негативных отзывов "
          f"{nf(NEG_TEST, 1)} %; при рабочем пороге {nf(THR, 2)} модель находит {pct(CAL['recall'], 0)} провалов. "
          "Разработаны модуль принятия решений, AI-агент на локальной языковой модели Qwen2.5 с поиском по базе "
          "знаний, сценарии автоматизации n8n с согласованием мер по электронной почте, веб-интерфейс и REST API.")

    # ================================================================ СОДЕРЖАНИЕ
    rep.structural("СОДЕРЖАНИЕ", toc=False)
    toc = d.add_paragraph()
    fmt(toc, indent=Cm(0))
    add_field(toc, 'TOC \\o "1-2" \\h \\z \\u \\l "1-2"', "Оглавление формируется при обновлении поля в Word")

    # ================================================================ ВВЕДЕНИЕ
    rep.structural("ВВЕДЕНИЕ")
    rep.p("Оценка профессиональных критиков, агрегируемая сервисом Metacritic, является одним из главных "
          "сигналов качества видеоигры для покупателей, платформ и инвесторов. По данным, использованным в работе, "
          f"медианные продажи игр с оценкой ниже {config.NEGATIVE_THRESHOLD} баллов составляют "
          f"{nf(MED_NEG, 2)} млн копий против {nf(MED_GOOD, 2)} млн у остальных игр, то есть в "
          f"{nf(ratio, 1)} раза меньше. Негативный отзыв критиков становится известен только после выхода игры, "
          "когда исправить продукт уже дорого, поэтому издателю нужен инструмент раннего предупреждения, "
          "работающий на этапе подготовки релиза.")
    rep.p("Современные методы машинного обучения позволяют оценить риск по характеристикам игры, известным до "
          "выпуска, а агентные системы на основе больших языковых моделей и средства роботизированной "
          "автоматизации процессов позволяют встроить прогноз в рабочий процесс компании: подобрать меры, "
          "согласовать их с ответственным лицом и зафиксировать решение. Объединение этих подходов в одной "
          "системе с прозрачной экономикой решений определяет актуальность работы.")
    rep.p("Цель работы – разработать систему Negative Review Guard, которая прогнозирует вероятность негативного "
          "отзыва критиков о видеоигре до её выпуска, объясняет прогноз и автоматизирует выбор и согласование "
          "мер по снижению риска.")
    rep.p("Для достижения цели решены следующие задачи:")
    rep.items(["собрать и объединить открытые данные о видеоиграх, проверить их качество;",
               "сформировать признаки, известные до релиза, и исключить утечку целевой информации;",
               "сравнить модели классификации, ансамбли, регрессию и средства автоматизированного машинного "
               "обучения, выбрать и откалибровать итоговую модель;",
               "обеспечить объяснимость прогнозов методом SHAP;",
               "разработать модуль принятия решений с оценкой выгоды мер и AI-агента с поиском по базе знаний;",
               "автоматизировать согласование мер и обновление данных, реализовать интерфейс и API, "
               "провести тестирование."])
    rep.p("Объект исследования – процесс подготовки видеоигры к выпуску и формирования оценок критиков. Предмет "
          "исследования – методы машинного обучения и агентной автоматизации для прогнозирования негативных "
          "оценок и выбора превентивных мер.")
    rep.p("Методы исследования: разведочный анализ данных, ансамблевые методы классификации и регрессии, "
          "стратифицированная перекрёстная проверка с временным разбиением, калибровка вероятностей, анализ "
          "вкладов признаков на основе значений Шепли, генерация с дополнением извлечением, оценка агента на "
          "контрольной выборке.")
    rep.p("Практическая значимость работы состоит в том, что разработанная система разворачивается локально "
          "одной командой Docker Compose, не передаёт данные внешним сервисам языковых моделей и может "
          "использоваться продюсером и менеджером издателя для ежедневного контроля рисков готовящихся релизов.")

    # ================================================================ ГЛАВА 1
    rep.h1("1 Анализ предметной области и постановка задачи")
    rep.h2("1.1 Проблема негативных оценок и постановка задачи")
    rep.p("Итоговая оценка Metacritic – среднее взвешенное оценок профессиональных изданий по шкале от 0 до 100. "
          f"В работе отзыв считается негативным, если оценка ниже {config.NEGATIVE_THRESHOLD} баллов: этот порог "
          "соответствует принятой на сервисе границе смешанных и неблагоприятных отзывов. Доля таких игр в "
          f"данных составляет {pct(neg_rate)} ({thousands(n_neg)} из {thousands(INTEG['with_critic_score'])}), "
          "то есть классы несбалансированы.")
    rep.p("Задача формулируется как бинарная классификация: по характеристикам игры, известным до релиза "
          "(платформа, жанр, издатель и разработчик, их прошлые результаты, сиквельность, число платформ, длина "
          "игры, возрастной рейтинг), требуется оценить вероятность негативной оценки. Прогноз используется не сам по себе, "
          "а как вход для выбора мер: перенос релиза, расширенное тестирование, плейтест, выпуск на "
          "дополнительной платформе и другие. Каждая мера имеет стоимость, поэтому система должна оценивать "
          "ожидаемую выгоду и требовать согласования крупных расходов.")
    rep.p("Существующие подходы к прогнозированию успеха игр опираются либо на экспертные оценки, либо на "
          "модели, использующие сведения после выхода игры (продажи, отзывы пользователей), что неприменимо "
          "до релиза. Отличие предлагаемого решения – строгий отбор признаков по времени их появления, "
          "проверка на будущих годах и связка прогноза с исполнимыми мерами.")
    rep.h2("1.2 Интеллектуальные агенты и агентный искусственный интеллект")
    rep.p("AI-агентом называют программу, которая получает цель, самостоятельно выбирает действия, вызывает "
          "инструменты и использует их результаты для следующего шага. В системах на основе больших языковых "
          "моделей распространена схема ReAct, в которой рассуждение модели чередуется с вызовами инструментов "
          "{c:react}.")
    rep.p("Агентный искусственный интеллект (Agentic AI) – более широкое понятие: система из нескольких "
          "компонентов, которая ведёт процесс целиком, взаимодействует с внешними сервисами, людьми и данными, "
          "сохраняет состояние и действует по расписанию или событиям. В данной работе AI-агент отвечает за "
          "анализ конкретной игры и предложение плана мер, а агентный контур в целом образуют агент, модуль "
          "решений, сценарии n8n, журнал действий и человек, утверждающий решения.")
    rep.p("Для локального исполнения выбрана открытая модель Qwen2.5 {c:qwen} в квантованном формате GGUF, "
          "запускаемая библиотекой llama.cpp {c:llamacpp} на графическом процессоре. Малая модель склонна к ошибкам, поэтому её действия "
          "ограничиваются программными правилами (guardrails): разрешённым перечнем мер, бизнес-политикой и "
          "проверкой формата ответа.")
    rep.h2("1.3 Генерация с дополнением извлечением, RPA и человек в контуре")
    rep.p("Генерация с дополнением извлечением (Retrieval-Augmented Generation, RAG) {c:rag} – подход, при "
          "котором перед ответом модель получает фрагменты документов, найденные по запросу. В системе база знаний "
          "включает политику компании, аналитические выводы по данным и справочник мер, а также прошлые решения "
          "менеджеров.")
    rep.p("Роботизированная автоматизация процессов (Robotic Process Automation, RPA) {c:rpa} – выполнение "
          "программными роботами рутинных операций, которые раньше выполнял человек. В работе RPA реализована сценариями n8n "
          "{c:n8n}: ежедневная загрузка новых игр из CSV-файлов, расчёт их риска и уведомление команды.")
    rep.p("Принцип «человек в контуре» (human-in-the-loop) означает, что решения с существенными последствиями "
          "автоматическая система не исполняет сама, а передаёт человеку на утверждение. В системе меры "
          f"стоимостью более {config.APPROVAL_COST_THRESHOLD_K} тыс. долл., а также перенос релиза, требуют "
          "одобрения менеджера; дешёвые меры исполняются автоматически.")

    # ================================================================ ГЛАВА 2
    rep.h1("2 Данные и методология исследования")
    rep.h2("2.1 Источники данных и их объединение")
    kg, cg = DQ["sources"]["kaggle"], DQ["sources"]["corgis"]
    rep.p(f"Использованы два открытых набора данных (таблица {rep.next_tab()}): Video Game Sales with Ratings "
          "{c:kaggle}, сочетающий продажи VGChartz и оценки Metacritic, и CORGIS Video Games {c:corgis}, "
          "содержащий длительность прохождения по данным HowLongToBeat и число игроков.")
    rep.table("Характеристика источников данных",
              ["Источник", "Строк", "Охват", "Используемые сведения"],
              [["Kaggle: Video Game Sales with Ratings", thousands(kg["n_rows"]),
                f"{INTEG['platforms']} платформа, {INTEG['years'][0]}–{INTEG['years'][1]} гг.",
                "оценка критиков, жанр, издатель, разработчик, рейтинг ESRB, продажи"],
               ["CORGIS Video Games", thousands(cg["n_rows"]), "5 консолей, 2004–2008 гг.",
                "длительность основного сюжета, максимальное число игроков"],
               ["Объединённая таблица games", thousands(INTEG["games_rows"]),
                f"совпадений в обоих источниках – {thousands(INTEG['matched_both'])}",
                f"оценка критиков у {thousands(INTEG['with_critic_score'])} игр, длительность у "
                f"{thousands(INTEG['with_play_time'])}"]],
              [4.2, 1.6, 4.4, 6.3], align=["l", "c", "l", "l"])
    rep.p("Объединение выполнено в базе SQLite по нормализованному названию и платформе; одна строка "
          "соответствует одной игре на одной платформе. Из набора Kaggle берутся оценка, жанр, издатель и "
          "разработчик, из CORGIS – длительность и число игроков. Для совпавших игр средняя абсолютная разница "
          f"оценок двух источников составила {nf(INTEG['score_mean_abs_diff'], 2)} балла, расхождение более "
          f"5 баллов выявлено у {INTEG['score_conflicts_gt5']} игр.")

    rep.h2("2.2 Анализ качества данных")
    iss = DQ["issues"]
    sev = pd.Series([i["severity"] for i in iss]).value_counts()

    def f(source, check, key=None):
        for i in iss:
            if i["source"] == source and i["check"] == check and (key is None or key in i["detail"]):
                return i
        raise KeyError((source, check, key))

    const = [i for i in iss if i["check"] == "constant_column"]
    leak = [i for i in iss if i["check"] == "target_leakage"]
    outl = [i for i in iss if i["check"] == "outliers"]
    rows_dq = [
        ["Нет оценки критиков (Kaggle)", f"{thousands(f('Kaggle', 'missing_values', 'critic_score')['affected_rows'])} (51,3 %)",
         "не используются для обучения, сохранены для расчёта продаж"],
        ["Пропуски разработчика, рейтинга ESRB (Kaggle), издателя (CORGIS)",
         f"{thousands(f('Kaggle', 'missing_values', 'developer')['affected_rows'])}; "
         f"{thousands(f('Kaggle', 'missing_values', 'rating')['affected_rows'])}; "
         f"{f('CORGIS', 'missing_values')['affected_rows']}",
         "категория «Unknown», для разработчика – общее априорное значение"],
        ["Нет года или названия; год позже даты выгрузки (Kaggle)",
         f"{f('Kaggle', 'missing_values', 'year')['affected_rows']}; {f('Kaggle', 'missing_values', 'name')['affected_rows']}; "
         f"{f('Kaggle', 'range')['affected_rows']}", "строки удалены"],
        ["Ноль вместо пропуска длительности (CORGIS)", f"{f('CORGIS', 'zero_as_missing')['affected_rows']} (25,2 %)",
         "ноль заменён пропуском, медианное заполнение внутри конвейера"],
        ["Текст «tbd» в числовом поле оценки пользователей", thousands(f("Kaggle", "invalid_value")["affected_rows"]),
         "заменён пропуском; поле не является признаком"],
        ["Дубликаты пары «название – платформа»", str(f("Kaggle", "duplicates")["affected_rows"]),
         "оставлена строка с большими продажами"],
        ["Редкие коды ESRB (EC, K-A, RP, AO)", str(f("Kaggle", "rare_category")["affected_rows"]),
         "объединены с близкими категориями"],
        [f"Константные столбцы CORGIS ({len(const)}\u00a0шт.)", thousands(const[0]["affected_rows"]),
         "удалены, признаки восстановлены из других полей"],
        ["Выбросы длительности и продаж", " + ".join(str(i["affected_rows"]) for i in outl),
         "сохранены как реальные значения; логарифмирование"],
        ["Признаки, известные только после релиза", f"{len(leak)} проверки",
         "продажи, оценки и число голосов пользователей исключены"],
        ["Одна игра на нескольких консолях (CORGIS)", str(f("CORGIS", "duplicates")["affected_rows"]),
         "не дубликаты; использованы для признака числа платформ"],
    ]
    rep.p(f"Модуль контроля качества выполняет {len(iss)} проверки по обоим источникам и результату объединения: "
          f"{sev.get('high', 0)} проблем высокой важности, {sev.get('medium', 0)} – средней, {sev.get('low', 0)} – "
          f"низкой и {sev.get('info', 0)} информационных. Сводка найденных проблем и принятых решений приведена в "
          f"таблице {rep.next_tab()}.")
    rep.table("Основные проблемы качества данных и принятые решения",
              ["Проблема", "Затронуто строк", "Решение"], rows_dq, [6.8, 3.1, 6.6], align=["l", "c", "l"])
    rep.p(f"Разведочный анализ выявил устойчивый временной тренд (рисунок {rep.next_fig()}): в 2006–2010 гг. доля "
          f"негативных оценок составляла {nf(early.min() * 100, 0)}–{nf(early.max() * 100, 0)} %, а в "
          f"{TEST_YEAR}–2016 гг. – {nf(late.min() * 100, 0)}–{nf(late.max() * 100, 0)} %. Средняя оценка "
          f"составляет {nf(DQ['score_stats']['mean'], 1)}, медиана – {int(DQ['score_stats']['50%'])} "
          "баллов. Сдвиг распределения во времени учитывается при выборе схемы проверки моделей.")
    rep.figure(IMG / "fig_years.png", "Доля игр с негативной оценкой критиков по годам выпуска", 16)

    rep.h2("2.3 Признаки и защита от утечки целевой информации")
    n_genre = sum(k.startswith("genre_") for k in META["feature_cols"])
    rep.p(f"Модель использует {len(META['feature_cols'])} признака, сгруппированных в таблице {rep.next_tab()}. "
          "Все они известны до релиза игры: продажи, оценки пользователей и число голосов исключены как "
          "сведения, появляющиеся только после выхода.")
    rep.table("Признаки модели",
              ["Группа", "Признаки", "Число"],
              [["История издателя и разработчика",
                "средняя оценка, доля провалов и число прошлых игр издателя; средняя оценка и число прошлых игр "
                "разработчика; разработчик совпадает с издателем; издатель неизвестен", "7"],
               ["Платформа и время", "платформа, портативность, возраст платформы на момент релиза, год выпуска", "4"],
               ["Масштаб выпуска", "число платформ, мультиплатформенность, максимальное число игроков", "3"],
               ["Содержание", f"длительность основного сюжета, число жанров, {n_genre} бинарных признаков жанра, "
                "сиквел, наличие подзаголовка, рейтинг ESRB", str(n_genre + 5)],
               ["Издатель как категория", "основной издатель (редкие объединены в одну категорию)", "1"],
               ["Итого", "", str(len(META["feature_cols"]))]],
              [4.3, 10.6, 1.6], align=["l", "l", "c"])
    rep.p("Главный источник утечки – история издателя и разработчика. Она рассчитывается только по играм, "
          "вышедшим в предыдущие годы, и сглаживается байесовским способом, чтобы у новых студий значение не "
          "было случайным:")
    rep.formula(f"{msub(mr('m'), mr('i'))}{mr('=')}{mf(mr('S')+mr('+k')+mr('·')+mr('μ'), mr('n+k'))}",
                "S – сумма оценок прошлых игр издателя (разработчика), вышедших до года релиза; n – их число; "
                f"μ – средняя оценка всех игр прошлых лет; k = 5 – сила сглаживания.")
    rep.p("Месяц выпуска в данных отсутствует, поэтому сезонность напрямую не моделируется; цикл рынка "
          "учитывается через возраст платформы и год выпуска. Для категорий применяется унитарное кодирование с "
          "объединением редких значений (менее 30 наблюдений), для длительности – медианное заполнение и "
          "логарифмирование. Вся предобработка выполняется внутри конвейера scikit-learn {c:sklearn}, поэтому "
          "статистики заполнения на каждом шаге проверки вычисляются только по обучающей части.")

    rep.h2("2.4 Схема валидации, метрики и калибровка")
    rep.p(f"Применено временное разбиение: обучающая выборка – {thousands(N_TRAIN)} игр до {TEST_YEAR} г. "
          f"(негативных {nf(NEG_TRAIN, 1)} %), тестовая – {thousands(N_TEST)} игр {TEST_YEAR}–2016 гг. (негативных "
          f"{nf(NEG_TEST, 1)} %). Модели и гиперпараметры "
          "выбираются стратифицированной пятиблочной перекрёстной проверкой на обучающей выборке; тестовая "
          "выборка используется только для итоговой оценки. Дисбаланс классов учитывается весами классов.")
    rep.p(f"Доля правильных ответов (accuracy) для этой задачи неинформативна: константный прогноз «не провал» "
          f"даёт на тесте {pct(base['test_accuracy'])}, не находя ни одной негативной игры. Основная метрика – "
          "площадь под кривой точность–полнота (PR-AUC, average precision), более показательная при "
          "несбалансированных классах {c:saito}; дополнительно используются ROC-AUC, точность (precision), "
          "полнота (recall) и F-мера с β = 2:")
    rep.formula(f"{msub(mr('F'), mr('β'))}{mr('=')}"
                f"{mf(mpar(mr('1+')+msup(mr('β'), mr('2')))+mr('·')+mr('P')+mr('·')+mr('R'), msup(mr('β'), mr('2'))+mr('·')+mr('P')+mr('+')+mr('R'))}",
                "P – точность; R – полнота; β – вес полноты. Значение β = 2 выбрано потому, что пропуск провала "
                "обходится издателю дороже ложной тревоги.")
    rep.p("Вероятности итоговой модели калибруются методом Платта {c:platt} по прогнозам, полученным на "
          "перекрёстной проверке (out-of-fold):")
    rep.formula(f"{mr('p')}{mr('=')}{mf(mr('1'), mr('1+')+mfunc('exp', mpar(mr('−')+mpar(mr('a')+mr('·')+mr('z')+mr('+')+mr('b')))))}",
                "z – логарифм отношения шансов по исходной модели; a, b – параметры логистической регрессии.")
    rep.p("Калибровка не меняет ранжирование; на тесте "
          f"средняя прогнозная вероятность 0,161 при фактической доле 0,142, оценка Брайера {nf(CAL['brier'], 4)}. "
          f"Рабочий порог {nf(THR, 2)} выбран по максимуму F2 на out-of-fold прогнозах. Уровень риска "
          f"«высокий» присваивается при p ≥ {nf(THR, 2)}, «средний» – при p ≥ {nf(0.6 * THR, 3)}, иначе – "
          "«низкий».")

    # ================================================================ ГЛАВА 3
    rep.h1("3 Моделирование и экспериментальные результаты")
    rep.h2("3.1 Сравнение базовых моделей классификации")
    rep.p(f"На первом этапе сравнены {len(stage1)} моделей из {len(families)} семейств (линейные, метрические, "
          "вероятностные, ядерные, деревья решений, бэггинг и бустинг), включая Random Forest, LightGBM {c:lgbm} "
          "и XGBoost {c:xgb}. Для каждой модели выполнен поиск по сетке гиперпараметров с критерием PR-AUC. "
          f"Результаты приведены в таблице {rep.next_tab()}; пороговые метрики рассчитаны при пороге, "
          "максимизирующем F1 на перекрёстной проверке.")
    names_ru = {"Baseline (majority)": "Константный прогноз", "Logistic Regression": "Логистическая регрессия",
                "K-Nearest Neighbors": "k ближайших соседей", "Naive Bayes": "Наивный байесовский",
                "SVM (RBF)": "SVM (RBF)", "Decision Tree": "Дерево решений", "Random Forest": "Random Forest",
                "Extra Trees": "Extra Trees", "AdaBoost": "AdaBoost", "Gradient Boosting": "Gradient Boosting",
                "LightGBM": "LightGBM", "XGBoost": "XGBoost", "LightGBM (tuned)": "LightGBM (настроенная)",
                "XGBoost (tuned)": "XGBoost (настроенная)", "Random Forest (tuned)": "Random Forest (настроенная)",
                "Majority vote (3 of 5)": "Голосование «3 из 5»", "Soft voting (average)": "Мягкое голосование",
                "Stacking (logistic meta)": "Стекинг"}

    def mrow(k):
        r = MC[k]
        return [names_ru[k], nf(r["cv_pr_auc"]), nf(r["test_pr_auc"]), nf(r["test_roc_auc"]),
                nf(r["test_precision"]), nf(r["test_recall"]), nf(r["test_f2"])]

    hdr = ["Модель", "PR-AUC (CV)", "PR-AUC (тест)", "ROC-AUC (тест)", "Точность", "Полнота", "F2"]
    mw = [4.3, 1.95, 1.95, 2.15, 2.15, 2.05, 1.35]
    s1 = sorted([k for k, r in MC.items() if r["stage"] == "1-compare"], key=lambda k: -MC[k]["cv_pr_auc"])
    rep.table("Сравнение моделей классификации (этап 1)", hdr, [mrow(k) for k in s1], mw)
    best_test = max(stage1, key=lambda r: r["test_pr_auc"])
    rep.p(f"Все модели существенно превосходят константный прогноз (PR-AUC {nf(base['test_pr_auc'])} равна доле "
          f"провалов в тесте). Лидер перекрёстной проверки – LightGBM (PR-AUC {nf(MC['LightGBM']['cv_pr_auc'])}), "
          f"на тесте лучший результат у {names_ru[best_test['model']]} ({nf(best_test['test_pr_auc'])}). Разброс "
          "тестовых значений между сильными моделями мал, а падение относительно перекрёстной проверки "
          "объясняется сдвигом доли провалов в тестовых годах. ROC- и PR-кривые основных моделей приведены на "
          f"рисунке {rep.next_fig()}.")
    rep.figure(IMG / "fig_curves.png", f"ROC- и PR-кривые моделей на тестовой выборке {TEST_YEAR}–2016 гг.", 16)

    rep.h2("3.2 Подбор гиперпараметров и ансамбли")
    bp = {k.replace("clf__", ""): v for k, v in lgb["best_params"].items()}
    rep.p("Для трёх лучших моделей выполнен случайный поиск гиперпараметров (25 комбинаций, пятиблочная "
          "проверка), затем из пяти лучших моделей построены ансамбли: голосование «3 из 5», мягкое голосование "
          f"(усреднение вероятностей) и стекинг с логистической метамоделью (таблица {rep.next_tab()}).")
    s2 = [k for k, r in MC.items() if r["stage"] != "1-compare"]
    rep.table("Настроенные модели и ансамбли (этапы 2 и 3)", hdr, [mrow(k) for k in s2], mw)
    sv = MC["Soft voting (average)"]
    rep.p(f"Наибольшее значение PR-AUC на перекрёстной проверке получила настроенная LightGBM "
          f"({nf(lgb['cv_pr_auc'])}; {bp['n_estimators']} деревьев, {bp['num_leaves']} листьев, скорость обучения "
          f"{nf(bp['learning_rate'], 4)}). Мягкое голосование показало практически то же значение "
          f"({nf(sv['cv_pr_auc'])}) и немного лучший тест ({nf(sv['test_pr_auc'])} против "
          f"{nf(lgb['test_pr_auc'])}), однако разница находится в пределах статистического разброса на "
          f"{N_POS_TEST} негативных играх, а ансамбль из пяти моделей сложнее объяснять и обслуживать. "
          "Голосование «3 из 5» и стекинг уступили одиночным моделям.")

    rep.h2("3.3 Регрессия оценки и автоматизированное машинное обучение")
    rep.p("Альтернативная постановка – прогноз самого балла с последующим сравнением с порогом 60. Сравнены "
          f"{len(REG)} регрессионных моделей (таблица {rep.next_tab()}).")
    reg_ru = {"Baseline (mean score)": "Среднее значение", "Linear Regression": "Линейная регрессия", "Ridge": "Ridge",
              "Lasso": "Lasso", "K-Nearest Neighbors": "k ближайших соседей", "Decision Tree": "Дерево решений",
              "Random Forest": "Random Forest", "LightGBM": "LightGBM", "XGBoost": "XGBoost",
              "Average of top-3": "Среднее трёх лучших"}
    rep.table("Сравнение регрессионных моделей оценки критиков",
              ["Модель", "MAE (CV)", "R² (CV)", "MAE (тест)", "R² (тест)"],
              [[reg_ru.get(r["model"], r["model"]), nf(r["cv_mae"]), nf(r["cv_r2"]), nf(r["test_mae"]),
                nf(r["test_r2"])] for r in REG],
              [5.5, 2.7, 2.7, 2.8, 2.8])
    avg3 = [r for r in REG if r["model"] == "Average of top-3"][0]
    rep.p(f"Лучшая модель – {reg_ru.get(best_reg['model'], best_reg['model']).lower()} – ошибается в среднем на "
          f"{nf(best_reg['test_mae'], 1)} балла на тесте (R² = {nf(best_reg['test_r2'], 2)}). Как детектор провалов "
          f"регрессия уступает классификатору: при пороге 60 она находит лишь {pct(avg3['test_recall'], 0)} "
          "негативных игр, поскольку прогнозы стягиваются к среднему значению. Поэтому в системе используется "
          "классификатор с калиброванной вероятностью.")
    pyc_best_cv = AUTOML["classification"]
    rep.p(f"Для проверки, не упущены ли более сильные алгоритмы, применены три средства автоматизированного "
          f"машинного обучения: PyCaret {{c:pycaret}}, LazyPredict {{c:lazy}} и H2O AutoML {{c:h2o}} на тех же "
          f"признаках и том же разбиении. LazyPredict и H2O обучили {total_automl} моделей ({n_lazy} и {n_h2o}), "
          f"PyCaret – ещё {n_pyc}; всего {total_automl + n_pyc} моделей (таблица {rep.next_tab()}; для классификации "
          f"приведена PR-AUC, для регрессии – MAE).")
    lc, lr_ = lazy["classification"], lazy["regression"]
    hc, hr = h2o["classification"], h2o["regression"]
    rep.table("Результаты автоматизированного машинного обучения",
              ["Инструмент и задача", "Число моделей", "Лучшая модель", "CV", "Тест"],
              [["PyCaret, классификация", str(len(PYC_CLF)), "Random Forest",
                nf(pyc_best_cv["leaderboard_top5"][0]["PR-AUC"]), nf(pyc_best_cv["best single"]["test_pr_auc"])],
               ["LazyPredict, классификация", str(lc["n_models"]), "Random Forest",
                nf(lc["cv_pr_auc"]), nf(lc["test_pr_auc"])],
               ["H2O, классификация", str(hc["n_models"]), "Stacked Ensemble",
                nf(hc["cv_pr_auc"]), nf(hc["test_pr_auc"])],
               ["PyCaret, регрессия", str(len(PYC_REG)), "Extra Trees",
                nf(AUTOML["regression"]["cv_mae"], 2), nf(AUTOML["regression"]["blend_test_mae"], 2)],
               ["LazyPredict, регрессия", str(lr_["n_models"]), "HistGradientBoosting",
                nf(lr_["cv_mae"], 2), nf(lr_["test_mae"], 2)],
               ["H2O, регрессия", str(hr["n_models"]), "Stacked Ensemble",
                nf(hr["cv_mae"], 2), nf(hr["test_mae"], 2)],
               ["Итоговая модель системы", "1", "LightGBM", nf(lgb["cv_pr_auc"]), nf(lgb["test_pr_auc"])]],
              [5.2, 2.3, 4.2, 1.6, 1.6], align=["l", "c", "l", "c", "c"])
    rep.p(f"Лучшие решения AutoML дают на тесте PR-AUC {nf(min(pyc_best_cv['best single']['test_pr_auc'], lc['test_pr_auc'], hc['test_pr_auc']))}–"
          f"{nf(max(pyc_best_cv['best single']['test_pr_auc'], lc['test_pr_auc'], hc['test_pr_auc']))}, то есть в том же "
          f"диапазоне, что и модели раздела 3.1. Ансамбль H2O, лучший на перекрёстной проверке "
          f"({nf(hc['cv_pr_auc'])}), на тесте не опередил ручные модели. Сделан вывод о «потолке данных»: "
          "качество ограничено объёмом и составом признаков, доступных до релиза, а не выбором алгоритма.")

    rep.h2("3.4 Интерпретация модели и выбор итогового решения")
    top = shap_sorted[:6]
    rep.p("Для объяснения прогнозов используется метод SHAP {c:shap}: для деревьев – TreeExplainer, для "
          "линейной модели – LinearExplainer, для остальных – перестановочный вариант; вклады закодированных "
          "категорий суммируются обратно в исходные признаки. Глобальная значимость признаков показана на "
          f"рисунке {rep.next_fig()}.")
    rep.figure(IMG / "fig_shap.png", "Глобальная значимость признаков (среднее |SHAP|)", 16)
    rep.p("Наиболее значимы средняя оценка прошлых игр разработчика и год выпуска, далее следуют опыт студии, "
          "число платформ, сиквельность и возраст платформы. Направления влияния согласуются со здравым смыслом: "
          "сильная история студии, сиквел и выпуск на нескольких платформах снижают риск. Анализ «что, если» для вымышленной "
          "игры «Movie Hero: The Game» (PlayStation 4, издатель THQ, разработчик не указан) даёт риск 16 % "
          "(высокий); при разработчике Naughty Dog риск снижается до 6 %, при разработчике FUN Labs со средней "
          "оценкой прошлых игр 49 растёт до 24 %, отметка сиквела снижает риск до 7 %.")
    rep.p("По совокупности критериев итоговой выбрана настроенная LightGBM: максимальный PR-AUC на "
          "перекрёстной проверке, тестовые показатели на уровне лучших моделей и AutoML, быстрый и точный "
          "расчёт SHAP. После выбора модель переобучена на всех размеченных данных "
          f"({thousands(META['n_train'])} игр) с калибровкой Платта. На тесте при пороге {nf(THR, 2)} она "
          f"находит {TP} из {N_POS_TEST} провалов (полнота {nf(CAL['recall'])}, точность {nf(CAL['precision'])}, "
          f"F2 = {nf(CAL['f2'])}); ложных тревог\u00a0– {FP}, пропусков\u00a0– {FN}. Низкая точность – осознанная плата за "
          "полноту: ложная тревога стоит издателю цены проверки, пропуск – потери продаж. Все запуски "
          "фиксируются в MLflow {c:mlflow}.")

    # ================================================================ ГЛАВА 4
    rep.h1("4 Программная реализация системы")
    rep.h2("4.1 Архитектура и пользовательский интерфейс")
    rep.p(f"Система реализована на Python и состоит из сервисов Docker Compose (рисунок {rep.next_fig()}). Ядро – "
          "пакет nrg: загрузка и объединение данных, признаки, обучение, прогноз, объяснение, модуль решений, "
          "агент, RAG, автоматизация и мониторинг. REST API на FastAPI {c:fastapi} предоставляет 13 методов: "
          "прогноз новой игры и игры из базы, перечень мер, запуск агента, журнал действий, решение по ссылке, "
          "исполнение меры, мониторинг дрейфа, обновление данных и поиск по базе знаний.")
    rep.figure(IMG / "fig_arch.png", "Архитектура системы Negative Review Guard", 16)
    rep.p("Веб-интерфейс на Streamlit {c:streamlit} доступен на русском, румынском и английском языках и "
          "содержит пять страниц: «Дашборд», «Модели и XAI», «Прогноз и действия», «Согласование (HITL)», "
          f"«Мониторинг». На рисунке {rep.next_fig()} показан прогноз для игры Aliens: Colonial Marines (2013 г.): "
          "вероятность негативного отзыва 67,4 %, уровень риска «высокий», фактическая оценка 48, ниже – "
          "локальное объяснение SHAP.")
    rep.figure(IMG / "fig_ui_prediction.png", "Экранная форма «Прогноз и действия» (фрагмент)", 15)

    rep.h2("4.2 Модуль принятия решений")
    rep.p(f"Каталог содержит {len(CATALOG)} мер двух типов (таблица {rep.next_tab()}). Эффект моделируемых мер "
          "рассчитывается самой моделью: в описание игры вносится изменение (например, увеличение длины на 50 %) "
          "и вероятность пересчитывается. Для процессных мер, которые данные не отражают, задано явное "
          "допущение об относительном снижении риска.")
    rep.table("Каталог превентивных мер",
              ["Мера", "Стоимость, тыс. долл.", "Тип", "Эффект", "Одобрение"],
              [[MEAS_RU[mm.code], str(int(mm.cost_k)), "модель" if mm.kind == "simulated" else "допущение",
                {"EXTEND_CONTENT": "длина ×1,5", "ADD_MULTIPLAYER": "до 4 игроков",
                 "MULTIPLATFORM_PORT": "+1 платформа"}.get(mm.code, f"−{int(mm.relative_risk_reduction * 100)} % риска"),
                "да" if requires_approval(mm) else "нет"] for mm in CATALOG],
              [5.3, 2.6, 2.7, 3.1, 2.8], align=["l", "c", "c", "c", "c"])
    rep.p("Для каждой меры рассчитываются ожидаемая выгода и чистый эффект:")
    net_formula = rep.formula(f"{msub(mr('N'), mr('j'))}{mr('=')}{mpar(msub(mr('p'), mr('0'))+mr('−')+msub(mr('p'), mr('j')))}"
                f"{mr('·')}{mr('V')}{mr('−')}{msub(mr('C'), mr('j'))}",
                f"p₀ и pⱼ – вероятность негативного отзыва до и после меры j; Cⱼ – стоимость меры; V – выручка под "
                f"риском, равная разности медианных продаж игр с хорошей и негативной оценкой на данной платформе, "
                f"умноженной на среднюю цену копии {int(config.AVG_UNIT_PRICE_USD)} долл.")
    rep.p("В план включаются до трёх мер с положительным чистым эффектом; при низком риске рекомендуется "
          "только наблюдение. Меры стоимостью более 50 тыс. долл. и перенос релиза требуют согласования. Для "
          "Aliens: Colonial Marines выручка под риском составляет 14,6 млн долл., рекомендован план из переноса "
          "релиза, расширенного тестирования и выпуска на дополнительной платформе: стоимость 610 тыс. долл., "
          f"снижение риска с 67 до 36 %, ожидаемая выгода 4593 тыс. долл. (рисунок {rep.next_fig()}).")
    rep.figure(IMG / "fig_ui_measures.png", "Оценка мер и рекомендованный план в веб-интерфейсе", 16)

    rep.h2("4.3 AI-агент и база знаний")
    rep.p("AI-агент построен на модели Qwen2.5-3B-Instruct (квантование Q4_K_M), исполняемой "
          "llama-cpp-python на GPU в отдельном контейнере; контекст – 8192 токена, не более 8 шагов. Агент "
          f"вызывает инструменты в формате Qwen (таблица {rep.next_tab()}), а итоговый отчёт собирается из их "
          "результатов: языковая модель формулирует только комментарий, поэтому числа в отчёте не могут быть "
          "искажены.")
    rep.table("Инструменты AI-агента",
              ["Инструмент", "Назначение"],
              [["get_prediction", "вероятность, уровень риска, характеристики игры"],
               ["explain_prediction", "главные факторы риска по SHAP"],
               ["find_similar_games", "похожие игры прошлых лет и их оценки"],
               ["get_publisher_track_record", "история издателя: число игр, средняя оценка, доля провалов"],
               ["evaluate_preventive_measures", f"оценка мер модулем решений (формула {net_formula})"],
               ["search_knowledge_base", "поиск по базе знаний и прошлым решениям (RAG)"],
               ["submit_action_plan", "передача плана мер на исполнение или согласование"]],
              [5.6, 10.9], align=["l", "l"])
    rep.p("База знаний состоит из трёх документов (политика компании, аналитические выводы по данным, "
          "справочник мер) и журнала прошлых решений менеджеров. Поиск выполняется по TF-IDF на символьных "
          "n-граммах длиной 3–5, что одинаково работает для русского, румынского и английского языков. "
          "Программные ограничения агента: коды мер проверяются по перечню, план принимается один раз, при "
          "низком риске политика заменяет план на наблюдение, при отсутствии плана записывается план модуля "
          "решений, ответы с китайскими иероглифами отфильтровываются. Если языковая модель недоступна, "
          "работает резервный агент на правилах, поэтому система не останавливается.")

    rep.h2("4.4 Автоматизация процессов и согласование мер")
    rep.p("Сценарии n8n связывают систему с почтой и журналом в Google Sheets. Первый сценарий принимает "
          "событие о новой мере: дешёвая мера отмечается исполненной и команда получает уведомление, дорогая – "
          "уходит менеджеру письмом со ссылками «Одобрить» и «Отклонить». Ссылки подписаны HMAC-SHA256, поэтому "
          "решение нельзя подделать изменением адреса. Второй сценарий обрабатывает решение менеджера: "
          "одобренная мера исполняется через API, о результате уведомляется команда. Все события записываются в "
          "журнал; при недоступности n8n они сохраняются в локальную очередь.")
    rep.p("Третий сценарий реализует RPA: ежедневно в 08:00 (или по запросу) вызывается обновление данных. Робот "
          "проверяет строки входящих CSV-файлов (обязательные поля, известная платформа, год 1980–2035, "
          "допустимые диапазоны), отбрасывает дубликаты, добавляет игры, рассчитывает риск будущих релизов и "
          "обновляет аналитические выводы базы знаний. В демонстрационном файле из 9 вымышленных игр 2017 г. "
          "добавлены 7, отклонены 2 строки (неизвестная консоль и год вне диапазона); для двух игр риск высокий, и "
          "команда получила письмо. Мониторинг дрейфа сравнивает распределения признаков новых прогнозов с "
          "обучающими по индексу стабильности популяции:")
    rep.formula(f"{mr('PSI')}{mr('=')}{msum(mr('i'), mpar(msub(mr('a'), mr('i'))+mr('−')+msub(mr('e'), mr('i')))+mr('·')+mfunc('ln', mf(msub(mr('a'), mr('i')), msub(mr('e'), mr('i')))))}",
                "aᵢ и eᵢ – доли наблюдений в интервале i для новых и обучающих данных. Значения 0,1 и 0,25 "
                "считаются границами умеренного и значительного дрейфа; расчёт выполняется при 20 и более прогнозах.")

    rep.h2("4.5 Тестирование, оценка агента и ограничения")
    rep.p("Набор из 16 автоматических тестов pytest проверяет сборку данных, отсутствие утечки, прогноз, модуль "
          "решений, подпись ссылок, обновление данных (9 строк → 7 добавлено, 2 отклонено; повторный запуск "
          "даёт 7 дубликатов) и API; тесты запускаются в GitHub Actions при каждом изменении. Агент оценён на "
          f"{sm['n_games']} играх тестовых лет (по 10 низкого, среднего и высокого риска) в изолированной копии "
          f"базы; эталоном служит план модуля решений (таблица {rep.next_tab()}).")
    rep.table("Результаты оценки AI-агента (Qwen2.5-3B, 30 игр)",
              ["Показатель", "Значение"],
              [["Запуски, завершённые языковой моделью без резервного режима", pct(sm["llm_success"], 0)],
               ["Вызов поиска по базе знаний (RAG)", f"{rag_runs} из {len(runs)}"],
               ["Срабатывание ограничителя (план не передан)", pct(sm["guardrail_rate"], 0)],
               ["Замена плана политикой при низком риске", pct(sm["policy_override_rate"], 1)],
               ["Полное совпадение плана с эталоном", pct(sm["exact_match"], 1)],
               ["Среднее пересечение планов (коэффициент Жаккара)", nf(sm["mean_jaccard"])],
               ["Доля чистого эффекта эталона (средний и высокий риск)", pct(sm["net_value_ratio_med_high"], 1)],
               ["Время ответа: среднее / 90-й процентиль, с",
                f"{nf(sm['latency_s_mean'], 1)} / {nf(sm['latency_s_p90'], 1)}"]],
              [12.0, 4.5], align=["l", "c"])
    rep.p("Агент стабильно использует все инструменты, но малая модель выбирает одну недорогую меру "
          "(расширенное тестирование) там, где модуль решений предлагает до трёх, и получает около 40 % "
          "достижимого эффекта. Поэтому окончательный план всегда сопоставляется с расчётом модуля решений, а "
          f"дорогие меры утверждает человек. Проверка на известных играх приведена в таблице {rep.next_tab()}.")
    demo = [("2013", "Grand Theft Auto V (PS3)"), ("2015", "FIFA 16 (PS4)"), ("2013", "Call of Duty: Ghosts (X360)"),
            ("2013", "Aliens: Colonial Marines (X360)"), ("2013", "Knack (PS4)"),
            ("2013", "Mario Party: Island Tour (3DS)"), ("2015", "Super Mario Maker (Wii U)"),
            ("2013", "The Legend of Zelda: A Link Between Worlds (3DS)")]
    demo_rows = []
    for year, game in demo:
        mm = re.search(r"\| " + str(year) + r" \| " + re.escape(game) + r" \| (\d+) % \| (\d+) \|", DEMO_MD)
        risk, score = int(mm[1]), int(mm[2])
        lvl = "высокий" if risk / 100 >= THR else ("средний" if risk / 100 >= 0.6 * THR else "низкий")
        verdict = ("верно" if (risk / 100 >= THR) == (score < 60) else "ложная тревога")
        demo_rows.append([game, year, f"{risk} % ({lvl})", str(score), verdict])
    rep.table("Прогноз системы для известных игр", ["Игра (платформа)", "Год", "Риск", "Оценка", "Итог"],
              demo_rows, [6.6, 1.3, 3.5, 1.9, 3.2], align=["l", "c", "c", "c", "c"])
    rep.p("Итоговая модель переобучена на всех годах, поэтому игры из базы для неё не новые; честная оценка – "
          "метрики на тесте 2013–2016 гг. из главы 3. Ложные тревоги приходятся на игры Nintendo для 3DS и Wii U: "
          "на этих платформах доля провалов высока (28 % на 3DS), а качество студий Nintendo в признаках "
          "отражено не полностью.")
    rep.p("Ограничения системы: доступные до релиза признаки объясняют лишь часть разброса оценок; данные "
          "заканчиваются 2016 г., месяц выпуска неизвестен; эффекты процессных мер заданы допущениями; малая "
          "языковая модель выбирает планы проще эталона. Направления развития: подключение актуальных данных "
          "(трейлеры, превью, активность сообщества), оценка эффекта мер по накопленному журналу решений, "
          "использование модели 7B на более мощном оборудовании.")

    # ================================================================ ЗАКЛЮЧЕНИЕ
    rep.structural("ЗАКЛЮЧЕНИЕ")
    rep.p("В работе разработана система Negative Review Guard, которая прогнозирует негативный отзыв критиков "
          "о видеоигре до релиза, объясняет прогноз и автоматизирует выбор и согласование мер. Поставленные "
          "задачи решены.")
    rep.items([
        f"Объединены наборы Kaggle и CORGIS ({thousands(INTEG['games_rows'])} игр, "
        f"{thousands(INTEG['with_critic_score'])} с оценкой критиков, доля негативных {pct(neg_rate)}); "
        f"выполнены {len(iss)} проверки качества, для каждой проблемы принято документированное решение.",
        f"Сформированы {len(META['feature_cols'])} признака, известные до релиза; история издателя и "
        "разработчика рассчитывается только по прошлым годам, постпрелизные сведения исключены.",
        f"Сравнены {len(stage1)} моделей из {len(families)} семейств, настроенные модели, три вида ансамблей, "
        f"{len(REG)} регрессионных моделей и {total_automl + n_pyc} моделей AutoML. Итоговая LightGBM имеет "
        f"PR-AUC {nf(lgb['cv_pr_auc'])} на перекрёстной проверке и {nf(lgb['test_pr_auc'])} на тесте "
        f"{TEST_YEAR}–2016 гг. (ROC-AUC {nf(lgb['test_roc_auc'])}); после калибровки при пороге {nf(THR, 2)} "
        f"находит {pct(CAL['recall'], 0)} провалов. Средства AutoML не превзошли её на тесте, что указывает на "
        "предел информативности данных.",
        "Объяснимость обеспечена методом SHAP; ведущие факторы – история разработчика, год выпуска, опыт "
        "студии, число платформ и сиквельность.",
        "Разработан модуль решений с расчётом чистого эффекта мер и AI-агент на локальной модели Qwen2.5-3B с "
        f"семью инструментами и RAG; на {sm['n_games']} тестовых играх агент работал без отказов, среднее время "
        f"ответа {nf(sm['latency_s_mean'], 1)} с.",
        "Реализованы сценарии n8n с согласованием мер по подписанным ссылкам, ежедневное RPA-обновление данных, "
        "мониторинг дрейфа, REST API, трёхъязычный интерфейс, журнал экспериментов MLflow, 16 автоматических "
        "тестов и развёртывание через Docker Compose.",
    ])
    rep.p("Результаты могут использоваться издателями для раннего выявления рискованных релизов и обоснования "
          "бюджета на доработку. Развитие системы связано с подключением актуальных данных и уточнением "
          "эффектов мер по накопленному журналу решений.")

    # ================================================================ ИСТОЧНИКИ
    bib = {
        "react": "ReAct: Synergizing Reasoning and Acting in Language Models / S. Yao, J. Zhao, D. Yu [et al.] // "
                 "International Conference on Learning Representations (ICLR 2023). – 2023.",
        "qwen": "Qwen2.5 Technical Report / A. Yang, B. Yang, B. Zhang [et al.] // arXiv. – 2024. – "
                "arXiv:2412.15115.",
        "llamacpp": "llama.cpp: LLM inference in C/C++. – Текст : электронный // GitHub : [сайт]. – URL: "
                    "https://github.com/ggml-org/llama.cpp (дата обращения: 14.12.2026).",
        "rag": "Retrieval-Augmented Generation for Knowledge-Intensive NLP Tasks / P. Lewis, E. Perez, A. Piktus "
               "[et al.] // Advances in Neural Information Processing Systems 33. – 2020. – P. 9459–9474.",
        "rpa": "Aalst, W. M. P. van der. Robotic Process Automation / W. M. P. van der Aalst, M. Bichler, A. Heinzl "
               "// Business & Information Systems Engineering. – 2018. – Vol. 60, No. 4. – P. 269–272.",
        "n8n": "n8n Docs. – Текст : электронный // n8n : [сайт]. – URL: https://docs.n8n.io "
               "(дата обращения: 14.12.2026).",
        "kaggle": "Kirubi, R. Video Game Sales with Ratings / R. Kirubi. – Текст : электронный // Kaggle : [сайт]. – "
                  "2016. – URL: https://www.kaggle.com/datasets/rush4ratio/video-game-sales-with-ratings "
                  "(дата обращения: 14.12.2026).",
        "corgis": "Video Games CSV File / The CORGIS Datasets Project. – Текст : электронный // CORGIS : [сайт]. – "
                  "URL: https://corgis-edu.github.io/corgis/csv/video_games/ (дата обращения: 14.12.2026).",
        "sklearn": "Scikit-learn: Machine Learning in Python / F. Pedregosa, G. Varoquaux, A. Gramfort [et al.] // "
                   "Journal of Machine Learning Research. – 2011. – Vol. 12. – P. 2825–2830.",
        "saito": "Saito, T. The Precision-Recall Plot Is More Informative than the ROC Plot When Evaluating Binary "
                 "Classifiers on Imbalanced Datasets / T. Saito, M. Rehmsmeier // PLoS ONE. – 2015. – Vol. 10, "
                 "No. 3. – e0118432.",
        "platt": "Platt, J. C. Probabilistic Outputs for Support Vector Machines and Comparisons to Regularized "
                 "Likelihood Methods / J. C. Platt // Advances in Large Margin Classifiers. – Cambridge, MA : "
                 "MIT Press, 1999. – P. 61–74.",
        "lgbm": "LightGBM: A Highly Efficient Gradient Boosting Decision Tree / G. Ke, Q. Meng, T. Finley [et al.] "
                "// Advances in Neural Information Processing Systems 30. – 2017. – P. 3146–3154.",
        "xgb": "Chen, T. XGBoost: A Scalable Tree Boosting System / T. Chen, C. Guestrin // Proceedings of the "
               "22nd ACM SIGKDD International Conference on Knowledge Discovery and Data Mining. – New York : ACM, "
               "2016. – P. 785–794.",
        "pycaret": "Ali, M. PyCaret: An open source, low-code machine learning library in Python / M. Ali. – "
                   "Текст : электронный // PyCaret : [сайт]. – 2020. – URL: https://pycaret.org "
                   "(дата обращения: 14.12.2026).",
        "lazy": "Pandala, S. R. Lazy Predict / S. R. Pandala. – Текст : электронный // GitHub : [сайт]. – URL: "
                "https://github.com/shankarpandala/lazypredict (дата обращения: 14.12.2026).",
        "h2o": "LeDell, E. H2O AutoML: Scalable Automatic Machine Learning / E. LeDell, S. Poirier // 7th ICML "
               "Workshop on Automated Machine Learning (AutoML 2020). – 2020.",
        "shap": "Lundberg, S. M. A Unified Approach to Interpreting Model Predictions / S. M. Lundberg, S.-I. Lee "
                "// Advances in Neural Information Processing Systems 30. – 2017. – P. 4765–4774.",
        "mlflow": "Accelerating the Machine Learning Lifecycle with MLflow / M. Zaharia, A. Chen, A. Davidson "
                  "[et al.] // IEEE Data Engineering Bulletin. – 2018. – Vol. 41, No. 4. – P. 39–45.",
        "fastapi": "FastAPI. – Текст : электронный // FastAPI : [сайт]. – URL: https://fastapi.tiangolo.com "
                   "(дата обращения: 14.12.2026).",
        "streamlit": "Streamlit Documentation. – Текст : электронный // Streamlit : [сайт]. – URL: "
                     "https://docs.streamlit.io (дата обращения: 14.12.2026).",
    }
    missing = set(bib) - set(rep.cites)
    assert not missing, f"источники без ссылок в тексте: {missing}"
    rep.structural("СПИСОК ИСПОЛЬЗОВАННЫХ ИСТОЧНИКОВ")
    for key, num in sorted(rep.cites.items(), key=lambda kv: kv[1]):
        par = rep.p(f"{num}. " + bib[key].replace(" – ", "\u00a0– "), align=WD_ALIGN_PARAGRAPH.LEFT)
        par.paragraph_format.keep_together = True

    # ================================================================ ПРИЛОЖЕНИЯ
    rep.appendix("Структура репозитория")
    tree = """negative-review-guard/
├── nrg/            пакет системы: sources, quality, features,
│                   train, regression, calibration, explain,
│                   predict, actions, agent, llm, rag,
│                   automation, refresh, drift, db
├── api/main.py     REST API (FastAPI)
├── app/            веб-интерфейс Streamlit (RU / RO / EN)
├── automl/         эксперименты PyCaret, LazyPredict, H2O AutoML
├── n8n/            сценарии n8n и скрипты их настройки
├── notebooks/      Jupyter-ноутбуки: EDA, моделирование, AutoML
├── docs/           методология, база знаний (kb), примеры, отчёт
├── artifacts/      модель, сравнение моделей, кривые, SHAP
├── reports/        отчёты о качестве данных, AutoML, оценке агента
├── tests/          автоматические тесты pytest
├── data/           исходные данные и база SQLite (games.db)
├── docker-compose.yml, Dockerfile, Dockerfile.llm
└── requirements.txt, requirements-llm.txt"""
    for line in tree.splitlines():
        par = d.add_paragraph()
        r = par.add_run(line)
        r.font.name = "Courier New"
        r._r.get_or_add_rPr().find(qn("w:rFonts")).set(qn("w:hAnsi"), "Courier New")
        r.font.size = Pt(11)
        fmt(par, indent=Cm(0), spacing=1.0, align=WD_ALIGN_PARAGRAPH.LEFT)
    rep.p("Обучение и оценка выполняются модулями пакета nrg, например python -m nrg.train (обучение и выбор "
          "модели), python -m nrg.regression (регрессия), python -m nrg.eval_agent (оценка агента).",
          before=12)

    letter = rep.appendix("Развёртывание системы")
    rep.p(f"Система разворачивается средствами Docker Compose; состав сервисов приведён в таблице {letter}.1.")
    rep.table("Сервисы Docker Compose", ["Сервис", "Порт", "Назначение"],
              [["api", "8000", "REST API (FastAPI), документация /docs"],
               ["app", "8501", "веб-интерфейс Streamlit"],
               ["llm", "8081", "сервер языковой модели llama-cpp-python (GPU, CUDA)"],
               ["n8n", "5678", "сценарии автоматизации и согласования"],
               ["mailpit", "8025, 1025", "тестовый почтовый сервер (веб-интерфейс, SMTP)"],
               ["mlflow", "5000", "журнал экспериментов (профиль mlflow)"]],
              [2.6, 2.6, 11.3], align=["l", "c", "l"], letter=letter)
    rep.p("Порядок запуска:")
    rep.items(["скопировать файл настроек: cp .env.example .env;",
               "собрать и запустить сервисы: docker compose up -d --build;",
               "импортировать сценарии n8n: docker compose exec n8n sh /workflows/setup_n8n.sh, затем "
               "docker compose restart n8n;",
               "при необходимости запустить MLflow: docker compose --profile mlflow up -d;",
               "открыть интерфейс http://localhost:8501, API – http://localhost:8000/docs, n8n – "
               "http://localhost:5678, почту Mailpit – http://localhost:8025."], align=WD_ALIGN_PARAGRAPH.LEFT)
    rep.p("Для запуска тестов без Docker: python -m venv .venv, установка зависимостей из requirements.txt, "
          "затем python -m nrg.db, python -m nrg.train и python -m pytest -q.")

    # подстановка счётчиков в аннотацию
    counts_run.text = (counts_run.text.replace("{FIG}", str(rep.fig_n)).replace("{TAB}", str(rep.total_tables))
                       .replace("{SRC}", str(len(rep.cites))).replace("{APP}", str(rep.appendix_n)))
    return {"figures": rep.fig_n, "tables": rep.total_tables, "sources": len(rep.cites),
            "appendices": rep.appendix_n, "formulas": rep.formula_n}


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--no-word", action="store_true", help="не обновлять оглавление и не экспортировать PDF")
    args = ap.parse_args()
    build_figures()
    rep = Report()
    stats = build(rep)
    rep.doc.save(DOCX)
    print("DOCX:", DOCX, stats)
    if not args.no_word:
        ps = Path(__file__).resolve().parent / "update_toc_export_pdf.ps1"
        res = subprocess.run(["powershell", "-NoProfile", "-ExecutionPolicy", "Bypass", "-File", str(ps),
                              "-Docx", str(DOCX), "-Pdf", str(PDF)], capture_output=True, text=True)
        print(res.stdout.strip(), res.stderr.strip())
        if res.returncode != 0:
            raise SystemExit("Ошибка обновления документа в Word")


if __name__ == "__main__":
    main()
