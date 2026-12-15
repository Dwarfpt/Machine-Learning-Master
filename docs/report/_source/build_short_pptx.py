# -*- coding: utf-8 -*-
r"""Короткая презентация к защите (7 слайдов) — «Negative Review Guard», стиль E «Тёплый редакционный».

Запуск из корня проекта:
    .venv\Scripts\python.exe docs\report\_source\build_short_pptx.py
    powershell -File docs\report\_source\export_short_pptx.ps1      # PDF (и PNG при -PngDir)

Стиль: фон #F6EFE4, тёмно-синий #13233F, терракота #A8401F, вторичный #4F5566;
Playfair Display — заголовки и цифры, PT Sans — текст (TTF лежат в _source/fonts/).
Все графики — нативные фигуры PowerPoint, без таблиц и картинок.
Результат: docs/report/NRG_zashchita_7_slides.pptx — 16:9, заметки докладчика на каждом слайде.
"""
from __future__ import annotations

import datetime as dt
import re
from pathlib import Path

from lxml import etree
from pptx import Presentation
from pptx.dml.color import RGBColor
from pptx.enum.dml import MSO_LINE_DASH_STYLE
from pptx.enum.shapes import MSO_CONNECTOR, MSO_SHAPE
from pptx.enum.text import MSO_ANCHOR, MSO_AUTO_SIZE, PP_ALIGN
from pptx.oxml.ns import qn
from pptx.util import Emu, Inches, Pt

HERE = Path(__file__).resolve().parent
OUT = HERE.parent / "NRG_zashchita_7_slides.pptx"

# ----------------------------------------------------------------------------- стиль
BG = RGBColor(0xF6, 0xEF, 0xE4)
NAVY = RGBColor(0x13, 0x23, 0x3F)
TERRA = RGBColor(0xA8, 0x40, 0x1F)
GRAY = RGBColor(0x4F, 0x55, 0x66)
BEIGE = RGBColor(0xC9, 0xBB, 0xA6)
RULE = RGBColor(0xC6, 0xC4, 0xC0)   # #13233F с прозрачностью 25% на фоне #F6EFE4
WHITE = RGBColor(0xFF, 0xFF, 0xFF)

SERIF = "Playfair Display"
SANS = "PT Sans"

SW, SH = 13.333, 7.5
L, R = 0.75, 13.333 - 0.75
CW = R - L
NB = " "

AUTHOR = "Димитриу Эдуард"
SIGN = "Димитриу Эдуард · группа IASD 2602 R"


# ----------------------------------------------------------------------------- примитивы
_SHORT = re.compile(r"(?<![\w-])([А-Яа-яЁё]{1,2}) ")


def typo(t):
    """Неразрывные пробелы: после коротких предлогов/союзов и перед тире — без висящих слов."""
    t = _SHORT.sub(lambda m: m.group(1) + NB, t)
    return t.replace(" — ", NB + "— ")


def _set_font(run, font, size, bold=False, italic=False, color=NAVY, spc=None):
    f = run.font
    f.name = font
    f.size = Pt(size)
    f.bold = bold
    f.italic = italic
    f.color.rgb = color
    rpr = run._r.get_or_add_rPr()
    rpr.set("lang", "ru-RU")
    for tag in ("a:ea", "a:cs"):
        el = rpr.find(qn(tag))
        if el is None:
            el = etree.SubElement(rpr, qn(tag))
        el.set("typeface", font)
    if spc is not None:
        rpr.set("spc", str(int(spc * 100)))


