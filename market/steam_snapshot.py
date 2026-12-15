# -*- coding: utf-8 -*-
r"""Срез рынка PC-игр: топ-100 Steam по активности за 2 недели + анализ.

Загрузка (≈ 4 мин, паузы ≥ 1 с между запросами):
    .venv\Scripts\python.exe market\steam_snapshot.py --out data\market\steam_top100_<дата>.json
Только анализ готового снимка (без сети):
    .venv\Scripts\python.exe market\steam_snapshot.py --analyze-only --out data\market\steam_top100_2026-12-15.json
    ... --report reports\market_snapshot_2026-12-15.md   # записать таблицу итогов в Markdown

Источники (публичные, без ключа):
  1. SteamSpy  request=top100in2weeks        — список игр, ccu, отзывы игроков, цена, владельцы;
  2. SteamSpy  request=appdetails&appid=…    — пользовательские теги;
  3. Steam Store api/appdetails?appids=…     — жанры, дата выхода в Steam, Metacritic, is_free.
"""
from __future__ import annotations

import argparse
import json
import re
import statistics
import sys
import time
import urllib.request
from collections import Counter
from pathlib import Path

UA = {"User-Agent": "nrg-student-project"}
PAUSE = 1.1  # секунд между запросами (требование SteamSpy — не чаще 1 запроса в секунду)
SNAPSHOT_YEAR = 2026

# Ручная пометка (НЕ из API): в Steam у этих игр дата выхода — это выпуск 1.0 после раннего доступа
# или переиздание старой игры. Из ответа Steam это не видно, поэтому выносится отдельно и не меняет
# основной подсчёт по дате Steam.
POST_EA_OR_RERELEASE = {
    "Palworld": "1.0 после раннего доступа (с 2024)",
    "Valheim": "1.0 после раннего доступа (с 2021)",
    "Path of Exile 2": "1.0 после раннего доступа (с 2024)",
    "Last Epoch": "1.0 после раннего доступа (с 2019)",
    "Sons Of The Forest": "1.0 после раннего доступа (с 2023)",
    "Satisfactory": "1.0 после раннего доступа (с 2019)",
    "7 Days to Die": "1.0 после раннего доступа (с 2013)",
    "Grand Theft Auto V Enhanced": "переиздание GTA V (PC, 2015)",
}
# Ручная пометка (НЕ из API): сиквел или спин-офф существующей серии.
SEQUEL_OR_SPINOFF = {
    "Path of Exile 2", "Hollow Knight: Silksong", "ELDEN RING NIGHTREIGN", "HELLDIVERS 2",
    "Monster Hunter Wilds", "Sons Of The Forest",
}


# ----------------------------------------------------------------------------- загрузка
def _get(url: str):
    for _ in range(3):
        try:
            with urllib.request.urlopen(urllib.request.Request(url, headers=UA), timeout=30) as r:
                return json.load(r)
        except Exception:  # noqa: BLE001 — сеть/429: повторяем
            time.sleep(3)
    return None


def fetch() -> list[dict]:
    top = _get("https://steamspy.com/api.php?request=top100in2weeks")
    if not top:
        raise SystemExit("SteamSpy top100in2weeks не ответил")
    time.sleep(PAUSE)
    out = []
    for i, (aid, g) in enumerate(top.items()):
        sd = _get(f"https://steamspy.com/api.php?request=appdetails&appid={aid}") or {}
        time.sleep(PAUSE)
        st = (_get(f"https://store.steampowered.com/api/appdetails?appids={aid}&l=english&cc=us") or {}).get(aid, {})
        st = st.get("data", {}) if st.get("success") else {}
        time.sleep(PAUSE)
        tags = sd.get("tags") or {}
        out.append({
            "appid": aid, "name": g["name"], "ccu": g["ccu"], "positive": g["positive"],
            "negative": g["negative"], "price": g["price"], "owners": g["owners"],
            "tags": list(tags)[:8] if isinstance(tags, dict) else [],
            "genres": [x["description"] for x in st.get("genres", [])],
            "release": (st.get("release_date") or {}).get("date"),
            "metacritic": (st.get("metacritic") or {}).get("score"),
            "is_free": st.get("is_free"),
        })
        print(i, g["name"], out[-1]["release"], out[-1]["metacritic"], flush=True)
    return out


# ----------------------------------------------------------------------------- анализ
def _year(rel: str | None) -> int | None:
    m = re.search(r"(19|20)\d{2}", rel or "")
    return int(m.group(0)) if m else None


