# -*- coding: utf-8 -*-
r"""Короткая презентация к защите (7 слайдов, структура CRISP-DM) — «Negative Review Guard».

Запуск из корня проекта:
    .venv\Scripts\python.exe docs\report\build_short_pptx.py

Стиль, палитра и вспомогательные функции импортируются из build_slides_pptx.py (тот же каталог).
Цифры — из docs/report/slides_outline.md, docs/report/Podgotovka_k_zashchite.docx, artifacts/ и reports/.
Результат: docs/report/NRG_zashchita_7_slides.pptx — 16:9, заметки докладчика на каждом слайде.
"""
from __future__ import annotations

import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))

import build_slides_pptx as B  # noqa: E402
from build_slides_pptx import (  # noqa: E402
    BG_DARK, BLUE, BLUE_D, BORDER, BOTTOM, CARD, CW, DARK2, F_BODY, F_HEAD, F_MONO, GRAY, GRAY_L, HL_BLUE,
    HL_ORANGE, IMG, ML, NBSP, ORANGE, ORANGE_D, ROW_ALT, SH, SW, TEXT, TEXT2, TEXT2_D, TRACK, WHITE,
    arrow, bar_chart, card, core_props, deco_grid, eyebrow, fill_tf, frame, group, label, nb, picture, rect,
    scale_masters, set_bg, set_title, setup_theme, table, tbox, text_w,
)
from pptx import Presentation  # noqa: E402
from pptx.util import Emu  # noqa: E402

HERE = Path(__file__).resolve().parent
OUT = HERE / "NRG_zashchita_7_slides.pptx"


def _flow(c, x, y, w, h, head, sub, fill=CARD, line=BORDER, hcol=TEXT, scol=TEXT2, hsize=15, ssize=12):
    shp = rect(c, x, y, w, h, fill=fill, line=line, line_w=1.0, radius=0.1)
    fill_tf(shp.text_frame, [[(head, dict(font=F_HEAD, size=hsize, color=hcol))],
                             [(sub, dict(size=ssize, color=scol))]],
            margins=(0.08, 0.04, 0.08, 0.04), anchor="m", align="c", ls=1.0)
    return shp