def text(s, x, y, w, h, paras, *, anchor="t", align="l", ls=1.0, name=None, **default):
    """paras: str | list[para]; para: str | list[run] | dict(runs=..., align=, sb=); run: str | (str, style)."""
    tb = s.shapes.add_textbox(Inches(x), Inches(y), Inches(w), Inches(h))
    if name:
        tb.name = name
    tf = tb.text_frame
    tf.word_wrap = True
    tf.auto_size = MSO_AUTO_SIZE.NONE
    tf.margin_left = tf.margin_right = tf.margin_top = tf.margin_bottom = 0
    tf.vertical_anchor = {"t": MSO_ANCHOR.TOP, "m": MSO_ANCHOR.MIDDLE, "b": MSO_ANCHOR.BOTTOM}[anchor]
    if isinstance(paras, str):
        paras = [paras]
    for i, para in enumerate(paras):
        p = tf.paragraphs[0] if i == 0 else tf.add_paragraph()
        pal, sb = align, 0
        if isinstance(para, dict):
            pal, sb = para.get("align", align), para.get("sb", 0)
            para = para["runs"]
        if isinstance(para, str):
            para = [para]
        p.alignment = {"l": PP_ALIGN.LEFT, "c": PP_ALIGN.CENTER, "r": PP_ALIGN.RIGHT}[pal]
        p.line_spacing = ls
        if sb:
            p.space_before = Pt(sb)
        for run in para:
            t, st = (run, {}) if isinstance(run, str) else run
            st = {**default, **st}
            for k, piece in enumerate(t.split("\v")):
                if k:
                    p.add_line_break()
                if not piece:
                    continue
                r = p.add_run()
                r.text = typo(piece)
                _set_font(r, st.get("font", SANS), st.get("size", 18), st.get("bold", False),
                          st.get("italic", False), st.get("color", NAVY), st.get("spc"))
    return tb


def rect(s, x, y, w, h, fill, name=None):
    shp = s.shapes.add_shape(MSO_SHAPE.RECTANGLE, Inches(x), Inches(y), Inches(w), Inches(h))
    shp.fill.solid()
    shp.fill.fore_color.rgb = fill
    shp.line.fill.background()
    shp.shadow.inherit = False
    if name:
        shp.name = name
    return shp


def line(s, x1, y1, x2, y2, color=NAVY, w=1.5, dash=None, arrow=False, name=None):
    c = s.shapes.add_connector(MSO_CONNECTOR.STRAIGHT, Inches(x1), Inches(y1), Inches(x2), Inches(y2))
    c.line.color.rgb = color
    c.line.width = Pt(w)
    if dash:
        c.line.dash_style = dash
    sppr = c._element.spPr
    if sppr.find(qn("a:effectLst")) is None:
        etree.SubElement(sppr, qn("a:effectLst"))
    if arrow:
        ln = c.line._get_or_add_ln()
        tail = etree.SubElement(ln, qn("a:tailEnd"))
        tail.set("type", "triangle")
        tail.set("w", "med")
        tail.set("len", "med")
    if name:
        c.name = name
    return c


def header(s, rubric):
    text(s, L, 0.5, 7.5, 0.34, rubric.upper(), size=16, bold=True, color=TERRA, spc=3, name="Рубрика")
    text(s, R - 5.0, 0.5, 5.0, 0.34, "NEGATIVE REVIEW GUARD", align="r", size=16, bold=True, color=NAVY,
         spc=3, name="Проект")
    line(s, L, 0.94, R, 0.94, NAVY, 1.5, name="Линейка шапки")


def title(s, runs, y=1.12, size=32, h=0.75, w=CW):
    return text(s, L, y, w, h, [runs], font=SERIF, size=size, bold=True, color=NAVY, ls=1.0,
                name="Заголовок")


def accent(t):
    return (t, dict(italic=True, color=TERRA))


def bars(s, x, y, w, rows, *, label_w, vmax, pitch, bar_h, fmt, label_size=16, value_inside=True,
         colors=None, avg=None, avg_label=None, name="График"):
    """Горизонтальные столбцы нативными прямоугольниками. rows: [(label, value, color|None)]."""
    bx = x + label_w
    bw = w - label_w
    if avg is not None:
        ax = bx + bw * avg / vmax
        top = y - 0.12
        line(s, ax, top, ax, y + (len(rows) - 1) * pitch + bar_h + 0.06, NAVY, 1.5,
             dash=MSO_LINE_DASH_STYLE.DASH, name=f"{name}: линия среднего")
        text(s, ax - 1.2, top - 0.36, 2.4, 0.32, avg_label, align="c", size=16, bold=True, color=NAVY,
             name=f"{name}: среднее")
    for i, (lab, val, col) in enumerate(rows):
        yy = y + i * pitch
        text(s, x, yy, label_w - 0.1, bar_h, lab, anchor="m", size=label_size, bold=True, color=NAVY,
             name=f"{name}: подпись {i + 1}")
        ln = bw * val / vmax
        fill = col or BEIGE
        rect(s, bx, yy, ln, bar_h, fill, name=f"{name}: столбец {i + 1}")
        dark = fill in (TERRA, NAVY)
        if value_inside:
            text(s, bx, yy, ln - 0.1, bar_h, fmt(val), anchor="m", align="r", size=16, bold=True,
                 color=WHITE if dark else NAVY, name=f"{name}: значение {i + 1}")
        else:
            text(s, bx + ln + 0.1, yy, 1.2, bar_h, fmt(val), anchor="m", size=16, bold=True,
                 color=TERRA if fill == TERRA else NAVY, name=f"{name}: значение {i + 1}")