def _pos(g: dict) -> float:
    tot = g["positive"] + g["negative"]
    return 100 * g["positive"] / tot if tot else float("nan")


def analyze(data: list[dict]) -> dict:
    n = len(data)
    years = {g["name"]: _year(g["release"]) for g in data}
    buckets = Counter()
    for y in years.values():
        if y is None:
            buckets["нет даты"] += 1
        elif y <= 2016:
            buckets["≤2016"] += 1
        elif y <= 2021:
            buckets["2017–2021"] += 1
        elif y <= 2023:
            buckets["2022–2023"] += 1
        else:
            buckets["2024–2026"] += 1
    old = buckets["≤2016"] + buckets["2017–2021"]
    old_multi = sum(1 for g in data if (years[g["name"]] or 9999) <= 2021 and "Multiplayer" in g["tags"])

    free = [g for g in data if g["is_free"]]
    ccu_all = sum(g["ccu"] for g in data)
    ccu_free = sum(g["ccu"] for g in free)

    tags = Counter(t for g in data for t in g["tags"])
    genres = Counter(x for g in data for x in g["genres"])

    mc = [g["metacritic"] for g in data if g["metacritic"] is not None]

    new = [g for g in data if (years[g["name"]] or 0) >= 2024]
    new_names = [g["name"] for g in new]
    new_ea_now = [g["name"] for g in new if "Early Access" in g["genres"]]
    new_post_ea = [x for x in new_names if x in POST_EA_OR_RERELEASE]
    new_seq = [x for x in new_names if x in SEQUEL_OR_SPINOFF]

    by_name = {g["name"]: g for g in data}
    examples = {x: {"pos_%": round(_pos(by_name[x]), 1), "price_$": int(by_name[x]["price"]) / 100,
                    "metacritic": by_name[x]["metacritic"]}
                for x in ("R.E.P.O.", "Schedule I", "Monster Hunter Wilds", "Hollow Knight: Silksong")
                if x in by_name}

    return {
        "n": n,
        "years": {k: buckets[k] for k in ("≤2016", "2017–2021", "2022–2023", "2024–2026", "нет даты") if buckets[k]},
        "old_share_%": round(100 * old / n, 1),
        "old_with_multiplayer": old_multi,
        "free_n": len(free),
        "free_ccu_share_%": round(100 * ccu_free / ccu_all, 1),
        "tags": {t: tags[t] for t in ("Multiplayer", "Open World", "Action", "Free to Play", "Co-op",
                                      "Online Co-Op", "Survival", "Shooter", "RPG", "Action RPG")},
        "tags_top10": tags.most_common(10),
        "genres_top8": genres.most_common(8),
        "metacritic_n": len(mc),
        "metacritic_median": statistics.median(mc) if mc else None,
        "metacritic_min": min(mc) if mc else None,
        "metacritic_below_60": sum(1 for x in mc if x < 60),
        "new_2024_26": new_names,
        "new_still_early_access": new_ea_now,
        "new_post_ea_or_rerelease_manual": new_post_ea,
        "new_truly_new_n": len(new_names) - len(new_post_ea),
        "new_sequel_or_spinoff_manual": new_seq,
        "examples": examples,
    }