# ============================================================================= 1. Для чего
def s1(s, n):
    set_bg(s, BG_DARK)
    deco_grid(s, 10.55, 0.55, cols=4, rows=3, size=0.42, gap=0.14,
              accents={(0, 2): ORANGE_D, (2, 0): BLUE_D})
    eyebrow(s, "МАГИСТЕРСКИЙ ПРОЕКТ · MACHINE LEARNING · 1 · ДЛЯ ЧЕГО", x=0.8, y=0.55, w=9.4, color=ORANGE_D)
    set_title(s, "Negative Review Guard", WHITE, x=0.8, y=0.95, w=9.4, size=44, ls=1.0)
    tbox(s, 0.8, 1.88, 9.6, 0.45,
         "Риск плохого отзыва критиков — ещё до релиза игры",
         size=20, color=TEXT2_D, ls=1.05, name="Подзаголовок")
    y, h, gap = 2.6, 3.85, 0.25
    cw = (SW - 1.6 - 3 * gap) / 4
    pad = 0.28
    iw = cw - 2 * pad
    cards = []
    # 1 — пользователь
    x = 0.8
    g = group(s, "Карточка: пользователь")
    card(g, x, y, cw, h, dark=True)
    label(g, x + pad, y + 0.25, iw, "ПОЛЬЗОВАТЕЛЬ", color=ORANGE_D)
    tbox(g, x + pad, y + 0.7, iw, 3.0,
         [[("Издатель видеоигр ", dict(font=F_HEAD, color=WHITE)), ("до релиза", dict(font=F_HEAD, color=ORANGE_D))],
          {"runs": "Решает, какие игры доработать и куда вложить бюджет, пока ещё можно что-то изменить",
           "color": TEXT2_D, "sb": 8}],
         size=15, color=WHITE, ls=1.05)
    # 2 — проблема
    x += cw + gap
    g = group(s, "Карточка: проблема")
    card(g, x, y, cw, h, dark=True)
    label(g, x + pad, y + 0.25, iw, "ПРОБЛЕМА", color=ORANGE_D)
    tbox(g, x + pad, y + 0.62, iw, 0.7, "23%", font=F_HEAD, size=36, color=ORANGE_D)
    tbox(g, x + pad, y + 1.3, iw, 0.6, "игр получают оценку критиков ниже 60", size=14, color=WHITE, ls=1.02)
    tbox(g, x + pad, y + 2.05, iw, 0.7, "×2.2", font=F_HEAD, size=36, color=ORANGE_D)
    tbox(g, x + pad, y + 2.73, iw, 0.95,
         "ниже медианные продажи: " + nb("0.14 млн") + " против " + nb("0.31 млн") + " копий",
         size=14, color=WHITE, ls=1.02)
    # 3 — ценность
    x += cw + gap
    g = group(s, "Карточка: ценность")
    card(g, x, y, cw, h, dark=True)
    label(g, x + pad, y + 0.25, iw, "ЦЕННОСТЬ", color=ORANGE_D)
    tbox(g, x + pad, y + 0.7, iw, 3.05,
         ["1. Заранее найти рискованные игры",
          {"runs": "2. Понять причины", "sb": 4},
          {"runs": "3. Вложиться в окупающиеся меры:", "sb": 4},
          {"runs": [("выгода = снижение риска × выручка под риском", dict(font=F_HEAD, color=ORANGE_D))], "sb": 2},
          {"runs": "Дорогие меры — через менеджера", "sb": 6, "color": TEXT2_D}],
         size=14, color=WHITE, ls=1.03)
    # 4 — критерий успеха
    x += cw + gap
    g = group(s, "Карточка: критерий успеха")
    card(g, x, y, cw, h, fill="22324F", dark=True)
    label(g, x + pad, y + 0.25, iw, "КРИТЕРИЙ УСПЕХА", color=BLUE_D)
    tbox(g, x + pad, y + 0.7, iw, 3.05,
         ["• PR-AUC заметно выше доли провалов (лучше случайного выбора)",
          {"runs": "• ловит большинство провалов", "sb": 4},
          {"runs": "• каждая мера в плане окупается, дорогие утверждает человек", "sb": 4}],
         size=14, color=WHITE, ls=1.03)
    tbox(s, 0.8, 6.75, 6.0, 0.4, "[ФИО] · [Группа]", size=16, color=TEXT2_D, name="Автор")
    tbox(s, SW - 0.8 - 3.0, 6.75, 3.0, 0.4, "2026", size=16, color=TEXT2_D, align="r", name="Год")
    return ("Добрый день! Мой проект — Negative Review Guard. Пользователь — издатель видеоигр, у которого игра "
            "ещё не вышла. Проблема в том, что 23% игр получают у критиков меньше 60 баллов, и медианные продажи "
            "у них в 2,2 раза ниже: 0,14 миллиона копий против 0,31. Узнаём мы об этом только после релиза, когда "
            "исправлять поздно. Поэтому система заранее находит рискованные игры, объясняет причины и предлагает "
            "только те меры, которые окупаются, а дорогие отправляет на согласование менеджеру.")