def notes(s, body):
    s.notes_slide.notes_text_frame.text = " ".join(body.split())


def bg(s):
    s.background.fill.solid()
    s.background.fill.fore_color.rgb = BG


def big(s, x, y, w, h, t, color=NAVY, size=66, name="Крупная цифра", align="l"):
    return text(s, x, y, w, h, t, font=SERIF, size=size, bold=True, color=color, align=align, ls=0.9,
                anchor="b", name=name)


def comma(v, nd=1):
    return f"{v:.{nd}f}".replace(".", ",")


# ============================================================================= 1. Для чего
def s1(s):
    header(s, "Глава 1 · Задача")
    text(s, L, 1.2, 8, 0.45, "Negative Review Guard", font=SERIF, size=24, italic=True, bold=True,
         color=TERRA, name="Название проекта")
    text(s, L, 1.68, 8.6, 1.6, [["Риск провала игры видно ", accent("ещё до релиза")]], font=SERIF, size=48,
         bold=True, color=NAVY, ls=0.95, name="Заголовок")

    # две крупные цифры
    y0 = 3.45
    line(s, L, y0, R, y0, RULE, 1.0, name="Линейка над цифрами")
    cols = [("23%", "игр получают у критиков меньше 60 баллов", TERRA, 5.9),
            ("×2,2", "ниже продажи у таких игр", NAVY, 5.5)]
    x = L
    for i, (num, cap, col, cwid) in enumerate(cols):
        big(s, x, y0 + 0.05, cwid, 1.08, num, col, size=72, name=f"Цифра {i + 1}")
        text(s, x, y0 + 1.2, cwid - 0.3, 0.4, cap, size=20, color=GRAY, name=f"Подпись {i + 1}")
        if i == 0:
            line(s, x + cwid - 0.1, y0 + 0.2, x + cwid - 0.1, y0 + 1.6, RULE, 1.0, name="Разделитель цифр")
        x += cwid + 0.25

    # три шага — линия со стрелками
    ys = 5.5
    line(s, L, ys, R, ys, NAVY, 1.5, name="Линия шагов")
    steps = [f"Найти рискованные{NB}игры", "Понять причины", "Вложиться в меры, которые окупаются"]
    colw = CW / 3
    for i, t in enumerate(steps):
        x = L + i * colw
        text(s, x, ys + 0.15, 0.4, 0.5, str(i + 1), font=SERIF, bold=True, color=TERRA, size=28, ls=0.9,
             name=f"Шаг {i + 1}: номер")
        text(s, x + 0.45, ys + 0.2, colw - 1.25, 0.75, t, size=20, bold=True, color=NAVY, ls=1.0,
             name=f"Шаг {i + 1}")
        if i < 2:
            ax = x + colw - 0.68
            line(s, ax, ys + 0.42, ax + 0.45, ys + 0.42, TERRA, 2.0, arrow=True, name=f"Стрелка {i + 1}")
    text(s, L, 6.68, CW, 0.32, f"{SIGN} · 2026", size=16, color=GRAY, name="Подпись автора")

    notes(s, """
Здравствуйте, меня зовут Эдуард Димитриу, мой проект называется Negative Review Guard. Я делаю его для
издателя, который за полгода до релиза решает, какие игры доработать и куда вложить деньги. Почти каждая
четвёртая игра получает у критиков меньше 60 баллов, а медианные продажи у таких игр — 0,14 миллиона копий
против 0,31 миллиона у остальных, то есть в 2,2 раза ниже. Успехом я считаю четыре вещи: модель заметно
лучше случайного выбора, ловит большинство провалов, каждая предложенная мера окупается, а дорогие меры
утверждает человек. Выгоду меры я считаю просто: снижение риска, умноженное на выручку под риском.
""")


