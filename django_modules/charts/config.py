# django_modules/charts/config.py
"""Публичный API расширения charts.

Модуль сохранён как фасад для обратной совместимости: существующие вьюхи
импортируют ``DonutConfig``/``BarsConfig`` из ``django_modules.charts.config``.
Новые типы добавляются в :mod:`django_modules.charts.types`.
"""

from .base import (
    CHART_ID_RE,
    DEFAULT_ICONS,
    PALETTES,
    ChartConfig,
    ChartType,
    deep_merge,
    normalize_points,
    normalize_series,
    to_json_number,
)
from .registry import CHART_CLASSES, CHART_TYPES, get_chart_class
from .types import (
    AreaConfig,
    BarConfig,
    BarsConfig,
    DonutConfig,
    GaugeConfig,
    HeatmapConfig,
    LineConfig,
    PieConfig,
    PolarAreaConfig,
    RadialBarConfig,
    ScatterConfig,
    SparklineConfig,
    TreemapConfig,
)

__all__ = [
    "AreaConfig",
    "BarConfig",
    "BarsConfig",
    "CHART_CLASSES",
    "CHART_ID_RE",
    "CHART_TYPES",
    "ChartConfig",
    "ChartType",
    "DEFAULT_ICONS",
    "DonutConfig",
    "GaugeConfig",
    "HeatmapConfig",
    "LineConfig",
    "PALETTES",
    "PieConfig",
    "PolarAreaConfig",
    "RadialBarConfig",
    "ScatterConfig",
    "SparklineConfig",
    "TreemapConfig",
    "deep_merge",
    "get_chart_class",
    "normalize_points",
    "normalize_series",
    "to_json_number",
]