# ============================================================================= 2. Данные
def s2(s, n):
    top = frame(s, n, "2 · ДАННЫЕ И ИХ ОБРАБОТКА · DATA UNDERSTANDING + PREPARATION",
                "8" + NBSP + "140 игр, дорелизные признаки, проверка «на будущем»")
    gap = 0.25
    y1 = top
    h1 = 2.55
    cw = (CW - 2 * gap) / 3
    pad = 0.25
    iw = cw - 2 * pad
    # A — источники
    x = ML
    g = group(s, "Карточка: источники")
    card(g, x, y1, cw, h1)
    label(g, x + pad, y1 + 0.18, iw, "2 ИСТОЧНИКА → SQLITE", color=ORANGE)
    tbox(g, x + pad, y1 + 0.55, iw, 0.9,
         [[("Kaggle", dict(font=F_HEAD)), (" (VGChartz + Metacritic) · " + nb("16 719"), {})],
          [("CORGIS", dict(font=F_HEAD)), (" (длина игры, игроки) · " + nb("1 212"), {})]],
         size=13, color=TEXT2, ls=1.05)
    tbox(g, x + pad, y1 + 1.35, iw, 0.95,
         [[(nb("16 552"), dict(font=F_HEAD, size=22, color=ORANGE)), (" игры в базе", dict(size=14))],
          [(nb("8 140"), dict(font=F_HEAD, size=22, color=ORANGE)), (" с оценкой критиков", dict(size=14))]],
         color=TEXT, ls=0.95)
    # B — качество
    x += cw + gap
    g = group(s, "Карточка: качество")
    card(g, x, y1, cw, h1)
    label(g, x + pad, y1 + 0.18, iw, "23 ПРОВЕРКИ КАЧЕСТВА", color=ORANGE)
    tbox(g, x + pad, y1 + 0.55, iw, 1.6,
         ["• 51% строк Kaggle без оценки",
          "• «tbd» вместо чисел (" + nb("2 425") + " строк)",
          "• игры «из будущего», дубли",
          "• константные колонки удалены"],
         size=14, color=TEXT, ls=1.08)
    # C — EDA
    x += cw + gap
    g = group(s, "Карточка: EDA")
    card(g, x, y1, cw, h1)
    label(g, x + pad, y1 + 0.18, iw, "EDA · ЧТО УВИДЕЛИ", color=ORANGE)
    tbox(g, x + pad, y1 + 0.55, iw, h1 - 0.65,
         ["• провалов 23%: классы несбалансированы",
          "• тренд: 25–31% провалов в 2006–2010, 9–18% в 2013–2016",
          "• месяца релиза нет → цикл рынка = возраст платформы"],
         size=14, color=TEXT, ls=1.08)
    # нижний ряд: признаки + разбиение
    y2 = y1 + h1 + gap
    h2 = BOTTOM - y2
    wl = 4.9
    g = group(s, "Карточка: признаки")
    card(g, ML, y2, wl, h2, dark=True)
    tbox(g, ML + pad, y2 + 0.2, wl - 2 * pad, 0.5,
         [[("32 признака", dict(font=F_HEAD, size=20, color=WHITE)), ("  без утечки", dict(size=16, color=ORANGE_D))]])
    tbox(g, ML + pad, y2 + 0.72, wl - 2 * pad, h2 - 0.85,
         ["• только известное до релиза: платформа, жанр, студия, сиквел",
          "• продажи и оценки игроков исключены",
          "• история студии и издателя — по прошлым годам"],
         size=14, color=TEXT2_D, ls=1.05)
    # временное разбиение
    rx = ML + wl + gap
    rw = SW - ML - rx
    g = group(s, "Временное разбиение")
    card(g, rx, y2, rw, h2)
    label(g, rx + pad, y2 + 0.18, rw - 2 * pad, "ВРЕМЕННОЕ РАЗБИЕНИЕ · МОДЕЛЬ ВИДИТ ТОЛЬКО ПРОШЛОЕ", color=ORANGE)
    by, bh = y2 + 0.62, 0.62
    bw = rw - 2 * pad
    tr = bw * 7149 / 8140
    b1 = rect(g, rx + pad, by, tr - 0.04, bh, fill=BLUE, radius=0.08)
    fill_tf(b1.text_frame, [[("Обучение ≤ 2012 · ", dict(font=F_HEAD)), (nb("7 149") + " игр · 24.6% провалов", {})]],
            anchor="m", align="c", size=14, color=WHITE)
    b2 = rect(g, rx + pad + tr, by, bw - tr, bh, fill=ORANGE, radius=0.08)
    fill_tf(b2.text_frame, [[("Тест", dict(font=F_HEAD))]], anchor="m", align="c", size=14, color=WHITE)
    tbox(g, rx + pad, by + bh + 0.06, bw, 0.3,
         [[("5-fold CV на обучении", dict(color=BLUE)),
           ("   ·   тест 2013–2016: 991 игра, 14.2% провалов", dict(color=ORANGE))]],
         size=13, align="r")
    tbox(g, rx + pad, by + bh + 0.45, bw, h2 - (by - y2) - bh - 0.5,
         [[("Дисбаланс → ", dict(font=F_HEAD, color=TEXT)),
           ("веса классов, метрика PR-AUC, отдельный порог", dict(color=TEXT2))]],
         size=14, ls=1.05)
    return ("Данные — два открытых источника: Kaggle с оценками Metacritic и продажами и CORGIS с длиной игры. "
            "Я свёл их в базу SQLite: 16 552 игры, из них 8 140 с оценкой критиков. До обучения прошло 23 проверки "
            "качества — пропуски, «tbd» в числовых полях, дубли и игры «из будущего». Главный принцип подготовки — "
            "никакой утечки: 32 признака, только то, что известно до релиза, а история студии считается лишь по "
            "прошлым годам. Проверка честная — по времени: учимся на играх до 2012 года, тестируем на 2013–2016, "
            "а дисбаланс классов учитываем весами и метрикой PR-AUC.")


# ============================================================================= 3. Моделирование
CV_MODELS = [("Константа (baseline)", 0.246), ("Naive Bayes", 0.379), ("Дерево решений", 0.441),
             ("Логистическая регрессия", 0.467), ("KNN", 0.470), ("SVM", 0.503), ("Random Forest", 0.539),
             ("XGBoost", 0.540), ("LightGBM", 0.550), ("LightGBM + подбор", 0.574)]


