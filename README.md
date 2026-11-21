# INF304 Final Project — A1: вакансии Казахстана и зарплаты

**Тема A1:** Is a degree worth it? What do employers in Kazakhstan pay for education, experience and English?

Проект исследует вакансии Казахстана, чтобы понять, как образование, опыт работы и знание английского языка связаны с предлагаемой зарплатой.

**Команда:**
- **Aibek** — сбор вакансий (этот репозиторий).
- **Sagyn** — официальная статистика зарплат, очистка, объединение данных, массовый сбор.
- **Zhanassyl** — извлечение требований к образованию и английскому, регрессионная модель.

## 17–22 қараша кезеңдерінің қорытындысы

| Кезең | Тексерілген нәтиже |
|---|---|
| **17–18 қараша** | hh.kz және rabota.kz пилоттарынан 50-ден, барлығы **100 хабарландыру** тексерілді. Білім мен ағылшын талаптарын анықтау үшін **20 сипаттама** қолмен қаралды. ҰСБ-ның негізгі және резервтік кестелеріндегі 20 өңірдің жалақы мәндері бірдей. |
| **19–20 қараша** | rabota.kz sitemap-ынан **1 100 бірегей хабарландыру** жиналды. Бастапқы JSON файлдары, жинау скрипті және ресми жалақы кестелері сақталды. |
| **21–22 қараша** | Тазалаудан кейін **1 076 жол** қалды. **1 075 жол** 19 өңірдің ресми жалақысымен біріктірілді. «Ақсай» атауы бірнеше өңірге сәйкес келетін бір жолдың өңірі бос қалдырылды. |

Жинақта архивтік хабарландырулар бар. Таза жолдардың **1 004-і 2026 жылы жарияланған**, ал **79-ы жинау кезінде белсенді** болған. Жалақының ресми көрсеткіші — 2026 жылғы сәуір–маусымдағы орташа айлық номиналды жалақы, теңге/ай.

[Дайын кесте](reports/preparation/rabota_kz_clean_with_wages.csv) ·
[Тазалау журналы](reports/preparation/cleaning_audit.csv) ·
[Деректер сөздігі](docs/data-dictionary.md) ·
[Әдістеме мен дереккөздер](docs/data-preparation.md)

## Статус

В репозитории три источника:

| Источник | Доступ | Полные описания | Опыт | Зарплата | Статус |
|---|---|---|---|---|---|
| HeadHunter API | нужен токен приложения | да | да | да | реализован, живой API без токена отдаёт 403 |
| HeadHunter RSS | без токена | нет | нет | частично | реализован, пилот 50 |
| **rabota.kz** | без токена | **да** | **да** | **да** | **реализован, реальный пилот 50** |

Основной источник для массового сбора — **rabota.kz**: публичный sitemap и карточки вакансий с полным описанием, зарплатой, опытом, городом и датой.

- Реальный пилот rabota.kz: **50 реальных вакансий**, 45 с зарплатой, 50 с опытом, 50 с полным описанием, 0 ошибок.
- Пилот HH RSS: 50 реальных вакансий, 30 с зарплатой, без полных описаний.
- Тесты: **130 passed**.

## Почему не Enbek.kz

Enbek.kz проверен 18.11.2026:

- страница https://www.enbek.kz/ru/web-services публикует ссылки на XML-фиды `/ru/xml/yandex` и `/ru/xml/jooble`;
- обе ссылки возвращают **404**; доступного XML-фида нет;
- пользовательское соглашение Enbek, п. **5.3.1**, прямо запрещает использовать автоматические устройства/программы/алгоритмы для доступа, копирования или отслеживания содержания Портала;
- robots.txt Enbek также закрывает поиск (`/*/search/*`).

Поэтому HTML-скрапинг Enbek не реализовывался: это нарушило бы условия сайта. Источник не подходит.

## Почему rabota.kz

Проверено 18.11.2026:

- `robots.txt` разрешает карточки `/job/...` и sitemap; закрыты только `/auth`, `/fav`, `/note`, `/my`, `/cv/...` и query-варианты `/job/*?...after=`;
- на странице условий (`/pages/terms`) нет запрета на автоматический доступ к публичным вакансиям;
- sitemap `https://rabota.kz/sitemap/job.xml` содержит **7 459 уникальных URL** вакансий;
- карточка содержит JSON-LD `JobPosting` и публичный SSR-блок с зарплатой, опытом, занятостью, городом, компанией, датой и полным текстом описания.

Сборщик обращается только к публичным карточкам вакансий и sitemap. Он не заходит в резюме, личные кабинеты, контакты и не обходит авторизацию/CAPTCHA. Между запросами — не менее 1 секунды, User-Agent идентифицирует учебный проект.

## Структура проекта

```text
.
├── src/
│   ├── config.py              # список профессий, общие настройки
│   ├── requirements.py        # эвристики образования и английского
│   ├── hh_api.py              # HTTP-клиент: пауза 1 с, retry, Retry-After
│   ├── hh_rss.py              # официальная RSS hh.kz
│   ├── rabota_kz.py           # sitemap + карточки rabota.kz
│   ├── storage.py             # CSV, raw JSON/XML, статистика, дедупликация
│   └── collect_vacancies.py   # CLI
├── tests/                     # unit-тесты pytest
├── data/
│   ├── raw/
│   │   ├── search/            # ответы API HH
│   │   ├── vacancies/         # полные ответы API HH
│   │   ├── rss/               # RSS hh.kz
│   │   └── rabota_kz/
│   │       ├── sitemap/       # job.xml + sitemap_meta.json
│   │       └── vacancies/     # исходные SSR/JSON-LD данные по вакансии
│   └── processed/
│       ├── vacancies.csv              # пилот HH RSS
│       ├── collection_stats.json      # статистика HH RSS
│       ├── rabota_kz_vacancies.csv    # пилот rabota.kz
│       └── rabota_kz_stats.json
├── requirements.txt
├── pytest.ini
└── README.md
```

## Установка

Нужен Python 3.9+.

```bash
python3 -m venv .venv
source .venv/bin/activate
pip install -r requirements.txt
```

На macOS без активации: `.venv/bin/python ...`.

## Пилот rabota.kz: 50 вакансий

```bash
export HH_USER_AGENT="INF304-A1-VacancyCollector/1.0 (you@example.com)"

.venv/bin/python src/collect_vacancies.py --source rabota_kz --limit 50
```

Что происходит:
- загружается sitemap `https://rabota.kz/sitemap/job.xml`;
- берутся первые подходящие карточки `/job/...`;
- из JSON-LD и SSR-данных извлекаются зарплата, опыт, город, дата, компания и полное описание;
- рассчитываются сигналы по образованию и английскому языку;
- raw-данные сохраняются в `data/raw/rabota_kz/`;
- CSV обновляется после каждой вакансии, повторный запуск пропускает уже собранные ID.

## Массовый сбор: 1 000 вакансий

Массовый сбор выполняет Sagyn. Команда поддерживает `--limit 1000`:

```bash
.venv/bin/python src/collect_vacancies.py --source rabota_kz --limit 1000
```

`--limit` — итоговый размер файла `data/processed/rabota_kz_vacancies.csv`. Если там уже 50 строк, будет добрано 950.

Оценка времени: около 30–40 минут (примерно 2–2,5 секунды на карточку с учётом ответа сайта и паузы 1 секунда). Этот раздел описывает сбор активных объявлений. Сбор архивной выборки описан в [подготовке данных](docs/data-preparation.md).

Для запаса под очистку можно собрать больше:

```bash
.venv/bin/python src/collect_vacancies.py --source rabota_kz --limit 1200
```

Чтобы начать заново, переименуйте `data/processed/rabota_kz_vacancies.csv` и `data/processed/rabota_kz_stats.json`.

## Можно ли получить 1 000 уникальных вакансий

Да, с большим запасом по кандидатам:

- sitemap содержит **7 459 уникальных ID** вакансий;
- первые 1 000 URL имеют 1 000 уникальных ID;
- реальный пилот 50/50 успешно загрузил карточки;
- в пилоте только 1 точный дубль по `title + employer + city`; все 50 описаний уникальны;
- 7 459 кандидатов — это более чем 7-кратный запас к 1000.

Ограничение: «уникальность после очистки» зависит от правил дедупликации Sagyn. По `vacancy_id` первые 1000 уникальны. Если дедуплицировать грубо по `title + city`, в первых 1000 остаётся около 707 уникальных пар; для такой строгой очистки лучше собрать 1 500–2 000 строк (sitemap позволяет). Фактическое число строк архивной выборки фиксируется в [журнале очистки](reports/preparation/cleaning_audit.csv).

## Пилот HH RSS: 50 вакансий

```bash
HH_USER_AGENT="INF304-A1-VacancyCollector/1.0 (you@example.com)" \
  .venv/bin/python src/collect_vacancies.py --source rss --limit 50
```

RSS остаётся резервным источником: 50 реальных вакансий, 30 с зарплатой, но без полных описаний и опыта.

## API HeadHunter: полные данные при наличии токена

```bash
export HH_USER_AGENT="INF304-A1-VacancyCollector/1.0 (you@example.com)"
export HH_CLIENT_ID="..."
export HH_CLIENT_SECRET="..."

.venv/bin/python src/collect_vacancies.py --limit 50
```

Без токена публичный поиск HH отдаёт `403`; это ограничение HeadHunter с апреля 2026. Токены не коммитятся.

## Результаты реального пилота rabota.kz

Пилот выполнен **18.11.2026**:

| Показатель | Значение |
|---|---|
| Всего строк | 50 |
| Уникальных ID | 50 |
| С зарплатой | 45 |
| Без зарплаты | 5 |
| С опытом | 50 |
| С полным описанием | 50 |
| С образованием (эвристика) | 7 |
| С упоминанием английского | 2 |
| Городов | 12 |
| Ошибок | 0 |
| Просроченных отфильтровано | 2 (по `validThrough`) |
| Валюты | KZT — 44, USD — 1, пусто — 5 |
| Кандидатов в sitemap | 7 459 |
| Время сбора | ~133 с live-сбор; пересборка из raw — секунды |

Образование: 3 «высшее», 1 «среднее специальное/послесреднее», 3 «не обязательно / не требуется».
Английский: 2 реальных упоминания (включая уровень «свободный»); в остальных описаниях английский не упомянут.

Примеры полей:

```bash
python3 - <<'PY'
import csv, collections

with open("data/processed/rabota_kz_vacancies.csv", encoding="utf-8-sig", newline="") as f:
    rows = list(csv.DictReader(f))

print("строк:", len(rows))
print("уникальных ID:", len({r["vacancy_id"] for r in rows}))
print("с зарплатой:", sum(bool(r["salary_from"] or r["salary_to"]) for r in rows))
print("с опытом:", sum(bool(r["experience"]) for r in rows))
print("с описанием:", sum(bool(r["description"]) for r in rows))
print("с образованием:", sum(bool(r["education_level"]) for r in rows))
print("английский:", collections.Counter(r["english_mentioned"] for r in rows))
print("городов:", len({r["city"] for r in rows if r["city"]}))
print("источники:", collections.Counter(r["source"] for r in rows))
PY
```

## Где сохраняются результаты

| Путь | Что внутри |
|---|---|
| `data/raw/rabota_kz/sitemap/job.xml` | оригинальный sitemap |
| `data/raw/rabota_kz/sitemap/sitemap_meta.json` | дата, URL, число кандидатов |
| `data/raw/rabota_kz/vacancies/<id>.json` | исходные SSR job + JSON-LD + URL |
| `data/processed/rabota_kz_vacancies.csv` | таблица rabota.kz |
| `data/processed/rabota_kz_stats.json` | статистика rabota.kz |
| `data/raw/rss/`, `data/processed/vacancies.csv` | пилот HH RSS |
| `data/raw/search/`, `data/raw/vacancies/` | ответы HH API при наличии токена |

