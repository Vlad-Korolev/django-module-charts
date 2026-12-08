# django_modules/charts/registry.py
"""Реестр типов графиков.

Реестр связывает человекочитаемый вариант (``bar``, ``donut``, ``heatmap``)
с классом конфигурации. Он используется в тестах, документации и в
инструментах, которым нужно перечислить поддерживаемые виды графиков.
Рендереру реестр не нужен: JS получает готовый тип ApexCharts в payload.
"""

from __future__ import annotations

from typing import Type

from .types import (
    AreaConfig,
    BarConfig,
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

CHART_CLASSES: tuple[type, ...] = (
    BarConfig,
    DonutConfig,
    PieConfig,
    LineConfig,
    AreaConfig,
    SparklineConfig,
    HeatmapConfig,
    RadialBarConfig,
    GaugeConfig,
    PolarAreaConfig,
    ScatterConfig,
    TreemapConfig,
)

#: ``variant -> класс конфигурации``.
CHART_TYPES: dict[str, Type] = {cls.variant: cls for cls in CHART_CLASSES}


def get_chart_class(variant: str) -> Type:
    """Возвращает класс конфигурации по варианту графика."""
    try:
        return CHART_TYPES[variant]
    except KeyError as exc:
        raise KeyError(
            f"Неизвестный вариант графика '{variant}'. Допустимо: {sorted(CHART_TYPES)}"
        ) from exc


__all__ = ["CHART_CLASSES", "CHART_TYPES", "get_chart_class"]