def s3(s, n):
    top = frame(s, n, "3 · МОДЕЛИРОВАНИЕ · MODELING",
                "Три этапа моделирования, AutoML — как контроль")
    lw = 6.75
    gap = 0.2
    steps = [
        ("1", "11 моделей · 7 семейств, линейные и нелинейные",
         "логистическая регрессия, деревья, KNN, SVM, бустинг",
         "есть ли сигнал и нужна ли нелинейность?"),
        ("2", "Подбор гиперпараметров",
         "RandomizedSearch на 5-fold CV: LightGBM " + nb("0.550 → 0.574"),
         "выжать максимум из лидера"),
        ("3", "Ансамбли из 5 лучших",
         "«3 из 5» 0.488 · усреднение вероятностей 0.574 · стекинг 0.486",
         "помогает ли объединение моделей?"),
    ]
    sh = 1.12
    y = top
    for num, head, body, why in steps:
        g = group(s, f"Этап {num}")
        card(g, ML, y, lw, sh)
        B.badge(g, ML + 0.42, y + sh / 2, 0.48, ORANGE, num, size=16)
        tbox(g, ML + 0.85, y + 0.12, lw - 1.05, 0.34, head, font=F_HEAD, size=16, color=TEXT)
        tbox(g, ML + 0.85, y + 0.44, lw - 1.05, 0.66,
             [body, [("Зачем: ", dict(font=F_HEAD, color=ORANGE)), (why, dict(color=ORANGE))]],
             size=13, color=TEXT2, ls=1.0)
        y += sh + 0.15
    # альтернативы
    ah = BOTTOM - y
    aw = (lw - gap) / 2
    g = group(s, "Регрессия")
    card(g, ML, y, aw, ah, dark=True)
    tbox(g, ML + 0.22, y + 0.12, aw - 0.4, ah - 0.2,
         [[("Регрессия оценки 0–100", dict(font=F_HEAD, color=WHITE, size=15))],
          [("MAE 8.3 балла на CV", dict(color=ORANGE_D))],
          [("правило «< 60» ловит лишь ~19–20% провалов", dict(color=TEXT2_D))]],
         size=13, ls=1.02)
    g = group(s, "AutoML")
    card(g, ML + aw + gap, y, aw, ah, dark=True)
    tbox(g, ML + aw + gap + 0.22, y + 0.12, aw - 0.4, ah - 0.2,
         [[("AutoML · 411 моделей", dict(font=F_HEAD, color=WHITE, size=15))],
          [("LazyPredict 64 + H2O 347", dict(color=ORANGE_D))],
          [("плюс PyCaret 24 — тот же сплит и признаки", dict(color=TEXT2_D))]],
         size=13, ls=1.02)
    # график
    gx = ML + lw + 0.35
    gw = SW - ML - gx
    label(s, gx, top - 0.05, gw, "CV PR-AUC (5-FOLD), ЭТАПЫ 1–2", color=TEXT2, name="Подпись графика")
    cats = [m for m, _ in CV_MODELS]
    vals = [v for _, v in CV_MODELS]
    cols = [GRAY_L] + [GRAY] * (len(vals) - 2) + [ORANGE]
    bar_chart(s, gx, top + 0.3, gw, BOTTOM - top - 0.3, cats, vals, cols, fmt="0.000", vmax=0.72, gap=45,
              cat_size=12, lbl_size=12, hi=len(vals) - 1, inner=(0.47, 0.0, 0.44, 1.0), name="График: CV PR-AUC")
    return ("Моделирование я построил в три этапа, и в каждом был свой вопрос. Сначала 11 моделей из 7 семейств — "
            "от логистической регрессии до бустинга, — чтобы понять, есть ли сигнал и нужна ли нелинейность; "
            "нелинейные выиграли, лидер — LightGBM. Затем подбор гиперпараметров поднял её с 0,550 до 0,574 на "
            "кросс-валидации. Третий этап — ансамбли: голосование «3 из 5» и стекинг оказались хуже, усреднение — "
            "на уровне лучшей модели. Как независимый контроль я сделал регрессию оценки и AutoML — 411 моделей "
            "LazyPredict и H2O плюс 24 PyCaret.")