# ============================================================================= 2. Данные
def s2(s):
    header(s, "Глава 2 · Данные")
    title(s, ["Учим модель только на том, что известно ", accent("до релиза")])

    y0 = 2.05
    nums = [(f"16{NB}552", "игры · Kaggle + CORGIS", NAVY), (f"8{NB}140", "с оценкой критиков", NAVY),
            ("23%", "из них провал (< 60)", TERRA)]
    cw3 = CW / 3
    for i, (num, cap, col) in enumerate(nums):
        x = L + i * cw3 + (0.3 if i else 0)
        big(s, x, y0, cw3 - 0.4, 1.0, num, col, size=64, name=f"Цифра {i + 1}")
        text(s, x, y0 + 1.06, cw3 - 0.5, 0.36, cap, size=18, color=GRAY, name=f"Подпись {i + 1}")
        if i < 2:
            xr = L + (i + 1) * cw3 - 0.05
            line(s, xr, y0 + 0.05, xr, y0 + 1.45, RULE, 1.0, name=f"Разделитель {i + 1}")
    line(s, L, 3.6, R, 3.6, NAVY, 1.0, name="Линейка")

    # слева: шкала времени
    lw = 4.6
    text(s, L, 3.82, lw, 0.85, ["Проверяем на будущем,", "как в жизни"], font=SERIF, size=22, italic=True,
         bold=True, color=NAVY, ls=1.0, name="Подпись шкалы")
    yt = 4.95
    w_tr = 2.4
    w_te = lw - w_tr - 0.06
    text(s, L, yt, w_tr, 0.7, [[("Обучение", dict(bold=True)), " · до 2012"], f"7{NB}149 игр"], size=18,
         color=NAVY, ls=1.0, name="Обучение")
    text(s, L + w_tr + 0.06, yt, w_te + 0.1, 0.7, [[("Тест", dict(bold=True)), " · 2013–2016"], "991"], size=18,
         color=TERRA, ls=1.0, name="Тест")
    rect(s, L, yt + 0.78, w_tr, 0.09, NAVY, name="Шкала: обучение")
    rect(s, L + w_tr + 0.06, yt + 0.78, w_te, 0.09, TERRA, name="Шкала: тест")

    # слева внизу: вывод про сиквелы
    text(s, L, 6.1, lw, 0.85, [[("Сиквелы проваливаются почти вдвое реже: ", dict(italic=True)),
                                ("14% против 27%", dict(bold=True, color=TERRA))]], font=SERIF, size=20,
         color=NAVY, ls=1.0, name="Вывод про сиквелы")

    # справа: график
    gx = 5.75
    gw = R - gx
    text(s, gx, 3.8, 3.8, 0.4, "Где чаще провалы, %", font=SERIF, size=20, bold=True, color=NAVY,
         name="График: заголовок")
    avg = 23.3
    rows = [("Приключения", 29.5), ("Экшен", 28.3), ("Гонки", 25.9), ("Шутер", 21.1), ("Спорт", 18.4),
            ("RPG", 15.7), ("Стратегия", 14.3)]
    bars(s, gx, 4.42, gw, [(n, v, TERRA if v > avg else None) for n, v in rows], label_w=1.75, vmax=32,
         pitch=0.36, bar_h=0.29, fmt=lambda v: comma(v), avg=avg, avg_label="среднее 23,3",
         name="Провалы по жанрам")

    notes(s, """
Я объединил два набора, Kaggle и CORGIS, в базу SQLite и сделал к ней API. Перед обучением прошёл 23 проверки
качества: убрал значения tbd, дубли и игры «из будущего». Модель видит 32 признака без утечки — платформу,
жанр, студию, сиквел, — причём историю студии я считаю только по прошлым годам. Данные делю по времени:
учусь на играх до 2012 года, проверяю на 2013–2016, а внутри обучающей части использую пятикратную
кросс-валидацию. Провалов меньше четверти, поэтому я ставлю веса классов, смотрю на PR-AUC и подбираю порог
отдельно. Ещё важно, что доля экшена выросла с 17% до 32–35%, так что тестовые годы заметно отличаются от
обучающих.
""")


