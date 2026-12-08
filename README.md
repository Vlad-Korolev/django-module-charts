# charts — графики ApexCharts

> Готовое к копированию Django-приложение: папка `charts/` копируется в `apps/modules/charts/`.

Обёртка над [ApexCharts](https://apexcharts.com/) для Django-шаблонов: строит
карточку графика, передаёт данные в JS одним JSON-payload и управляет
жизненным циклом экземпляров (HTMX-swap, resize, смена темы, уничтожение).

Модуль не знает о моделях и домене: на вход — подписи, серии и опции, на
выходе — HTML-карточка и слот с HTMX-загрузкой.

## Возможности

- 12 типов графиков: `bar`, `donut`, `pie`, `line`, `area`, `sparkline`,
  `heatmap`, `radialBar`, `gauge`, `polarArea`, `scatter`, `treemap`.
- Единый payload `chart.payload` → `json_script`; JS не собирает данные сам.
- Пустое состояние на сервере (`has_data`), а не пустой canvas.
- Стабильный слот `chart_slot` с `hx-get`/`hx-swap="innerHTML"` и polling.
- Палитры и форматтеры чисел, единицы измерения, проценты.
- Поддержка `prefers-reduced-motion`, `ResizeObserver`, смена темы.
- ApexCharts 5.14 вендорится локально (без CDN).

## Состав

```text
charts/
├── base.py                 # ChartConfig, ChartType, палитры, сериализация
├── types.py                # BarConfig, DonutConfig, LineConfig, ...
├── registry.py             # variant -> класс конфигурации
├── config.py               # публичный фасад (исторический import path)
├── templatetags/chart_tags.py
├── templates/charts/
│   ├── components/widget.html      # карточка графика (ответ эндпоинта)
│   └── blocks/{slot,placeholder,empty}.html
└── static/charts/
    ├── js/core.js          # рендерер, тема, форматтеры, HTMX
    ├── css/charts.css
    └── apexcharts/         # вендорный ApexCharts 5.14
```

## Копирование в проект

Скопируйте папку `charts/` из этого репозитория в `apps/modules/charts/`
проекта:

```powershell
Copy-Item -Recurse ".\charts" "D:\path\to\project\apps\modules\charts"
```

`apps/modules/__init__.py` — пустой файл (создайте, если его нет).

```python
INSTALLED_APPS += ["apps.modules.charts"]
```

Импорты в проекте:

```python
from apps.modules.charts import ...
```

`AppConfig.name` вычисляется через `__package__`, поэтому приложение работает
по любому пути: важно, чтобы импорт и запись в `INSTALLED_APPS` совпадали.

## Использование

### Эндпоинт графика

```python
from django.template.response import TemplateResponse
from apps.modules.charts import DonutConfig

def statuses_chart(request):
    chart = DonutConfig(
        title="IP по статусам",
        subtitle="Домен EXAMPLE",
        labels=["Свободен", "Занят"],
        series=[120, 30],
        unit="IP",
        palette="balanced",
        card_border=False,
    )
    return TemplateResponse(
        request, "charts/components/widget.html", {"chart": chart.as_dict()}
    )
```

`has_data` вычисляется на сервере: при пустой или нулевой серии рендерится
`charts/blocks/empty.html`, а не пустой canvas.

### Слот на странице

```django
{% url 'ipam:dashboard_chart' chart_name='statuses' as statuses_url %}
{% chart_slot "card-chart-statuses" statuses_url height=280 %}
```

Слот — стабильная обёртка страницы: именно она хранит `hx-get` и
`hx-swap="innerHTML"`. Ответ эндпоинта содержит только карточку, поэтому
id слота не теряется после swap.

Периодическое обновление:

```django
{% chart_slot "card-chart-live" live_url height=280 mode="polling" interval=30 %}
```

Polling перерисовывает график целиком. Для «мягкого» обновления без
пересоздания экземпляра используйте `ChartsCore.mount` / `chart.updateSeries()`
в своём скрипте.

### Данные

- `labels` — подписи категорий; длина должна совпадать с плоской серией.
- `series` — плоский список чисел (`bar`/`donut`/`line`) либо список словарей
  ApexCharts (`line`, `bar`, `heatmap`, `scatter`, `treemap`).
- `Decimal` из агрегатов Django приводится к числу автоматически.

## API

Публичный импорт:

```python
from apps.modules.charts import (
    BarConfig, DonutConfig, LineConfig, AreaConfig, SparklineConfig,
    HeatmapConfig, RadialBarConfig, GaugeConfig, PolarAreaConfig,
    ScatterConfig, TreemapConfig, PieConfig, BarsConfig,
    ChartConfig, ChartType, PALETTES, get_chart_class,
)
```

`config.py` сохранён как фасад: старые импорты
`from apps.extensions.charts.config import ...` заменяются на
`from apps.modules.charts.config import ...` без изменения кода.

### Базовые поля `ChartConfig`

| Поле | По умолчанию | Назначение |
|---|---|---|
| `title`, `subtitle` | `""` | Заголовок и подзаголовок карточки |
| `icon` | из `DEFAULT_ICONS` | Bootstrap-иконка |
| `height` | `default_height` типа | Высота области, 80–900 px |
| `palette` | `balanced` | `balanced`, `emerald`, `indigo`, `warm`, `orchid`, `stone`, `night` |
| `unit` | `""` | Единица измерения |
| `decimals` | `0` | Знаков после запятой, 0–6 |
| `series`, `labels` | `[]` | Данные |
| `options` | `{}` | Опции ApexCharts, перекрывают defaults |
| `format` | зависит от типа | `number` / `percent` для `value`/`axis`/`x`/`total` |
| `card_border` | `True` | Рамка карточки |
| `card_shadow` | `shadow-sm` | Класс тени Bootstrap |
| `chart_id` | `chart-<hex>` | DOM-id и id payload |
| `empty_message`, `empty_hint`, `empty_icon` | | Пустое состояние |

### Типы

| Класс | `variant` | Особенности |
|---|---|---|
| `BarConfig` | `bar` | `horizontal`, `stacked`, `distributed`, `series_name` |
| `DonutConfig` | `donut` | `hole`, `show_total` |
| `PieConfig` | `pie` | без отверстия и суммы |
| `LineConfig` | `line` | `smooth`, `stacked`, `show_markers` |
| `AreaConfig` | `area` | `opacity` градиента |
| `SparklineConfig` | `sparkline` | без осей, высота 90 |
| `HeatmapConfig` | `heatmap` | точки `{x, y}` |
| `ScatterConfig` | `scatter` | точки `{x, y}`, `x_title`, `y_title` |
| `TreemapConfig` | `treemap` | точки `{x, y}` |
| `RadialBarConfig` | `radial-bar` | проценты, `hole` |
| `GaugeConfig` | `gauge` | `value`, `max_value`, `label` |
| `PolarAreaConfig` | `polar-area` | подписи и серия |

`BarsConfig` — алиас `BarConfig` для обратной совместимости.

### Реестр

```python
from apps.modules.charts import CHART_TYPES, get_chart_class

get_chart_class("donut")   # DonutConfig
```

## Как добавить новый тип

1. Добавьте класс в `types.py`:

```python
@dataclass(kw_only=True)
class RadarConfig(ChartConfig):
    type: ClassVar[str] = "radar"
    variant: ClassVar[str] = "radar"
    default_height: ClassVar[int] = 280
    format: dict[str, str] = field(default_factory=lambda: {"value": "number"})

    def __post_init__(self) -> None:
        super().__post_init__()
        self.series = normalize_series(self.series, "Количество")

    def default_options(self) -> dict:
        return {"xaxis": {"categories": self.labels}}
```

2. Зарегистрируйте в `registry.py` (`CHART_CLASSES`).
3. Экспортируйте из `config.py` и `__init__.py`.
4. Добавьте тест в `tests/test_charts.py`.

JS и шаблоны менять не нужно: `core.js` получает тип и готовые опции
ApexCharts. Нестандартный форматтер задаётся через `format`; обработку
добавляйте в `applyFormatters`/`applyTypeDefaults` в `core.js`.

## Шаблоны и статика

| Что | Где |
|---|---|
| Карточка (ответ эндпоинта) | `charts/components/widget.html` |
| Слот HTMX | `charts/blocks/slot.html` |
| Скелетон | `charts/blocks/placeholder.html` |
| Пустое состояние | `charts/blocks/empty.html` |
| JS-рендерер | `charts/js/core.js` |
| Стили | `charts/css/charts.css` |

Тема:

- тёмная тема определяется по `document.documentElement.dataset.theme === "dark"`;
- смена темы — событие `dm:themechange` на `document` (для совместимости
  обрабатывается и `docbox:themechange`);
- вручную: `ChartsCore.refreshTheme()`.

CSS-переменные (все опциональны): `--dm-font-sans`, `--dm-ink-muted`,
`--dm-ink-faint`, `--dm-tooltip-bg`, `--dm-tooltip-muted`,
`--dm-tooltip-divider`, `--dm-shadow-tooltip`. Без них используются
`--docbox-*`/`--db-*` и значения Bootstrap.

## Требования

- Django ≥ 4.2;
- Bootstrap 5.3 (иконки Bootstrap Icons);
- HTMX 1.9+ — только для слотов и polling;
- ApexCharts вендорится, отдельно ставить не нужно.

## Тесты

```bash
pip install -r requirements-dev.txt
pytest tests/test_charts.py
```

## Миграция из `apps.extensions`

Импорты: `apps.extensions.charts...` → `apps.modules.charts...`.

Старые пути шаблонов:

| Было | Стало |
|---|---|
| `charts/widget.html` | `charts/components/widget.html` |
| `charts/slot.html` | `charts/blocks/slot.html` |
| `charts/placeholder.html` | `charts/blocks/placeholder.html` |
| `charts/empty.html` | `charts/blocks/empty.html` |

Вьюхи, которые рендерят `charts/widget.html`, переключите на
`charts/components/widget.html`.

## Обновление копии

1. Возьмите новый тег в этом репозитории.
2. Сравните папку модуля с копией в проекте.
3. Перенесите изменения, сохранив локальные правки проекта.
4. Обновите `UPSTREAM.md` в копии и прогоните тесты проекта.

## Ограничения

- Один график — один `chart_id`; при нескольких графиках на странице
  задавайте уникальные id.
- Payload сериализуется `json_script`, поэтому данные должны быть
  JSON-совместимы (кроме `Decimal`, который приводится заранее).
- `chart_js` подключает ApexCharts целиком (584 КБ); для лёгких страниц
  подключайте только нужные ресурсы вручную.