# ============================================================================= 4. Оценка
def s4(s, n):
    top = frame(s, n, "4 · ОЦЕНКА МОДЕЛИРОВАНИЯ · EVALUATION",
                "Вдвое лучше baseline, а потолок задают данные")
    gap = 0.25
    kh = 1.55
    kw = (CW - 2 * gap) / 3
    kpis = [
        ([("0.294", dict(color=ORANGE)), (" vs ", dict(font=F_BODY, size=18, color=TEXT2)),
          ("0.142", dict(color=TEXT2))], "тест PR-AUC (2013–2016) против baseline — доли провалов"),
        ([("0.737", dict(color=ORANGE))], "тест ROC-AUC"),
        ([("68%", dict(color=ORANGE)), (" провалов", dict(font=F_BODY, size=18, color=TEXT2))],
         "находит рабочий порог 0.16 (96 из 141), точность 0.254"),
    ]
    for i, (num, txt) in enumerate(kpis):
        x = ML + i * (kw + gap)
        g = group(s, f"KPI {i + 1}")
        card(g, x, top, kw, kh)
        tbox(g, x + 0.28, top + 0.12, kw - 0.5, 0.7, [num], font=F_HEAD, size=34, anchor="b")
        tbox(g, x + 0.28, top + 0.86, kw - 0.5, kh - 0.95, txt, size=14, color=TEXT2, ls=1.02)
    y = top + kh + gap
    hb = 0.55
    ch = BOTTOM - hb - gap - y
    cards = [
        ("ПОЧЕМУ PR-AUC, А НЕ ACCURACY",
         ["«Всегда не провал» даёт accuracy 86% — и не находит ни одного провала.",
          "PR-AUC смотрит на редкий класс; её baseline = доля провалов."]),
        ("ПОРОГ ПО F2",
         ["Пропустить провал дороже ложной тревоги: F2 ценит полноту вдвое выше.",
          "Порог 0.16 выбран на CV, не на тесте → 68% провалов."]),
        ("ПОЧЕМУ LIGHTGBM",
         ["Лучшая по CV; тест в выборе не участвует.",
          "411+ моделей AutoML → тест 0.29–0.32: потолок у данных.",
          "Точный SHAP и мгновенный what-if."]),
    ]
    for i, (hd, items) in enumerate(cards):
        x = ML + i * (kw + gap)
        g = group(s, f"Карточка: {hd}")
        card(g, x, y, kw, ch)
        label(g, x + 0.28, y + 0.18, kw - 0.5, hd, color=ORANGE)
        tbox(g, x + 0.28, y + 0.58, kw - 0.5, ch - 0.65,
             [{"runs": t, "sa": 5} for t in items], size=14, color=TEXT, ls=1.04)
    g = group(s, "Честный вывод")
    by = BOTTOM - hb
    card(g, ML, by, CW, hb, dark=True)
    tbox(g, ML + 0.3, by, CW - 0.6, hb,
         [[("Честно: ", dict(font=F_HEAD, color=ORANGE_D)),
           ("инструмент приоритизации, а не оракул — ложная тревога стоит лишь дешёвой проверки",
            dict(color=WHITE))]], size=15, anchor="m")
    return ("Как оценивать? Accuracy здесь обманчива: модель «всегда не провал» получает 86% и не находит ни одного "
            "провала. Поэтому главная метрика — PR-AUC: на тесте 2013–2016 у нас 0,294 при базовой линии 0,142, "
            "то есть примерно вдвое лучше, ROC-AUC 0,737. Порог я выбирал по F2, потому что пропустить провал "
            "дороже ложной тревоги: при пороге 0,16 система находит 68% провалов, точность 0,254. Больше 411 "
            "моделей AutoML упёрлись в тот же потолок 0,29–0,32 — значит, предел задают данные. Я оставил LightGBM: "
            "она лучшая по кросс-валидации и даёт быстрый SHAP и what-if — это инструмент приоритизации, а не оракул.")


# ============================================================================= 5. Объяснение и решение
SHAP = [("История студии (ср. оценка)", 0.86), ("Год релиза (тренд)", 0.78), ("Опыт студии", 0.35),
        ("Число платформ", 0.28), ("Сиквел", 0.27), ("Возраст платформы", 0.24), ("Ср. оценка издателя", 0.20)]


