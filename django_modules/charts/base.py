# django_modules/charts/base.py
"""Базовые контракты расширения charts.

Модуль описывает единый контракт между Python-конфигурацией графика и
JavaScript-рендерером:

* :class:`ChartConfig` — датакласс с общими полями (заголовок, палитра,
  пустое состояние, серия, опции ApexCharts);
* :class:`ChartType` — канонические типы ApexCharts;
* :func:`deep_merge` — слияние словарей опций (пользовательские опции
  перекрывают значения по умолчанию типа);
* :func:`iter_series_values` — обход значений серии для проверки
  «есть ли данные».

Новый тип графика добавляется как наследник :class:`ChartConfig` в
``django_modules/charts/types.py`` и не требует изменений в JS или
шаблонах: рендерер получает готовые опции и тип ApexCharts.
"""

from __future__ import annotations

import re
import uuid
from dataclasses import dataclass, field
from decimal import Decimal
from enum import StrEnum
from typing import Any, ClassVar, Iterator, Mapping

# ---------------------------------------------------------------------------
# Справочники
# ---------------------------------------------------------------------------

CHART_ID_RE = re.compile(r"^[A-Za-z0-9_-]+$")

#: Допустимые палитры. Цвета заданы в ``static/charts/js/core.js``.
PALETTES = frozenset(
    {"balanced", "emerald", "indigo", "warm", "orchid", "stone", "night"}
)

#: Иконка по умолчанию для каждого варианта графика.
DEFAULT_ICONS = {
    "bar": "bi-bar-chart",
    "donut": "bi-pie-chart",
    "pie": "bi-pie-chart",
    "line": "bi-graph-up",
    "area": "bi-graph-up-arrow",
    "sparkline": "bi-activity",
    "heatmap": "bi-grid-3x3-gap",
    "radial-bar": "bi-speedometer2",
    "gauge": "bi-speedometer",
    "polar-area": "bi-circle-half",
    "scatter": "bi-bounding-box",
    "treemap": "bi-grid",
}


class ChartType(StrEnum):
    """Канонические типы ApexCharts.

    Имена совпадают со значениями ``chart.type`` в ApexCharts, поэтому
    Python-конфиг не транслируется в JS через промежуточный словарь.
    """

    BAR = "bar"
    DONUT = "donut"
    PIE = "pie"
    LINE = "line"
    AREA = "area"
    HEATMAP = "heatmap"
    RADIAL_BAR = "radialBar"
    POLAR_AREA = "polarArea"
    SCATTER = "scatter"
    TREEMAP = "treemap"


# ---------------------------------------------------------------------------
# Вспомогательные функции
# ---------------------------------------------------------------------------


def deep_merge(base: Mapping[str, Any], override: Mapping[str, Any]) -> dict[str, Any]:
    """Рекурсивно сливает ``override`` поверх ``base``.

    Списки и скаляры заменяются целиком — так пользователь может
    переопределить ``colors`` или ``stroke`` без частичного слияния.
    """
    result: dict[str, Any] = dict(base)
    for key, value in override.items():
        current = result.get(key)
        if isinstance(current, Mapping) and isinstance(value, Mapping):
            result[key] = deep_merge(current, value)
        else:
            result[key] = value
    return result


def to_json_number(value: Any) -> Any:
    """Приводит ``Decimal`` из агрегатов Django к числу для JSON.

    ``DjangoJSONEncoder`` сериализует ``Decimal`` строкой; ApexCharts
    ожидает число, поэтому преобразуем заранее.
    """
    if isinstance(value, Decimal):
        integral = value.to_integral_value()
        return int(integral) if value == integral else float(value)
    return value