# ============================================================================= 3. Моделирование
def s3(s):
    header(s, "Глава 3 · Модели")
    title(s, ["От простой модели к сложной: ", accent("что дал каждый шаг")])

    # слева: три шага
    lw = 4.4
    steps = [f"11 моделей — лучшая{NB}LightGBM", f"Подбор параметров: 0,550{NB}→{NB}0,574", "Ансамбли не дали прироста"]
    y = 2.2
    for i, t in enumerate(steps):
        yy = y + i * 1.25
        line(s, L, yy, L + lw, yy, RULE, 1.0, name=f"Линейка шага {i + 1}")
        text(s, L, yy + 0.12, 0.6, 0.9, str(i + 1), font=SERIF, size=44, bold=True, color=TERRA, ls=0.9,
             name=f"Номер шага {i + 1}")
        text(s, L + 0.75, yy + 0.2, lw - 0.75, 0.85, t, size=20, bold=True, color=NAVY, ls=1.05,
             name=f"Шаг {i + 1}")

    # справа: график PR-AUC
    gx = 5.75
    gw = R - gx
    text(s, gx, 2.1, gw, 0.4, "Качество на кросс-валидации (PR-AUC)", font=SERIF, size=20, bold=True,
         color=NAVY, name="График: заголовок")
    rows = [("Случайный выбор", 0.246, BEIGE), ("Логистическая регрессия", 0.467, NAVY),
            ("Random Forest", 0.539, NAVY), ("LightGBM", 0.550, NAVY), ("LightGBM + подбор", 0.574, TERRA)]
    bars(s, gx, 2.75, gw, rows, label_w=2.75, vmax=0.70, pitch=0.62, bar_h=0.42,
         fmt=lambda v: comma(v, 3), value_inside=False, name="PR-AUC")

    line(s, L, 6.05, R, 6.05, NAVY, 1.0, name="Линейка")
    text(s, L, 6.25, CW, 0.4, [[("Проверка AutoML: ", dict(bold=True, color=TERRA)),
                                ("435 моделей — тот же уровень", dict())]], size=20, color=NAVY,
         name="Проверка AutoML")

    notes(s, """
Я сравнил 11 моделей из 7 семейств, и лучшей оказалась LightGBM. Подбор параметров поднял PR-AUC на
кросс-валидации с 0,550 до 0,574. Ансамбли не помогли: голосование «3 из 5» дало 0,488, усреднение — те же
0,574, стекинг — 0,486. Я пробовал и регрессию самой оценки: средняя ошибка 8,3 балла на кросс-валидации,
но ловит она лишь 19–20% провалов. Для проверки я запустил AutoML — LazyPredict 64 модели, H2O 347 и PyCaret
24, — и все 435 вышли на тот же уровень, значит, потолок задают данные, а не выбор алгоритма.
""")