CSV пишется в UTF-8 с BOM, чтобы открываться в Excel.

## Поля CSV

| Поле | Описание |
|---|---|
| `vacancy_id` | ID вакансии |
| `source` | `hh_api`, `hh_rss` или `rabota_kz` |
| `title` | название |
| `employer` | работодатель |
| `city` | город |
| `area_id` | ID региона HH (только API) |
| `salary_from` | зарплата «от» |
| `salary_to` | зарплата «до» |
| `currency` | KZT, USD, EUR, RUR |
| `salary_gross` | до/после налогов (только HH API; у rabota.kz не указано) |
| `salary_text` | исходная строка зарплаты RSS |
| `experience` | требуемый опыт (rabota.kz и HH API) |
| `experience_id` | машиночитаемый ID опыта |
| `employment` | занятость |
| `schedule` | график (HH API) |
| `work_format` | удалённо/гибрид, если указано |
| `professional_roles` | профессиональные роли |
| `key_skills` | навыки через `;` |
| `published_at` | дата публикации |
| `created_at` | дата создания |
| `description` | полный текст описания (rabota.kz и HH API) |
| `description_snippet` | короткий сниппет RSS |
| `education_level` | эвристика: высшее / среднее специальное / специальное / не обязательно / не требуется |
| `education_evidence` | фрагмент текста, на котором основана эвристика |
| `english_mentioned` | `True` / `False` / пусто: упоминание английского |
| `english_level` | CEFR или «свободный/разговорный», если найден |
| `english_evidence` | фрагмент текста про английский |
| `url` | ссылка на вакансию |
| `source_query` | sitemap/поисковый запрос |
| `collected_at` | дата и время сбора (UTC) |

Образование и английский — **эвристические сигналы**, а не гарантированная истина. Исходный полный текст всегда лежит в `description`, чтобы Zhanassyl мог перепроверить.

## QA-аудит данных

- **Дедупликация.** Ключ — `source + vacancy_id`. Внутри rabota.kz: 50 уникальных ID, дублей по ключу нет. Одинаковые `title + city` не считаются дублями: например, 3 «Менеджера по продажам» в Алматы — это 2 вакансии Genex и 1 Shepa.kz.
- **Между источниками.** Пересечения `vacancy_id` между HH RSS и rabota.kz нет. Есть 2 группы с одинаковыми `title + city` («Бухгалтер»/Алматы и «Менеджер по продажам»/Алматы), но работодатели разные, поэтому это не дубли. Автоматически по `title + city` удалять нельзя.
- **Внутри rabota.kz.** Есть 1 группа `title + employer + city` (Genex, Менеджер по продажам, Алматы) с двумя ID; описания различаются, поэтому строки сохранены обе. Это кандидат на ручную проверку, а не на автоматическое удаление.
- **Активность.** Учитывается `validThrough` из JSON-LD и `expiredAt`. При QA найдены 2 просроченные вакансии в sitemap; они отфильтрованы, пилот пересобран. Все 50 финальных вакансий имеют дату публикации в ноябре 2026 и активны.
- **Образование/английский.** На 50 реальных описаниях: 7 с образованием, 2 с упоминанием английского. В ходе QA найден false negative «Степень бакалавра» — добавлено правило, после исправления таких пропусков на финальной выборке нет. False positives на явных упоминаниях не обнаружены. 43 описания без образования и 48 без английского — это **не «нет требования»**, а «в тексте не указано».
- **Зарплата.** 45/50 с зарплатой: 44 KZT + 1 USD, 5 без зарплаты. `salary_gross` и периодичность (месяц/смена/час) структурно не заданы; в описаниях встречаются «за смену» и дневной доход. 4 описания короче 100 символов; для анализа требований их лучше помечать как неполные.
- **Занятость.** Сырые ID `intern`, `freelance`, `watch` нормализованы в «Стажировка», «Фриланс», «Вахта».
- **Очистка.** Не дедуплицировать по `title + city`; использовать `source + vacancy_id`, а кросс-источниковые совпадения проверять отдельно по employer/description.