def s5(s, n):
    top = frame(s, n, "5 · ОБЪЯСНЕНИЕ И РЕШЕНИЕ · EXPLAINABLE AI + МОДУЛЬ РЕШЕНИЙ",
                "Почему риск высокий (SHAP) и какие меры окупаются")
    lw = 5.4
    label(s, ML, top - 0.05, lw, "SHAP · СРЕДНИЙ |SHAP| НА ТЕСТЕ", color=TEXT2, name="Подпись SHAP")
    chh = 2.55
    cats = [m for m, _ in SHAP]
    vals = [v for _, v in SHAP]
    bar_chart(s, ML, top + 0.28, lw, chh, cats, vals, [ORANGE] + [GRAY] * 6, fmt="0.00", vmax=1.0, gap=40,
              cat_size=12, lbl_size=12, hi=0, inner=(0.5, 0.0, 0.42, 1.0), name="График: SHAP")
    wy = top + 0.28 + chh + 0.15
    wh = BOTTOM - wy
    g = group(s, "What-if")
    card(g, ML, wy, lw, wh)
    label(g, ML + 0.25, wy + 0.15, lw - 0.5, "WHAT-IF · ТА ЖЕ ИГРА, ДРУГАЯ СТУДИЯ", color=ORANGE)
    rows = [("Naughty Dog", 0.06, BLUE), ("без студии", 0.16, GRAY), ("FUN Labs", 0.24, ORANGE)]
    ry = wy + 0.5
    step = (wh - 0.6) / 3
    for name, p, col in rows:
        tbox(g, ML + 0.25, ry, 1.6, step, name, size=14, color=TEXT, anchor="m")
        bw = (lw - 2.8) * p / 0.24
        rect(g, ML + 1.9, ry + step / 2 - 0.12, bw, 0.24, fill=col, radius=0.08)
        tbox(g, ML + 1.95 + bw, ry, 0.8, step, f"{int(round(p * 100))}%", font=F_HEAD, size=14, color=col,
             anchor="m")
        ry += step
    # правая часть
    rx = ML + lw + 0.35
    rw = SW - ML - rx
    g = group(s, "Формула выгоды")
    fh = 1.0
    card(g, rx, top, rw, fh, dark=True)
    tbox(g, rx + 0.3, top + 0.08, rw - 0.6, fh - 0.16,
         [[("выгода = (p до − p после) × выручка под риском", dict(font=F_HEAD, color=WHITE, size=15))],
          [("в план — до 3 мер, у которых выгода больше стоимости", dict(color=TEXT2_D))]],
         size=14, anchor="m", ls=1.05)
    ty = top + fh + 0.2
    hdr = dict(font=F_HEAD, size=13, color=WHITE)
    rows = [["Мера", "Эффект", "Цена", "Решает"],
            ["Расширить контент", "what-if", nb("180 k$"), "менеджер"],
            ["Мультиплеер / платформа", "what-if", nb("120–250 k$"), "менеджер"],
            ["Перенос релиза 3 мес.", "−25%", nb("300 k$"), "менеджер"],
            ["Расширенное QA", "−15%", nb("60 k$"), "менеджер"],
            ["Плейтест / превью", "−10% / −5%", nb("25 / 15 k$"), "сразу, авто"]]
    widths = [2.6, 1.3, 1.25, rw - 5.15]
    rh = 0.4
    tail = 0.5
    rh = min(0.48, (BOTTOM - ty - tail - 0.1 - 0.42) / 5)
    heights = [0.42] + [rh] * 5
    styles = [hdr] + [dict(size=13, color=TEXT)] * 4 + [dict(size=13, color=BLUE, font=F_HEAD)]
    fills = ["172033", CARD, ROW_ALT, CARD, ROW_ALT, HL_BLUE]
    table(s, rx, ty, widths, heights, rows, fills=fills, styles=styles, aligns=["l", "l", "r", "l"],
          name="Каталог мер", mx=0.12)
    tbox(s, rx, ty + sum(heights) + 0.1, rw, tail,
         [[("Порог согласования ", dict(color=TEXT2)), (nb("50 k$"), dict(font=F_HEAD, color=ORANGE)),
           (": дороже — письмо менеджеру, дешевле — запуск сразу", dict(color=TEXT2))]],
         size=13, ls=1.02, name="Порог согласования")
    return ("Прогноз сам по себе бизнесу мало что даёт — нужно понять, почему риск высокий. Для этого SHAP: "
            "главный фактор — история студии, за ним год релиза и опыт студии, возраст платформы — 0,24. Это видно "
            "вживую: та же игра с Naughty Dog получает риск 6%, без студии — 16%, со слабой студией FUN Labs — 24%. "
            "Дальше модуль решений: каждая мера оценивается в деньгах, выгода — это снижение вероятности провала, "
            "умноженное на выручку под риском. В план попадают до трёх окупающихся мер, а всё дороже 50 тысяч "
            "долларов идёт на согласование менеджеру.")