# ============================================================================= 4. Оценка
def s4(s):
    header(s, "Глава 4 · Оценка")
    title(s, ["Модель находит ", accent("2 из 3 провалов")])

    # слева: 68%
    lw = 5.3
    line(s, L, 2.15, L + lw, 2.15, RULE, 1.0, name="Линейка")
    big(s, L - 0.05, 2.2, lw, 1.75, "68%", TERRA, size=120, name="68%")
    # полоса 96 из 141
    yb = 4.12
    w96 = lw * 96 / 141
    rect(s, L, yb, w96, 0.16, TERRA, name="Найдено 96")
    rect(s, L + w96 + 0.04, yb, lw - w96 - 0.04, 0.16, BEIGE, name="Пропущено 45")
    text(s, L, 4.45, lw, 0.85, "провалов найдено на тесте\v2013–2016 (96 из 141)", font=SERIF, size=22,
         bold=True, color=NAVY, ls=1.05, name="Подпись 68%")

    # справа: две карточки
    cx = 6.75
    cw = R - cx
    line(s, cx, 2.15, R, 2.15, RULE, 1.0, name="Карточка 1: линейка")
    text(s, cx, 2.3, cw, 0.75, [[("0,294", dict(color=TERRA)), (" против ", dict(size=26, color=GRAY)),
                                 ("0,142", dict(color=GRAY))]], font=SERIF, size=40, bold=True, anchor="b",
         name="Карточка 1: цифры")
    text(s, cx, 3.12, cw, 0.4, "вдвое лучше случайного выбора (PR-AUC)", size=20, color=NAVY,
         name="Карточка 1: текст")

    line(s, cx, 3.85, R, 3.85, RULE, 1.0, name="Карточка 2: линейка")
    text(s, cx, 4.0, 1.6, 0.75, "86%", font=SERIF, size=40, bold=True, color=GRAY, anchor="b",
         name="Карточка 2: цифра")
    text(s, cx, 4.82, cw, 1.0, [[("accuracy", dict(bold=True)),
                                 " даёт ответ «провалов не будет» — и не находит ни одного."],
                                [("Поэтому смотрим на PR-AUC.", dict(bold=True, color=TERRA))]],
         size=20, color=NAVY, ls=1.05, name="Карточка 2: текст")

    line(s, L, 6.05, R, 6.05, NAVY, 1.0, name="Линейка")
    text(s, L, 6.25, CW, 0.4, [[("Ложная тревога", dict(bold=True)), " — лишняя проверка.   ",
                                ("Пропущенный провал", dict(bold=True, color=TERRA)), " — потерянные продажи."]],
         size=20, color=NAVY, name="Цена ошибок")

    notes(s, """
На тесте 2013–2016 модель нашла 96 провалов из 141, то есть 68%. Порог 0,16 я выбрал по метрике F2 на
кросс-валидации, а не на тесте; точность при нём 0,254, ROC-AUC — 0,737. PR-AUC на тесте 0,294 ниже, чем
0,574 на кросс-валидации, потому что это более поздние годы и провалов там меньше, 14,2%, но это всё равно
вдвое лучше случайного выбора. Accuracy здесь обманывает: ответ «провалов не будет» даёт 86% и не находит ни
одного провала. LightGBM я оставил, потому что она лучшая по кросс-валидации, даёт точные SHAP-объяснения и
быстро считает сценарии «что будет, если». Это инструмент, чтобы решить, какие игры проверять первыми, а не
оракул.
""")


# ============================================================================= 5. Причины и меры
def s5(s):
    header(s, "Глава 5 · Причины и меры")
    title(s, ["Главный фактор риска — ", accent("студия, а не жанр")])

    # слева: SHAP
    gw = 6.6
    text(s, L, 2.1, gw, 0.4, "Что сильнее всего влияет на риск", font=SERIF, size=20, bold=True, color=NAVY,
         name="SHAP: заголовок")
    rows = [("История студии", 0.86, TERRA), ("Год релиза", 0.78, NAVY), ("Опыт студии", 0.35, TERRA),
            ("Число платформ", 0.28, NAVY), ("Сиквел", 0.27, NAVY)]
    bars(s, L, 2.75, gw, rows, label_w=2.1, vmax=1.0, pitch=0.62, bar_h=0.42, fmt=lambda v: comma(v, 2),
         value_inside=False, name="SHAP")

    # справа: та же игра — другая студия
    cx = 8.0
    cw = R - cx
    line(s, cx, 2.15, R, 2.15, RULE, 1.0, name="Студии: линейка")
    text(s, cx, 2.25, cw, 0.45, "Та же игра — другая студия", font=SERIF, size=20, bold=True, italic=True,
         color=NAVY, name="Студии: заголовок")
    studios = [("Naughty Dog", "6%", NAVY), ("без студии", "16%", GRAY), ("FUN Labs", "24%", TERRA)]
    for i, (n, v, col) in enumerate(studios):
        yy = 2.95 + i * 0.95
        text(s, cx, yy, 1.75, 0.85, v, font=SERIF, size=44, bold=True, color=col, anchor="m", ls=0.9,
             name=f"Студия {i + 1}: риск")
        text(s, cx + 1.85, yy, cw - 1.85, 0.85, n, size=20, bold=True, color=NAVY, anchor="m",
             name=f"Студия {i + 1}: название")
        if i < 2:
            line(s, cx, yy + 0.9, R, yy + 0.9, RULE, 0.75, name=f"Студии: разделитель {i + 1}")

    line(s, L, 6.05, R, 6.05, NAVY, 1.0, name="Линейка")
    text(s, L, 6.25, CW, 0.4, [[("В план идут только окупающиеся меры. ", dict(bold=True)),
                                "Дороже 50 тыс. $ — решает менеджер."]], size=20, color=NAVY,
         name="Правило мер")

    notes(s, """
Объяснения SHAP показывают, что сильнее всего на риск влияют история студии и год релиза, а жанр в первую
пятёрку не попал. Если взять одну и ту же игру и поменять только студию, риск меняется от 6% у Naughty Dog до
24% у FUN Labs, а без студии он 16%. Меры я оцениваю в деньгах: разница вероятностей провала до и после
меры, умноженная на выручку под риском, и в план беру не больше трёх окупающихся мер. Перенос релиза на три
месяца даёт минус 25% к риску и стоит 300 тысяч долларов, расширенное тестирование — минус 15% за 60 тысяч,
плейтест и превью — минус 10% и минус 5% за 25 и 15 тысяч. Эффект от контента и выбора платформ я проверяю
через сценарии «что будет, если».
""")


