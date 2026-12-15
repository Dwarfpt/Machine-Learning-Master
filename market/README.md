# market — срез рынка PC-игр (Steam)

Контекст к модели: что популярно у игроков сейчас. **В обучение модели не входит.**

## Что делает

`steam_snapshot.py` скачивает топ-100 Steam по активности за 2 недели и считает итоги:
год выхода, доля free-to-play в онлайне, теги, Metacritic, новинки 2024–2026.

```powershell
# скачать новый снимок (~4 мин) и сразу проанализировать
.venv\Scripts\python.exe market\steam_snapshot.py --out data\market\steam_top100_<дата>.json
# только анализ готового снимка + Markdown-таблица
.venv\Scripts\python.exe market\steam_snapshot.py --analyze-only --out data\market\steam_top100_2026-12-15.json --report reports\market_snapshot_2026-12-15.md
```

Снимок от 15.12.2026: `data/market/steam_top100_2026-12-15.json`, итоги: `reports/market_snapshot_2026-12-15.md`.

## Откуда данные

| Источник | Что берём |
|---|---|
| SteamSpy `api.php?request=top100in2weeks` | список 100 игр, ccu, положительные/отрицательные отзывы игроков, цена, владельцы |
| SteamSpy `api.php?request=appdetails&appid=…` | пользовательские теги (первые 8) |
| Steam Store `store.steampowered.com/api/appdetails?appids=…` | жанры, дата выхода в Steam, Metacritic, `is_free` |

Без ключей. Паузы ≥ 1 с между запросами, User-Agent `nrg-student-project`.

## Ограничения

- Только Steam / PC; консоли не видны. Это популярность у игроков, а не оценки критиков.
- Ошибка выжившего: в топе только успешные игры, провалов нет.
- Дата Steam у части игр — выпуск 1.0 после раннего доступа (Valheim, Palworld, Path of Exile 2 и др.)
  или переиздание (GTA V Enhanced). API этого не показывает: такие игры и сиквелы помечены вручную
  в `POST_EA_OR_RERELEASE` и `SEQUEL_OR_SPINOFF` и считаются отдельной строкой.
- Цена — текущая (может быть со скидкой); ccu — пик за вчера по данным SteamSpy.
- Как подключить к модели: запуск по расписанию в n8n → признаки хайпа и интереса к жанру → переобучение.