# ============================================================================= 6. Внедрение
def s6(s, n):
    top = frame(s, n, "6 · ВНЕДРЕНИЕ · DEPLOYMENT",
                "End-to-end: от новой игры до задачи команде")
    steps = [("Данные", "SQLite · RPA ежедневно"), ("ML", "LightGBM · порог 0.16"), ("Прогноз", "риск провала"),
             ("SHAP", "причины риска"), ("AI-агент", "7 tools · RAG · локальная LLM"),
             ("n8n", "Approve / Reject · Google Sheets"), ("Действие", "задача команде")]
    k = len(steps)
    ag = 0.26
    bw = (CW - (k - 1) * ag) / k
    bh = 1.05
    y = top
    g = group(s, "Схема end-to-end")
    for i, (hd, sub) in enumerate(steps):
        x = ML + i * (bw + ag)
        if hd == "AI-агент":
            _flow(g, x, y, bw, bh, hd, sub, fill=HL_ORANGE, line=HL_ORANGE, hcol=ORANGE)
        elif hd == "Действие":
            _flow(g, x, y, bw, bh, hd, sub, fill="172033", line="172033", hcol=WHITE, scol=TEXT2_D)
        elif hd == "n8n":
            _flow(g, x, y, bw, bh, hd, sub, fill=HL_BLUE, line=HL_BLUE, hcol=BLUE)
        else:
            _flow(g, x, y, bw, bh, hd, sub)
        if i < k - 1:
            arrow(g, x + bw + 0.03, y + bh / 2, x + bw + ag - 0.03, y + bh / 2, GRAY, 1.5)
    # скриншот
    py = y + bh + 0.28
    ih = BOTTOM - py
    iw = ih * 1440 / 1700
    picture(s, IMG / "3_prediction.png", ML, py, h=ih, name="Скриншот: прогноз")
    # карточки справа
    cx = ML + iw + 0.3
    cwid = SW - ML - cx
    items = [
        ("ВЕБ-ПРИЛОЖЕНИЕ", "Streamlit RU / RO / EN + FastAPI: прогноз новой игры, SHAP, меры в деньгах, what-if"),
        ("ЧЕЛОВЕК В КОНТУРЕ · n8n",
         "> " + nb("50 k$") + " → письмо менеджеру Approve / Reject; дешевле — сразу; журнал в Google Sheets"),
        ("RPA · 08:00", "CSV новых игр → проверка строк → БД → прогноз → письмо о рискованных"),
        ("MLOPS", "Docker Compose · MLflow (102 запуска) · мониторинг дрейфа (PSI) · 16 тестов + GitHub Actions"),
    ]
    gap = 0.16
    ch = (ih - gap * (len(items) - 1)) / len(items)
    for i, (hd, txt) in enumerate(items):
        yy = py + i * (ch + gap)
        g = group(s, f"Карточка: {hd}")
        card(g, cx, yy, cwid, ch)
        label(g, cx + 0.25, yy + 0.1, cwid - 0.5, hd, color=ORANGE)
        tbox(g, cx + 0.25, yy + 0.42, cwid - 0.5, ch - 0.48, txt, size=13, color=TEXT, ls=1.02)
    return ("Теперь как это устроено как система. Данные лежат в SQLite и каждый день в 8 утра пополняются через RPA; "
            "модель считает риск, SHAP объясняет причины. Дальше AI-агент — локальная LLM с семью инструментами и "
            "базой знаний — собирает план мер, а все цифры берёт из инструментов. n8n записывает план в Google "
            "Sheets, дешёвые меры запускает сразу, а по дорогим отправляет менеджеру письмо с кнопками Approve и "
            "Reject. Пользователь работает в веб-приложении на трёх языках, всё запускается в Docker, эксперименты — "
            "в MLflow, дрейф данных отслеживается, код покрыт тестами.")