# ============================================================================= 6. Система
def s6(s):
    header(s, "Глава 6 · Система")
    title(s, ["От новой игры до задачи команде —\v", accent("без ручной работы")], h=1.3)

    steps = ["Новая игра", "Прогноз и причины", "AI-агент предлагает меры", "Менеджер: одобрить / отклонить",
             "Задача команде"]
    n = len(steps)
    gap = 0.3
    sw = (CW - gap * (n - 1)) / n
    y = 2.85
    for i, t in enumerate(steps):
        x = L + i * (sw + gap)
        hl = i in (2, 3)
        rect(s, x, y, sw, 0.08, TERRA if hl else NAVY, name=f"Шаг {i + 1}: полоса")
        text(s, x, y + 0.22, sw, 0.95, str(i + 1), font=SERIF, size=54, bold=True,
             color=TERRA if hl else NAVY, ls=0.9, name=f"Шаг {i + 1}: номер")
        text(s, x, y + 1.25, sw, 1.0, t, size=20, bold=True, color=NAVY, ls=1.05, name=f"Шаг {i + 1}: текст")
        if i < n - 1:
            ax = x + sw - 0.62
            line(s, ax, y + 0.72, ax + 0.5, y + 0.72, TERRA, 2.0, arrow=True, name=f"Стрелка {i + 1}")

    line(s, L, 5.4, R, 5.4, NAVY, 1.0, name="Линейка")
    text(s, L, 5.6, CW, 0.45, "Веб-приложение RU / RO / EN · ежедневная загрузка данных · письмо и журнал через n8n",
         size=20, bold=True, color=NAVY, name="Возможности")
    text(s, L, 6.2, CW, 0.4, "MLflow · Docker · мониторинг дрейфа · 16 тестов", size=18, color=GRAY,
         name="Инфраструктура")

    notes(s, """
Вся цепочка работает без ручной работы: новая игра попадает в базу, модель даёт прогноз и причины, а AI-агент
предлагает меры. Агент — не чат-бот: у него 7 инструментов, база знаний с поиском по документам (RAG) и
локальная языковая модель, он сам анализирует игру и рекомендует меры. Дальше подключается n8n: если мера
дороже 50 тысяч долларов, менеджер получает письмо с кнопками Approve и Reject, дешёвые меры запускаются
сразу, а всё записывается в журнал в Google Sheets. Каждый день в 08:00 робот RPA берёт CSV с новыми играми,
проверяет его, кладёт в базу, строит прогноз и присылает письмо о рискованных играх. Сервис работает на
FastAPI с 13 методами, а в MLflow записано 102 запуска.
""")