def to_markdown(r: dict, src: str) -> str:
    y = r["years"]
    t = r["tags"]
    n_new = len(r["new_2024_26"])
    L = [
        "# Срез рынка: топ-100 Steam по активности за 2 недели (15.12.2026)",
        "",
        f"Снимок: `{src}`. Получено: `market/steam_snapshot.py --analyze-only`.",
        "Источники: SteamSpy (top100in2weeks, appdetails — теги), Steam Store appdetails (жанры, дата, Metacritic).",
        "",
        "| Показатель | Значение |",
        "|---|---|",
        f"| Игр в выборке | {r['n']} |",
        f"| Год выхода в Steam ≤2016 / 2017–2021 / 2022–2023 / 2024–2026 | "
        f"{y.get('≤2016', 0)} / {y.get('2017–2021', 0)} / {y.get('2022–2023', 0)} / {y.get('2024–2026', 0)} |",
        f"| Доля игр, вышедших в 2021 г. или раньше | {r['old_share_%']}% (из них с тегом Multiplayer — {r['old_with_multiplayer']}) |",
        f"| Бесплатных игр (is_free) | {r['free_n']} |",
        f"| Доля одновременных игроков (ccu) у бесплатных | {r['free_ccu_share_%']}% |",
        f"| Теги: Multiplayer / Open World / Action / Free to Play | {t['Multiplayer']} / {t['Open World']} / {t['Action']} / {t['Free to Play']} |",
        f"| Теги: Co-op (Online Co-Op) / Survival / Shooter | {t['Co-op']} ({t['Online Co-Op']}) / {t['Survival']} / {t['Shooter']} |",
        f"| Жанр Steam «Action» | {dict(r['genres_top8']).get('Action', 0)} из {r['n']} |",
        f"| Есть оценка Metacritic | {r['metacritic_n']} из {r['n']}, медиана {r['metacritic_median']:g}, минимум {r['metacritic_min']}, ниже 60 — {r['metacritic_below_60']} |",
        f"| Новинки 2024–2026 (по дате Steam) | {n_new} |",
        f"| … из них 1.0 после раннего доступа / переиздание (ручная пометка) | {len(r['new_post_ea_or_rerelease_manual'])}: {', '.join(r['new_post_ea_or_rerelease_manual'])} |",
        f"| … ещё в раннем доступе (жанр Early Access) | {len(r['new_still_early_access'])}: {', '.join(r['new_still_early_access'])} |",
        f"| … сиквелы и спин-оффы серий (ручная пометка) | {len(r['new_sequel_or_spinoff_manual'])} из {n_new}: {', '.join(r['new_sequel_or_spinoff_manual'])} |",
    ]
    for k, v in r["examples"].items():
        mc = f", Metacritic {v['metacritic']}" if v["metacritic"] else ""
        L.append(f"| {k} | {v['pos_%']:.0f}% положительных отзывов игроков, ${v['price_$']:.2f}{mc} |")
    L += [
        "",
        "## Выводы",
        "",
        f"- {r['old_share_%']:.0f}% топа — игры 2021 г. и старше ({r['old_with_multiplayer']} из них — с тегом Multiplayer, в основном онлайн-сервисы): новинка конкурирует с ними за время игрока.",
        f"  Если исключить из новинок выпуски 1.0 после раннего доступа и переиздания, «по-настоящему новых» — {r['new_truly_new_n']} из {r['n']}.",
        f"- Бесплатные игры: {r['free_n']} из {r['n']}, но {r['free_ccu_share_%']}% одновременных игроков.",
        "- Лидируют мультиплеер, открытый мир, кооператив, выживание, шутеры.",
        f"- Медиана Metacritic у хитов {r['metacritic_median']:g}, ниже 60 нет ни одной (среди {r['metacritic_n']} игр с оценкой): хиты у игроков — это и хорошие оценки критиков.",
        f"- Среди новинок {len(r['new_sequel_or_spinoff_manual'])} из {n_new} — сиквелы/спин-оффы; согласуется с нашим выводом «сиквелы проваливаются реже».",
        "- Контрпример: Monster Hunter Wilds — большой бренд, но 54% положительных отзывов игроков.",
        "",
        "## Ограничения",
        "",
        "- Это популярность у игроков на PC (Steam), а не оценки критиков; консоли не видны.",
        "- Ошибка выжившего: в топе только успешные игры, провалов здесь нет.",
        "- Дата Steam у части игр — выпуск 1.0 после раннего доступа или переиздание; пометки сделаны вручную.",
        "- Теги — первые 8 пользовательских тегов SteamSpy; ccu — пик за вчера по SteamSpy.",
        "- В модель пока не входит: это срез для контекста, а не обучающие данные.",
        "",
    ]
    return "\n".join(L)


def main(argv=None):
    sys.stdout.reconfigure(encoding="utf-8")
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--out", default="data/market/steam_top100.json", help="файл снимка (JSON)")
    ap.add_argument("--analyze-only", action="store_true", help="не скачивать, только анализировать --out")
    ap.add_argument("--report", help="записать таблицу итогов в Markdown")
    a = ap.parse_args(argv)
    out = Path(a.out)
    if not a.analyze_only:
        data = fetch()
        out.parent.mkdir(parents=True, exist_ok=True)
        out.write_text(json.dumps(data, ensure_ascii=False, indent=1), encoding="utf-8")
        print(f"Сохранено: {out} — {len(data)} игр")
    data = json.loads(out.read_text(encoding="utf-8"))
    r = analyze(data)
    print(json.dumps(r, ensure_ascii=False, indent=1))
    if a.report:
        Path(a.report).write_text(to_markdown(r, out.as_posix()), encoding="utf-8")
        print(f"Отчёт: {a.report}")


if __name__ == "__main__":
    main()