def iter_series_values(series: Any) -> Iterator[Any]:
    """Перебирает значения серии в форматах ApexCharts.

    Поддерживаются:
    * плоский список чисел (bar/donut/line);
    * список словарей ``{"name": ..., "data": [...]}`` (multi-series);
    * точки ``{"x": ..., "y": ...}`` (heatmap/scatter/treemap).
    """
    if not isinstance(series, (list, tuple)):
        return
    for item in series:
        if isinstance(item, Mapping):
            points = item.get("data")
            if not isinstance(points, (list, tuple)):
                continue
            for point in points:
                if isinstance(point, Mapping):
                    yield point.get("y")
                else:
                    yield point
        else:
            yield item


def normalize_series(series: Any, name: str = "Количество") -> list[dict[str, Any]]:
    """Приводит плоскую серию к формату ApexCharts ``[{name, data}]``.

    Список словарей (multi-series) возвращается без изменений.
    """
    if not series:
        return []
    if all(isinstance(item, Mapping) for item in series):
        return [
            {
                "name": str(item.get("name", "")),
                "data": [to_json_number(value) for value in item.get("data", [])],
            }
            for item in series
        ]
    return [{"name": name, "data": [to_json_number(value) for value in series]}]


def normalize_points(series: Any) -> list[dict[str, Any]]:
    """Нормализует серию точек ``{x, y}`` (heatmap/scatter/treemap)."""
    if not series:
        return []
    if not all(isinstance(item, Mapping) for item in series):
        raise TypeError("Ожидается список словарей вида {'name': ..., 'data': [...]}.")

    result = []
    for item in series:
        points = item.get("data")
        if not isinstance(points, (list, tuple)):
            raise TypeError("У каждой серии должен быть список 'data'.")
        cleaned = []
        for point in points:
            if isinstance(point, Mapping):
                cleaned.append(
                    {
                        "x": point.get("x"),
                        "y": to_json_number(point.get("y")),
                    }
                )
            else:
                raise TypeError("Точка серии должна быть словарём {'x': ..., 'y': ...}.")
        result.append({"name": str(item.get("name", "")), "data": cleaned})
    return result


# ---------------------------------------------------------------------------
# Базовая конфигурация
# ---------------------------------------------------------------------------