# ============================================================================= 7. Итог
def s7(s):
    header(s, "Итог")
    title(s, ["Риск виден заранее, ", accent("решения — в деньгах")])

    lw = 4.6
    line(s, L, 2.15, L + lw, 2.15, RULE, 1.0, name="Линейка 68%")
    big(s, L - 0.05, 2.2, lw, 1.6, "68%", TERRA, size=110, name="68%")
    text(s, L, 3.95, lw, 0.85, "провалов издатель видит за полгода до релиза", font=SERIF, size=22,
         bold=True, color=NAVY, ls=1.05, name="Подпись 68%")

    cx = 6.0
    cw = R - cx
    pts = ["Причины для каждой игры и сценарии «что будет, если…»",
           "План мер: только окупающиеся, дорогие утверждает человек"]
    for i, t in enumerate(pts):
        yy = 2.15 + i * 1.3
        line(s, cx, yy, R, yy, RULE, 1.0, name=f"Пункт {i + 1}: линейка")
        text(s, cx, yy + 0.15, 0.6, 0.8, str(i + 1), font=SERIF, size=40, bold=True, color=TERRA, ls=0.9,
             name=f"Пункт {i + 1}: номер")
        text(s, cx + 0.75, yy + 0.2, cw - 0.75, 0.9, t, font=SERIF, size=22, bold=True, color=NAVY, ls=1.05,
             name=f"Пункт {i + 1}: текст")
    text(s, cx, 4.85, cw, 0.4, [[("Требования курса: ", dict(bold=True, color=TERRA)),
                                 ("9 из 9 ✓", dict(bold=True))]], size=20, color=NAVY, name="Требования курса")

    line(s, L, 5.55, R, 5.55, NAVY, 1.5, name="Линейка подвала")
    text(s, L, 5.78, 6.4, 0.95, [["Рынок, декабрь 2026: ", ("73%", dict(bold=True, color=NAVY)),
                                  " топ-100 Steam — старые игры, новинке пробиться трудно"]], size=18,
         color=GRAY, ls=1.05, name="Рынок")
    text(s, R - 5.6, 5.68, 5.6, 0.62, "Спасибо! Вопросы?", font=SERIF, size=36, bold=True, italic=True,
         color=NAVY, align="r", name="Спасибо")
    text(s, R - 5.6, 6.35, 5.6, 0.34, SIGN, size=16, color=GRAY, align="r", name="Подпись автора")

    notes(s, """
Итог такой: издатель видит 68% провалов за полгода до релиза, понимает причины и получает план мер, который
окупается. Все 9 требований курса выполнены: база данных и API, разведочный анализ, больше двух моделей,
прогноз на новых данных, веб-приложение, SHAP, агент с двумя и более инструментами, n8n с человеком в контуре
и бонус — MLflow, Docker и мониторинг. Срез Steam на декабрь 2026 показывает, что 73% топ-100 — старые игры,
61,5% игроков проводят время в бесплатных играх, а медиана Metacritic у хитов — 85; но это популярность у
игроков на PC, а не оценки критиков, и в модель она пока не входит. Ограничения я вижу три: данные только до
2016 года, нет месяца релиза, а эффекты мер — это допущения. Спасибо за внимание, готов ответить на вопросы.
""")


# ----------------------------------------------------------------------------- сборка
def core_props(prs):
    cp = prs.core_properties
    now = dt.datetime.now().replace(microsecond=0)
    cp.author = AUTHOR
    cp.last_modified_by = AUTHOR
    cp.title = "Negative Review Guard — защита (7 слайдов)"
    cp.subject = "Прогноз провала игры у критиков до релиза и выбор окупающихся мер"
    cp.keywords = "машинное обучение; LightGBM; SHAP; AI-агент; n8n"
    cp.language = "ru-RU"
    cp.revision = 1
    cp.created = now
    cp.modified = now


def main():
    prs = Presentation()
    prs.slide_width = Inches(SW)
    prs.slide_height = Inches(SH)
    blank = prs.slide_layouts[6]
    for fn in (s1, s2, s3, s4, s5, s6, s7):
        s = prs.slides.add_slide(blank)
        bg(s)
        fn(s)
    core_props(prs)
    prs.save(OUT)
    print(OUT)


if __name__ == "__main__":
    main()
