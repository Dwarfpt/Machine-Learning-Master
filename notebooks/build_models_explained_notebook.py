"""Builds and executes notebooks/03_How_models_learn.ipynb in the main project environment (.venv, Python 3.13):
    .venv\\Scripts\\python notebooks\\build_models_explained_notebook.py
Explains in simple Russian (for the Master's thesis defense) how 5 model families learn on our dataset."""
from pathlib import Path

import nbformat as nbf
from nbclient import NotebookClient

cells = [
    ("md", r"""# Как учатся модели машинного обучения (на примере Negative Review Guard)
Этот ноутбук простым языком показывает **внутреннюю механику пяти семейств моделей** на наших реальных данных об играх (`nrg.train.load_dataset` и `nrg.features.make_preprocessor`):
1. **Логистическая регрессия** — веса признаков и перевод суммы в вероятность через сигмоиду.
2. **Дерево решений (глубины 3)** — цепочка понятных правил «если… то…».
3. **Метод ближайших соседей (KNN)** — поиск 5 самых похожих игр прошлого для конкретной новой игры.
4. **Случайный лес vs Градиентный бустинг** — как объединение 10, 50, 100 и 300 деревьев повышает качество (PR-AUC).
5. **Линейная регрессия на оценку `score` (0–100)** — сколько баллов прибавляет или отнимает каждый признак и почему регрессия «сжимает» прогнозы к среднему.
6. **Итог для защиты:** классификация против регрессии и почему рабочей моделью выбран градиентный бустинг."""),
    ("code", """import os, sys, warnings
sys.path.insert(0, os.path.abspath('..'))
warnings.filterwarnings('ignore')

import numpy as np
import pandas as pd
import matplotlib.pyplot as plt
from sklearn.metrics import average_precision_score, mean_absolute_error, r2_score, recall_score, roc_auc_score
from nrg.train import load_dataset
from nrg.features import make_preprocessor

games, X, y, train_mask = load_dataset()
score = games['metrics_review_score'].astype(float).values

X_tr, X_te = X[train_mask], X[~train_mask]
y_tr, y_te = y[train_mask], y[~train_mask]
s_tr, s_te = score[train_mask], score[~train_mask]
games_tr = games[train_mask].reset_index(drop=True)
games_te = games[~train_mask].reset_index(drop=True)

pre = make_preprocessor()
X_tr_t = pre.fit_transform(X_tr)
X_te_t = pre.transform(X_te)
feat_names = [n.split('__', 1)[-1] for n in pre.get_feature_names_out()]

print(f'Обучение (до 2012): {len(X_tr)} игр, доля провалов (<60): {y_tr.mean():.1%}')
print(f'Тест (2013–2016):   {len(X_te)} игр, доля провалов (<60): {y_te.mean():.1%}')
print(f'Исходных признаков: {X.shape[1]} -> после кодирования категорий: {len(feat_names)}')"""),

    # --- SECTION 1: LOGISTIC REGRESSION ---
    ("md", r"""## 1. Логистическая регрессия: топ-15 весов и расчёт вероятности
Логистическая регрессия — самая прозрачная модель: каждому признаку $x_i$ она подбирает **вес** $w_i$ (положительный вес повышает риск провала, отрицательный — защищает от провала). Сначала считается взвешенная сумма $z = b + \sum w_i x_i$ (логит), где $b$ — базовый сдвиг. Затем функция **сигмоиды** $\sigma(z) = \frac{1}{1 + e^{-z}}$ плавно переводит любое число $z$ в вероятность провала от 0 до 1 (при $z = 0$ вероятность равна ровно $0.5$)."""),
    ("code", """from sklearn.linear_model import LogisticRegression

lr = LogisticRegression(C=0.1, class_weight='balanced', max_iter=3000, random_state=42)
lr.fit(X_tr_t, y_tr)
proba_lr = lr.predict_proba(X_te_t)[:, 1]
print(f'Логистическая регрессия -> Test PR-AUC: {average_precision_score(y_te, proba_lr):.3f}, ROC-AUC: {roc_auc_score(y_te, proba_lr):.3f}')

weights_df = pd.DataFrame({'Признак': feat_names, 'Вес (w)': lr.coef_[0]})
weights_df['|w|'] = weights_df['Вес (w)'].abs()
top15_lr = weights_df.sort_values('|w|', ascending=False).head(15).copy()
top15_lr['Влияние на риск провала'] = np.where(top15_lr['Вес (w)'] > 0, '↑ Повышает риск (<60)', '↓ Снижает риск')

fig, ax = plt.subplots(figsize=(9, 4.5))
plot_df = top15_lr.iloc[::-1]
colors = ['#d03b3b' if w > 0 else '#2a78d6' for w in plot_df['Вес (w)']]
ax.barh(plot_df['Признак'], plot_df['Вес (w)'], color=colors)
ax.axvline(0, color='black', lw=0.8)
ax.set_title('Логистическая регрессия: топ-15 весов признаков (красный = риск выше, синий = риск ниже)')
ax.set_xlabel('Вес признака в логите z')
plt.tight_layout()

# Покажем на одной тестовой игре, как сумма z превращается в вероятность через сигмоиду
sample_idx = 0
z_val = float(lr.intercept_[0] + np.dot(X_te_t[sample_idx], lr.coef_[0]))
sig_p = 1.0 / (1.0 + np.exp(-z_val))
print(f"Пример игры '{games_te.loc[sample_idx, 'title']}': сумма z = {z_val:.3f} -> сигмоида 1/(1+e^-z) = {sig_p:.4f} (predict_proba = {proba_lr[sample_idx]:.4f})")
top15_lr[['Признак', 'Вес (w)', 'Влияние на риск провала']].round(3).reset_index(drop=True)"""),
    ("md", r"""**Вывод по логистической регрессии:** Модель сложила в одну сумму все признаки, и по весам видно, что она выучила. Риск сильнее всего **повышают** игры для старой PlayStation (+0.82), отдельные издатели с плохой историей (Global Star, Zoo Digital, Tecmo Koei, 505 Games) и жанр Action (+0.44). Риск **снижают** высокая средняя оценка прошлых игр студии (−0.63), сиквел (−0.52), издатели Nintendo и Sony (−0.64, −0.52), жанры Strategy и Simulation. Ограничение: формула линейная и не видит сочетаний признаков, поэтому PR-AUC на тесте 0.30 — ниже ансамблей деревьев."""),

    # --- SECTION 2: DECISION TREE DEPTH 3 ---
    ("md", r"""## 2. Дерево решений глубины 3: правила «если… то…»
Дерево решений работает как врач-диагност или блок-схема: оно последовательно задаёт вопросы вида «признак $\le$ порога?» и делит игры на всё более однородные группы. На каждом разбиении выбирается тот признак и порог, который сильнее всего уменьшает перемешанность классов (примесь Джини). При глубине 3 у дерева всего $2^3 = 8$ конечных листьев — все его правила можно прочитать глазами."""),
    ("code", """from sklearn.tree import DecisionTreeClassifier, export_text, plot_tree

tree = DecisionTreeClassifier(max_depth=3, min_samples_leaf=30, class_weight='balanced', random_state=42)
tree.fit(X_tr_t, y_tr)
proba_tree = tree.predict_proba(X_te_t)[:, 1]
print(f'Дерево решений (глубина 3) -> Test PR-AUC: {average_precision_score(y_te, proba_tree):.3f}, ROC-AUC: {roc_auc_score(y_te, proba_tree):.3f}\\n')
print('Текстовые правила дерева (sklearn.tree.export_text):')
print(export_text(tree, feature_names=feat_names, max_depth=3))

fig, ax = plt.subplots(figsize=(18, 7))
plot_tree(tree, feature_names=feat_names, class_names=['Норма (>=60)', 'Провал (<60)'],
          filled=True, rounded=True, proportion=True, fontsize=8, ax=ax)
ax.set_title('Дерево решений глубины 3 (синие узлы — перевес провалов, оранжевые — перевес успешных игр)')
plt.tight_layout()"""),
    ("md", r"""**Вывод по дереву решений:** Корневой вопрос дерева — **история студии-разработчика** (`dev_prior_mean_score`): у студий с низкой средней оценкой прошлых игр дерево сразу уходит в ветку «провал», у сильных студий — в «не провал»; дальше уточняет опытом студии, оценкой издателя и годом. Это совпадает с SHAP лучшей модели, где история студии — фактор №1. Минус: у дерева глубины 3 всего 8 «ступенек» вероятности, поэтому ранжирование грубое (PR-AUC 0.26), а глубокое дерево заучило бы обучающие данные."""),

    # --- SECTION 3: KNN ---
    ("md", r"""## 3. Метод ближайших соседей (KNN): 5 самых похожих игр прошлого
Метод $k$ ближайших соседей (`KNeighborsClassifier`) вообще не выводит формул и не строит деревьев — он запоминает все игры обучающей выборки. Когда нужно оценить новую игру из теста, алгоритм измеряет расстояние до всех игр прошлого в масштабированном пространстве признаков и находит $k=5$ самых близких «двойников». Итоговая оценка риска — это доля провалов среди найденных соседей (с учётом их близости)."""),
    ("code", """from sklearn.neighbors import KNeighborsClassifier

knn = KNeighborsClassifier(n_neighbors=5, weights='distance')
knn.fit(X_tr_t, y_tr)
proba_knn = knn.predict_proba(X_te_t)[:, 1]

# Выберем показательную игру из тестовой выборки (2013–2016), получившую низкую оценку критиков
flop_indices = np.where(y_te == 1)[0]
target_idx = int(flop_indices[0])
target_game = games_te.iloc[target_idx]

dists, neigh_idx = knn.kneighbors(X_te_t[[target_idx]], n_neighbors=5)
neigh_games = games_tr.iloc[neigh_idx[0]].copy()

print(f"Проверяемая игра из теста: '{target_game['title']}' ({target_game['release_console']}, {int(target_game['release_year'])})")
print(f"  Жанры: {target_game['metadata_genres']} | Издатель: {target_game['metadata_publishers']}")
print(f"  Реальная оценка критиков: {target_game['metrics_review_score']:.0f} (провал={int(y_te[target_idx])}) | Прогноз KNN P(провал) = {proba_knn[target_idx]:.2f}")
print(f"  Качество KNN(k=5) на всём тесте -> PR-AUC: {average_precision_score(y_te, proba_knn):.3f}")

neighbors_table = pd.DataFrame({
    'Сосед №': range(1, 6),
    'Игра из обучающей выборки': neigh_games['title'].values,
    'Платформа': neigh_games['release_console'].values,
    'Год': neigh_games['release_year'].astype(int).values,
    'Жанры': neigh_games['metadata_genres'].values,
    'Издатель': neigh_games['metadata_publishers'].values,
    'Расстояние': np.round(dists[0], 3),
    'Реальная оценка (0-100)': neigh_games['metrics_review_score'].astype(float).values,
    'Провал (<60)': (neigh_games['metrics_review_score'].values < 60).astype(int),
})
neighbors_table"""),
    ("md", r"""**Вывод по KNN:** KNN не строит формулу — он ищет 5 самых похожих игр из прошлого и смотрит на их оценки. Для Aliens: Colonial Marines (PC, реальная оценка 45) соседями стали шутеры 2010–2011 годов, и у 4 из 5 оценка выше 60 — поэтому KNN дал низкий риск (0.19) и **пропустил** этот провал. Так и работает метод: похожесть по признакам не гарантирует похожий исход. Как классификатор KNN уступает ансамблям (PR-AUC 0.28), но идея «показать похожие игры» полезна для объяснения — её использует инструмент агента `find_similar_games`."""),

    # --- SECTION 4: RANDOM FOREST VS BOOSTING ---
    ("md", r"""## 4. Случайный лес vs Градиентный бустинг: как растёт качество с числом деревьев
Чтобы преодолеть слабость одного дерева, деревья объединяют в ансамбли двумя принципиально разными способами. **Случайный лес (`RandomForest`)** учит деревья *независимо и параллельно* на случайных подвыборках строк и признаков, а затем усредняет их ответы (снижает разброс). **Градиентный бустинг (`LightGBM`, `GradientBoosting`)** строит небольшие деревья *последовательно одно за другим*: каждое новое дерево специально настраивается на тех играх, где предыдущие деревья ошиблись сильнее всего."""),
    ("code", """from sklearn.ensemble import GradientBoostingClassifier, RandomForestClassifier
from lightgbm import LGBMClassifier

pos_weight = (1 - y_tr.mean()) / y_tr.mean()
tree_counts = [10, 50, 100, 300]
growth_rows = []

for n in tree_counts:
    rf = RandomForestClassifier(n_estimators=n, max_depth=12, min_samples_leaf=5,
                                class_weight='balanced_subsample', random_state=42, n_jobs=-1).fit(X_tr_t, y_tr)
    gb = GradientBoostingClassifier(n_estimators=n, max_depth=3, learning_rate=0.05,
                                    subsample=0.8, random_state=42).fit(X_tr_t, y_tr)
    lgb = LGBMClassifier(n_estimators=n, learning_rate=0.03, num_leaves=23, min_child_samples=25,
                         scale_pos_weight=pos_weight, subsample=0.8, colsample_bytree=0.8,
                         random_state=42, n_jobs=1, verbose=-1).fit(X_tr_t, y_tr)

    p_rf = rf.predict_proba(X_te_t)[:, 1]
    p_gb = gb.predict_proba(X_te_t)[:, 1]
    p_lgb = lgb.predict_proba(X_te_t)[:, 1]

    growth_rows.append({
        'Число деревьев': n,
        'Random Forest (Test PR-AUC)': average_precision_score(y_te, p_rf),
        'Gradient Boosting (Test PR-AUC)': average_precision_score(y_te, p_gb),
        'LightGBM (Test PR-AUC)': average_precision_score(y_te, p_lgb),
    })

growth_df = pd.DataFrame(growth_rows)

fig, ax = plt.subplots(figsize=(8, 4))
ax.plot(growth_df['Число деревьев'], growth_df['Random Forest (Test PR-AUC)'], marker='o', lw=2, label='Случайный лес (Random Forest)')
ax.plot(growth_df['Число деревьев'], growth_df['Gradient Boosting (Test PR-AUC)'], marker='s', lw=2, label='Градиентный бустинг (sklearn GBM)')
ax.plot(growth_df['Число деревьев'], growth_df['LightGBM (Test PR-AUC)'], marker='^', lw=2, label='LightGBM (градиентный бустинг)')
ax.axhline(y_te.mean(), color='gray', ls='--', label=f'Baseline (доля провалов = {y_te.mean():.3f})')
ax.set_xlabel('Число деревьев в ансамбле (n_estimators)')
ax.set_ylabel('PR-AUC на тесте (2013–2016)')
ax.set_title('Рост качества на тесте при увеличении числа деревьев (10 → 50 → 100 → 300)')
ax.legend()
ax.grid(alpha=0.3)
plt.tight_layout()

growth_df.round(4)"""),
    ("md", r"""**Вывод по лесу и бустингу:** На наших данных случайный лес и Gradient Boosting выходят на плато уже к 10–50 деревьям (PR-AUC на тесте ≈ 0.29 и ≈ 0.285), дальнейшие деревья почти ничего не добавляют. LightGBM с ростом числа деревьев улучшается сильнее всех: 0.297 при 10 → 0.317 при 300. Лес усредняет независимые деревья (уменьшает разброс), бустинг строит деревья по очереди, исправляя ошибки предыдущих. Поэтому в проекте выбран бустинг LightGBM с подбором параметров (CV PR-AUC 0.574)."""),

    # --- SECTION 5: LINEAR REGRESSION ON SCORE ---
    ("md", r"""## 5. Линейная регрессия на оценку `score` (0–100): «+N баллов / −N баллов»
Вместо вероятности провала можно предсказывать саму оценку критиков от 0 до 100 баллов с помощью линейной регрессии (`Ridge`). Здесь формула максимально наглядна: модель берёт средний базовый балл ($\approx 69$ баллов) и прибавляет или отнимает баллы за каждый признак. Коэффициент признака прямо показывает, на сколько баллов меняется ожидаемый рейтинг игры при изменении признака."""),
    ("code", """from sklearn.linear_model import Ridge

reg = Ridge(alpha=10.0)
reg.fit(X_tr_t, s_tr)
s_pred = reg.predict(X_te_t)

mae = mean_absolute_error(s_te, s_pred)
r2 = r2_score(s_te, s_pred)
flop_pr_auc = average_precision_score(y_te, 60.0 - s_pred)
direct_recall = recall_score(y_te, (s_pred < 60.0).astype(int))
print(f'Линейная регрессия (Ridge) -> Базовый балл (intercept): {reg.intercept_:.1f}')
print(f'Тест: MAE = {mae:.2f} балла | R² = {r2:.3f} | PR-AUC ранжирования провалов = {flop_pr_auc:.3f}')
print(f'Доля найденных провалов при прямом правиле "прогноз < 60" (Recall): {direct_recall:.1%}')

reg_df = pd.DataFrame({'Признак': feat_names, 'Коэффициент': reg.coef_})
reg_df['|coef|'] = reg_df['Коэффициент'].abs()
top15_reg = reg_df.sort_values('|coef|', ascending=False).head(15).copy()
top15_reg['Вклад в оценку'] = top15_reg['Коэффициент'].map(lambda c: f'{c:+.2f} балла')

fig, ax = plt.subplots(1, 2, figsize=(14, 4.8))
p_reg = top15_reg.iloc[::-1]
c_reg = ['#2a78d6' if c > 0 else '#d03b3b' for c in p_reg['Коэффициент']]
ax[0].barh(p_reg['Признак'], p_reg['Коэффициент'], color=c_reg)
ax[0].axvline(0, color='black', lw=0.8)
ax[0].set_title('Топ-15 коэффициентов: +N / −N баллов к оценке')
ax[0].set_xlabel('Изменение прогноза оценки (баллы)')

ax[1].scatter(s_te, s_pred, alpha=0.35, s=16, color='#2a78d6', label='Игры теста (2013–2016)')
ax[1].plot([30, 95], [30, 95], 'k--', lw=1.2, label='Идеальный прогноз (y = x)')
ax[1].axvline(60, color='#d03b3b', ls=':', lw=1.5, label='Порог провала (60 баллов)')
ax[1].axhline(60, color='#d03b3b', ls=':', lw=1.5)
ax[1].set_xlim(25, 98); ax[1].set_ylim(45, 90)
ax[1].set_xlabel('Фактическая оценка критиков (score)')
ax[1].set_ylabel('Предсказанная оценка (s_pred)')
ax[1].set_title('Предсказание vs Факт (видно сжатие прогнозов к 60–80)')
ax[1].legend(loc='lower right', fontsize=8)
plt.tight_layout()

top15_reg[['Признак', 'Коэффициент', 'Вклад в оценку']].round(2).reset_index(drop=True)"""),
    ("md", r"""**Вывод по линейной регрессии:** Коэффициенты читаются прямо в баллах оценки: издатели Nintendo (+6.3) и Sony (+5.2), высокая оценка прошлых игр студии (+4.35 за стандартное отклонение) и сиквел (+4.05) **прибавляют** баллы; старая PlayStation (−6.9) и слабые издатели (Zoo Digital −8.1, Global Star −5.9, Majesco −4.6) **отнимают**. Но на тесте ошибка 9.2 балла и R² всего 0.15, а прогнозы сжаты к среднему, поэтому правило «прогноз < 60» находит лишь 17 % провалов."""),

    # --- SECTION 6: CONCLUSION ---
    ("md", r"""## 6. Итоговый вывод для защиты: классификация vs регрессия и почему выбран бустинг
Сравним все рассмотренные в этом ноутбуке подходы на одной тестовой выборке и сформулируем ключевые аргументы для защиты магистерской диссертации."""),
    ("code", """summary_models = pd.DataFrame([
    {'Модель': '1. Логистическая регрессия (линейная)', 'Тип задачи': 'Классификация (0/1)', 'Test PR-AUC': average_precision_score(y_te, proba_lr), 'Главный плюс': 'Прозрачные веса + сигмоида', 'Главное ограничение': 'Не видит нелинейных комбинаций признаков'},
    {'Модель': '2. Дерево решений (глубина 3)', 'Тип задачи': 'Классификация (0/1)', 'Test PR-AUC': average_precision_score(y_te, proba_tree), 'Главный плюс': 'Читаемые глазами правила "если-то"', 'Главное ограничение': 'Грубая шкала (8 листьев), низкая точность'},
    {'Модель': '3. Ближайшие соседи (KNN, k=5)', 'Тип задачи': 'Классификация (0/1)', 'Test PR-AUC': average_precision_score(y_te, proba_knn), 'Главный плюс': 'Покажет 5 реальных игр-аналогов', 'Главное ограничение': 'Шумные признаки размывают расстояние'},
    {'Модель': '4а. Случайный лес (300 деревьев)', 'Тип задачи': 'Классификация (0/1)', 'Test PR-AUC': growth_df.iloc[-1]['Random Forest (Test PR-AUC)'], 'Главный плюс': 'Устойчивость за счёт усреднения деревьев', 'Главное ограничение': 'Медленнее и тяжелее одиночного бустинга'},
    {'Модель': '4б. Градиентный бустинг LightGBM (300 дер.)', 'Тип задачи': 'Классификация (0/1)', 'Test PR-AUC': growth_df.iloc[-1]['LightGBM (Test PR-AUC)'], 'Главный плюс': 'Лидер CV PR-AUC (0.574) + точный TreeSHAP', 'Главное ограничение': 'Требует калибровки вероятностей (Platt)'},
    {'Модель': '5. Линейная регрессия (Ridge на score)', 'Тип задачи': 'Регрессия (0–100)', 'Test PR-AUC': flop_pr_auc, 'Главный плюс': 'Коэффициенты прямо в баллах (+N / −N)', 'Главное ограничение': f'Прогнозы сжаты к ~70 -> порог <60 ловит лишь {direct_recall:.0%} провалов'},
]).round(3)
summary_models"""),
    ("md", r"""### Главные выводы (на защиту):
1. **Почему классификация, а не регрессия?** Бизнес-задача системы — **вовремя предупредить о риске провала ($<60$ баллов)**, чтобы студия успела провести плейтест, доработать туториал или сдвинуть релиз. Регрессия учится угадывать среднюю оценку по всем играм и неизбежно «сжимает» прогнозы к среднему ($\approx 70$), из-за чего правило `score < 60` теряет около 80% реальных провалов. Классификатор с учётом дисбаланса классов, калибровкой вероятностей по Платту и порогом по метрике $F_2$ находит **68% всех провалов** на тестовом периоде.
2. **Зачем тогда в проекте регрессия?** Она даёт полезное «второе мнение» и обучающую интерпретацию в баллах («+4.35 балла за сильную историю студии», «+4.05 за сиквел»), а ранжирование по `60 - predicted_score` подтверждает, что обе постановки задачи опираются на одни и те же закономерности в данных.
3. **Почему из всех классификаторов выбран градиентный бустинг (`LightGBM`)?**
   * Он автоматически улавливает **нелинейные пороги и взаимодействия признаков** (например, сочетание малой длительности игры, слабой прошлой истории издателя и конца жизненного цикла консоли), которые недоступны линейным моделям.
   * На кросс-валидации и при независимой проверке через **PyCaret, LazyPredict и H2O AutoML** именно ансамбли деревьев стабильно занимают первые места (CV PR-AUC до **0.574**).
   * В отличие от громоздких стекинг-ансамблей из десятков разнородных моделей, одиночный тюнингованный `LightGBM` мгновенно считает точные вклады признаков через **TreeSHAP** и позволяет модулю решений за доли секунды проигрывать сценарии *«что будет с риском, если добавить 3 часа сюжета или отложить релиз»*."""),
]

nb = nbf.v4.new_notebook()
nb.cells = [nbf.v4.new_markdown_cell(s) if k == "md" else nbf.v4.new_code_cell(s) for k, s in cells]
nb.metadata["kernelspec"] = {"name": "python3", "display_name": "Python 3", "language": "python"}
out = Path(__file__).with_name("03_How_models_learn.ipynb")
NotebookClient(nb, timeout=1200, kernel_name="python3", resources={"metadata": {"path": str(out.parent)}}).execute()
nbf.write(nb, out)
print(f"Executed and saved {out}")