@dataclass(kw_only=True)
class ChartConfig:
    """Базовая конфигурация графика.

    Все поля необязательные: конкретный тип задаёт разумные значения по
    умолчанию в :meth:`default_options`.

    Attributes:
        title: Заголовок карточки.
        subtitle: Подзаголовок.
        icon: Bootstrap-иконка; если пусто — берётся из ``DEFAULT_ICONS``.
        height: Высота области графика в px.
        palette: Название палитры из :data:`PALETTES`.
        unit: Единица измерения для форматирования значений.
        decimals: Количество знаков после запятой.
        series: Данные в формате ApexCharts.
        labels: Подписи категорий (x-axis / легенда).
        options: Пользовательские опции ApexCharts (перекрывают defaults).
        format: Правила форматирования (``number`` / ``percent``).
        card_border: Показывать рамку карточки.
        card_shadow: Класс тени Bootstrap (``shadow-sm``).
        card_class: Дополнительные классы карточки.
        chart_id: Уникальный идентификатор графика (DOM-id и id payload).
        empty_message: Сообщение при отсутствии данных.
        empty_hint: Подсказка пустого состояния.
        empty_icon: Иконка пустого состояния.
    """

    #: Тип ApexCharts. Задаётся наследником.
    type: ClassVar[str] = ChartType.BAR
    #: Человекочитаемый вариант (bar/donut/heavy-map/...), используется в реестре.
    variant: ClassVar[str] = "bar"
    #: Высота по умолчанию для конкретного типа.
    default_height: ClassVar[int] = 240

    title: str = ""
    subtitle: str = ""
    icon: str = ""
    height: int | None = None
    palette: str = "balanced"
    unit: str = ""
    decimals: int = 0

    series: Any = field(default_factory=list)
    labels: list[str] = field(default_factory=list)
    options: dict[str, Any] = field(default_factory=dict)
    format: dict[str, str] = field(default_factory=dict)

    card_border: bool = True
    card_shadow: str = "shadow-sm"
    card_class: str = ""

    chart_id: str = field(default_factory=lambda: f"chart-{uuid.uuid4().hex[:12]}")

    empty_message: str = "Нет данных"
    empty_hint: str = ""
    empty_icon: str = "bi-inbox"

    # ------------------------------------------------------------------
    # Инициализация и валидация
    # ------------------------------------------------------------------

    def __post_init__(self) -> None:
        """Нормализует поля и проверяет конфигурацию до рендера шаблона."""
        if self.height is None:
            self.height = self.default_height
        self.height = int(self.height)

        if not self.icon:
            self.icon = DEFAULT_ICONS.get(self.variant, "bi-graph-up")

        if self.palette not in PALETTES:
            raise ValueError(
                f"{type(self).__name__}: неизвестная палитра '{self.palette}'. "
                f"Допустимо: {sorted(PALETTES)}"
            )
        if not 80 <= self.height <= 900:
            raise ValueError(f"{type(self).__name__}: height должен быть от 80 до 900 px.")
        if self.decimals < 0 or self.decimals > 6:
            raise ValueError(f"{type(self).__name__}: decimals должен быть от 0 до 6.")
        if not self.chart_id or not CHART_ID_RE.match(self.chart_id):
            raise ValueError(
                f"{type(self).__name__}: chart_id '{self.chart_id}' содержит недопустимые символы. "
                "Разрешены буквы, цифры, '_' и '-'."
            )

        self.labels = [str(label) if label is not None else "—" for label in (self.labels or [])]

    # ------------------------------------------------------------------
    # Данные
    # ------------------------------------------------------------------

    @property
    def has_data(self) -> bool:
        """Есть ли в серии осмысленные данные (для пустого состояния)."""
        return self._has_data()

    def _has_data(self) -> bool:
        """Проверка по умолчанию: хотя бы одно ненулевое значение."""
        values = list(iter_series_values(self.series))
        return bool(values) and any(value not in (None, 0) for value in values)

    def default_options(self) -> dict[str, Any]:
        """Опции ApexCharts по умолчанию для конкретного типа."""
        return {}

    def build_options(self) -> dict[str, Any]:
        """Сливает defaults типа с пользовательскими опциями."""
        return deep_merge(self.default_options(), self.options)

    # ------------------------------------------------------------------
    # Сериализация для шаблона и JS
    # ------------------------------------------------------------------

    @property
    def payload(self) -> dict[str, Any]:
        """Данные, которые получает JS-рендерер (один JSON на график)."""
        return {
            "type": str(self.type),
            "variant": self.variant,
            "series": self.series,
            "labels": self.labels,
            "options": self.build_options(),
            "palette": self.palette,
            "height": self.height,
            "unit": self.unit,
            "decimals": self.decimals,
            "format": self.format,
            "empty_message": self.empty_message,
            "error_message": "Не удалось построить график",
        }

    @property
    def aria_label(self) -> str:
        """Краткое описание графика для скринридеров."""
        parts = [self.title or "График"]
        if self.subtitle:
            parts.append(self.subtitle)
        if self.unit:
            parts.append(f"Единица измерения: {self.unit}")
        return ". ".join(parts)

    def as_dict(self) -> dict[str, Any]:
        """Плоское представление для шаблона ``charts/components/widget.html``."""
        return {
            "type": str(self.type),
            "variant": self.variant,
            "chart_id": self.chart_id,
            "payload_id": f"{self.chart_id}-data",
            "title": self.title,
            "subtitle": self.subtitle,
            "icon": self.icon,
            "height": self.height,
            "palette": self.palette,
            "unit": self.unit,
            "decimals": self.decimals,
            "card_border": self.card_border,
            "card_shadow": self.card_shadow,
            "card_class": self.card_class,
            "has_data": self.has_data,
            "empty_message": self.empty_message,
            "empty_hint": self.empty_hint,
            "empty_icon": self.empty_icon,
            "aria_label": self.aria_label,
            "payload": self.payload,
        }