# ============================================================================= 7. Итог
def s7(s, n):
    top = frame(s, n, "7 · ИТОГ ДЛЯ БИЗНЕСА И ВЫВОДЫ",
                "Прогноз → объяснение → решение → действие")
    lw = 5.2
    g = group(s, "Что получает бизнес")
    bh = 3.05
    card(g, ML, top, lw, bh, dark=True)
    label(g, ML + 0.3, top + 0.2, lw - 0.6, "ЧТО ПОЛУЧАЕТ БИЗНЕС", color=ORANGE_D)
    tbox(g, ML + 0.3, top + 0.6, lw - 0.6, bh - 0.7,
         [{"runs": [("Список рискованных игр до релиза: ", dict(font=F_HEAD, color=WHITE)),
                    ("68% провалов, вдвое лучше baseline", dict(color=TEXT2_D))], "sa": 6},
          {"runs": [("Причины по каждой игре ", dict(font=F_HEAD, color=WHITE)),
                    ("(SHAP) и what-if", dict(color=TEXT2_D))], "sa": 6},
          {"runs": [("План мер в деньгах: ", dict(font=F_HEAD, color=WHITE)),
                    ("только окупающиеся, дорогие — с согласия менеджера", dict(color=TEXT2_D))], "sa": 6},
          {"runs": [("Автоматизация: ", dict(font=F_HEAD, color=WHITE)),
                    ("новые игры и прогнозы приходят сами каждый день", dict(color=TEXT2_D))]}],
         size=14, ls=1.05)
    ly = top + bh + 0.2
    tbox(s, ML, ly, lw, 0.95,
         [[("Ограничения: ", dict(font=F_HEAD, color=TEXT)),
           ("данные до 2016, нет месяца релиза, эффекты процессных мер — допущения. ", dict(color=TEXT2)),
           ("Развитие: ", dict(font=F_HEAD, color=TEXT)),
           ("свежие данные через RPA, переобучение по дрейфу.", dict(color=TEXT2))]],
         size=13, ls=1.05, name="Ограничения")
    tbox(s, ML, BOTTOM - 0.62, lw, 0.62, "Спасибо! Вопросы?", font=F_HEAD, size=30, color=ORANGE, anchor="b",
         name="Спасибо")
    # таблица требований
    rx = ML + lw + 0.35
    rw = SW - ML - rx
    rows = [["Требование курса", "Реализация", "✓"],
            ["DB / API", "SQLite, FastAPI (13 методов)"],
            ["EDA + preprocessing", "23 проверки, 32 признака без утечки"],
            ["≥ 2 модели + оценка", "11 моделей, ансамбли, AutoML"],
            ["Прогноз на новых данных", "форма «Новая игра», RPA-файл 2017"],
            ["Веб-приложение", "Streamlit RU / RO / EN"],
            ["SHAP", "глобально и для каждой игры"],
            ["AI-агент ≥ 2 tools", "7 tools, RAG, локальная LLM"],
            ["RPA / n8n + HITL", "Approve / Reject, RPA ежедневно"],
            ["Бонус", "MLflow, Docker, мониторинг дрейфа"]]
    rows = [rows[0]] + [r + ["✓"] for r in rows[1:]]
    widths = [2.55, rw - 2.55 - 0.45, 0.45]
    hh = 0.42
    rh = (BOTTOM - top - hh) / (len(rows) - 1)
    heights = [hh] + [rh] * (len(rows) - 1)
    styles = [dict(font=F_HEAD, size=13, color=WHITE)] + [dict(size=13, color=TEXT)] * (len(rows) - 1)
    fills = ["172033"] + [CARD if i % 2 == 0 else ROW_ALT for i in range(len(rows) - 1)]
    gf = table(s, rx, top, widths, heights, rows, fills=fills, styles=styles, aligns=["l", "l", "c"],
               name="Требования курса", mx=0.12)
    tbl = gf.table
    for i in range(1, len(rows)):
        c0 = tbl.cell(i, 0).text_frame.paragraphs[0].runs[0].font
        c0.name = F_HEAD
        f = tbl.cell(i, 2).text_frame.paragraphs[0].runs[0].font
        f.name = F_HEAD
        f.color.rgb = B.RGBColor.from_string(ORANGE)
    return ("Итог для бизнеса: издатель ещё до релиза получает список рискованных игр — система находит 68% провалов "
            "и вдвое лучше базовой линии. По каждой игре видны причины и what-if, а план мер посчитан в деньгах, "
            "причём дорогие меры утверждает человек. Новые игры и прогнозы приходят автоматически каждый день. Справа "
            "— соответствие требованиям курса: база и API, EDA, несколько моделей, SHAP, агент, n8n с человеком в "
            "контуре и бонусные MLflow, Docker и мониторинг. Ограничения я честно назвал — данные до 2016 года и "
            "допущения по мерам. Спасибо, готов ответить на вопросы!")


SLIDES = [s1, s2, s3, s4, s5, s6, s7]


def main():
    prs = Presentation()
    old_w = prs.slide_width
    prs.slide_width, prs.slide_height = Emu(12192000), Emu(6858000)
    setup_theme(prs)
    scale_masters(prs, 12192000 / old_w)
    layout = prs.slide_layouts[5]
    for i, fn in enumerate(SLIDES, 1):
        B.CUR["slide"] = i
        s = prs.slides.add_slide(layout)
        s.notes_slide.notes_text_frame.text = fn(s, i)
    core_props(prs)
    prs.core_properties.title = "Negative Review Guard — защита (7 слайдов)"
    prs.save(OUT)
    print(f"Сохранено: {OUT} — слайдов: {len(prs.slides)}")
    if B.WARN:
        print("Предупреждения о вместимости текста:")
        for w in B.WARN:
            print("  -", w)
    else:
        print("Проверка вместимости текста: без замечаний")


if __name__ == "__main__":
    main()