## Тесты

```bash
.venv/bin/python -m pytest -q
```

Результат: **130 passed**. Покрыто:
- API HH: поля, отсутствующая зарплата, пагинация, дедупликация, resume, 403/CAPTCHA/404/429/timeout/5xx, `Retry-After`, пауза 1 с;
- RSS hh.kz: парсинг, зарплаты, дедупликация, resume, raw XML;
- rabota.kz: sitemap, JSON-LD, SSR-разбор, зарплата/опыт/занятость, raw JSON, дедупликация, resume, ошибки страниц, неактивные вакансии, лимит, кэш raw;
- эвристики образования и английского;
- CSV/JSON/XML и статистика.

Пилотные 50 вакансий rabota.kz — настоящие данные, не mock.

## Передача данных команде

**Sagyn:**
- `data/processed/rabota_kz_vacancies.csv` — 50 полных вакансий с sitemap-источника;
- `data/processed/vacancies.csv` — 50 RSS-вакансий;
- объединить и дедуплицировать по `vacancy_id`:

Если pandas не установлен: `pip install pandas`.

```python
import pandas as pd

rss = pd.read_csv("data/processed/vacancies.csv")
rabota = pd.read_csv("data/processed/rabota_kz_vacancies.csv")
all_vacancies = (
    pd.concat([rss, rabota], ignore_index=True)
      .drop_duplicates(["source", "vacancy_id"])
)
all_vacancies.to_csv("data/processed/vacancies_all.csv", index=False)
print(all_vacancies.shape)
print(all_vacancies.groupby("source").size())

# Кросс-источниковые совпадения не удаляем автоматически по title+city:
possible_cross_source = all_vacancies[
    all_vacancies.duplicated(["title", "employer", "city"], keep=False)
]
print(possible_cross_source[["source", "vacancy_id", "title", "employer", "city"]])
```

- дедупликация: только по `source + vacancy_id`; `title + city` не использовать как ключ;
- архивный сбор, проверка и очистка описаны в [подготовке данных](docs/data-preparation.md);
- валюты KZT/USD; `salary_gross` у rabota.kz пуст;
- после сбора смотреть `data/processed/rabota_kz_stats.json`.

**Zhanassyl:**
- в `rabota_kz_vacancies.csv` есть полный `description` и готовые сигналы `education_level`, `english_mentioned`, `english_level` + evidence;
- сигналы эвристические: проверяйте по `description`;
- `experience_id`: `noMatter`, `noExperience`, `between1And3`, `between3And6`, `moreThan6`;
- не подставляйте образование/английский, если их нет в тексте.

## Ограничения

- rabota.kz — не официальный API, а публичные HTML-карточки; парсер зависит от структуры JSON-LD/SSR. При изменении вёрстки тесты и raw-данные помогут заметить поломку.
- Enbek.kz не использован: XML-фиды 404, а п. 5.3.1 соглашения запрещает автоматический доступ.
- HH API без токена недоступен (403).
- `salary_gross` у rabota.kz не указан; зарплата может быть «на руки» или «до налогов» — это не восстановить без текста.
- Образование/английский — регулярные эвристики; возможны пропуски и ложные срабатывания.
- Архивная выборка включает объявления, которые были доступны на сайте после истечения срока размещения.
- CAPTCHA, авторизация и ограничения сайтов не обходятся.
- Токены не хранятся в репозитории.

## Git

Рабочая ветка: `feature/inf304-a1-vacancy-collector`.

```bash
git status
git log --oneline
```

## Региональная статистика зарплат

[Данные, методика и запуск анализа](docs/regional-wages.md).

## Подготовка данных для анализа

[Проверка пилота, сбор, очистка и объединение](docs/data-preparation.md) ·
[Словарь данных](docs/data-dictionary.md).
