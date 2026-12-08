# django_modules/charts/types.py
"""Конкретные типы графиков ApexCharts.

Каждый класс описывает форму данных и опции конкретного типа. Рендерер
(``static/charts/js/core.js``) получает готовый ``options`` и тип, поэтому
новый график не требует нового JS-файла или шаблона.

Пример добавления типа::

    @dataclass(kw_only=True)
    class RadarConfig(ChartConfig):
        type: ClassVar[str] = ChartType.RADAR
        variant: ClassVar[str] = "radar"

        def default_options(self) -> dict:
            return {"xaxis": {"categories": self.labels}}
"""

from __future__ import annotations

from dataclasses import dataclass, field
from typing import Any, ClassVar

from .base import (
    ChartConfig,
    ChartType,
    deep_merge,
    iter_series_values,
    normalize_points,
    normalize_series,
    to_json_number,
)


# ---------------------------------------------------------------------------
# Столбцы
# ---------------------------------------------------------------------------


@dataclass(kw_only=True)
class BarConfig(ChartConfig):
    """Столбчатая диаграмма (обычная, горизонтальная, стековая)."""

    type: ClassVar[str] = ChartType.BAR
    variant: ClassVar[str] = "bar"
    default_height: ClassVar[int] = 260

    format: dict[str, str] = field(default_factory=lambda: {"value": "number", "axis": "number"})
    series_name: str = "Количество"
    horizontal: bool = False
    stacked: bool = False
    distributed: bool = False

    def __post_init__(self) -> None:
        super().__post_init__()
        self._multi = bool(self.series) and all(isinstance(item, dict) for item in self.series)
        self.series = normalize_series(self.series, self.series_name)
        self._validate_lengths()

    @property
    def _is_multi(self) -> bool:
        return getattr(self, "_multi", False)

    def _validate_lengths(self) -> None:
        for item in self.series:
            data = item.get("data", [])
            if self.labels and len(data) != len(self.labels):
                raise ValueError(
                    f"{type(self).__name__}: количество labels ({len(self.labels)}) "
                    f"не совпадает с длиной серии ({len(data)})."
                )

    def default_options(self) -> dict[str, Any]:
        options: dict[str, Any] = {
            "plotOptions": {
                "bar": {
                    "horizontal": self.horizontal,
                    "borderRadius": 4,
                    "columnWidth": "55%",
                    "barHeight": "60%",
                }
            },
            "xaxis": {"categories": self.labels, "labels": {"style": {"fontSize": "11px"}}},
            "legend": {"show": self._is_multi},
            "dataLabels": {"enabled": False},
        }
        if self.stacked:
            options["chart"] = {"stacked": True}
        if self.distributed and not self._is_multi:
            options["plotOptions"]["bar"]["distributed"] = True
        return options


#: Совместимость со старым названием.
BarsConfig = BarConfig


# ---------------------------------------------------------------------------
# Круг / пончик
# ---------------------------------------------------------------------------


@dataclass(kw_only=True)
class DonutConfig(ChartConfig):
    """Круговая диаграмма-пончик."""

    type: ClassVar[str] = ChartType.DONUT
    variant: ClassVar[str] = "donut"
    default_height: ClassVar[int] = 260

    format: dict[str, str] = field(default_factory=lambda: {"value": "number", "total": "number"})
    hole: str = "65%"
    show_total: bool = True

    def __post_init__(self) -> None:
        super().__post_init__()
        self.series = [to_json_number(value) for value in self.series]
        if self.series and not self.labels:
            raise ValueError(f"{type(self).__name__}: для круговой диаграммы обязательны labels.")
        if self.labels and len(self.labels) != len(self.series):
            raise ValueError(
                f"{type(self).__name__}: количество labels ({len(self.labels)}) "
                f"не совпадает с длиной серии ({len(self.series)})."
            )

    def default_options(self) -> dict[str, Any]:
        return {
            "plotOptions": {
                "pie": {
                    "donut": {
                        "size": self.hole,
                        "labels": {
                            "show": True,
                            "name": {"show": True, "fontSize": "12px", "offsetY": -4},
                            "value": {"show": True, "fontSize": "15px", "fontWeight": "bold"},
                            "total": {
                                "show": self.show_total,
                                "showAlways": True,
                                "label": "Всего",
                                "fontSize": "11px",
                            },
                        },
                    }
                }
            },
            "legend": {
                "show": True,
                "position": "bottom",
                "fontSize": "11px",
                "itemMargin": {"horizontal": 10, "vertical": 4},
            },
            "dataLabels": {"enabled": False},
        }


@dataclass(kw_only=True)
class PieConfig(DonutConfig):
    """Круговая диаграмма без внутреннего отверстия."""

    type: ClassVar[str] = ChartType.PIE
    variant: ClassVar[str] = "pie"
    hole: str = "0%"
    show_total: bool = False


# ---------------------------------------------------------------------------
# Линии и области
# ---------------------------------------------------------------------------


@dataclass(kw_only=True)
class LineConfig(ChartConfig):
    """Линейный график."""

    type: ClassVar[str] = ChartType.LINE
    variant: ClassVar[str] = "line"
    default_height: ClassVar[int] = 280

    format: dict[str, str] = field(default_factory=lambda: {"value": "number", "axis": "number"})
    series_name: str = "Значение"
    smooth: bool = True
    stacked: bool = False
    show_markers: bool = False

    def __post_init__(self) -> None:
        super().__post_init__()
        self._multi = bool(self.series) and all(isinstance(item, dict) for item in self.series)
        self.series = normalize_series(self.series, self.series_name)
        for item in self.series:
            data = item.get("data", [])
            if self.labels and len(data) != len(self.labels):
                raise ValueError(
                    f"{type(self).__name__}: количество labels ({len(self.labels)}) "
                    f"не совпадает с длиной серии ({len(data)})."
                )

    @property
    def _is_multi(self) -> bool:
        return getattr(self, "_multi", False)

    def default_options(self) -> dict[str, Any]:
        options: dict[str, Any] = {
            "stroke": {"width": 2.5, "curve": "smooth" if self.smooth else "straight"},
            "markers": {"size": 0, "hover": {"size": 4}},
            "xaxis": {"categories": self.labels, "labels": {"style": {"fontSize": "11px"}}},
            "legend": {"show": self._is_multi},
            "dataLabels": {"enabled": False},
        }
        if self.stacked:
            options["chart"] = {"stacked": True}
        if self.show_markers:
            options["markers"] = {"size": 3, "hover": {"size": 5}}
        return options


@dataclass(kw_only=True)
class AreaConfig(LineConfig):
    """График с заливкой области."""

    type: ClassVar[str] = ChartType.AREA
    variant: ClassVar[str] = "area"
    opacity: float = 0.35

    def __post_init__(self) -> None:
        super().__post_init__()
        if not 0 <= self.opacity <= 1:
            raise ValueError(f"{type(self).__name__}: opacity должен быть от 0 до 1.")

    def default_options(self) -> dict[str, Any]:
        options = super().default_options()
        options["fill"] = {
            "type": "gradient",
            "gradient": {
                "shadeIntensity": 0.6,
                "opacityFrom": self.opacity,
                "opacityTo": 0.05,
                "stops": [0, 90],
            },
        }
        return options


@dataclass(kw_only=True)
class SparklineConfig(LineConfig):
    """Мини-график без осей — для карточек KPI."""

    type: ClassVar[str] = ChartType.LINE
    variant: ClassVar[str] = "sparkline"
    default_height: ClassVar[int] = 90

    def default_options(self) -> dict[str, Any]:
        options = super().default_options()
        options.update(
            {
                "chart": {"sparkline": {"enabled": True}},
                "xaxis": {"labels": {"show": False}},
                "yaxis": {"show": False},
                "grid": {"show": False},
                "legend": {"show": False},
                "stroke": {"width": 2, "curve": "smooth"},
                "tooltip": {"enabled": True},
            }
        )
        return options


# ---------------------------------------------------------------------------
# Heatmap / точечные / дерево
# ---------------------------------------------------------------------------


@dataclass(kw_only=True)
class HeatmapConfig(ChartConfig):
    """Тепловая карта: матрица «строка × колонка»."""

    type: ClassVar[str] = ChartType.HEATMAP
    variant: ClassVar[str] = "heatmap"
    default_height: ClassVar[int] = 340

    format: dict[str, str] = field(default_factory=lambda: {"value": "number"})

    def __post_init__(self) -> None:
        super().__post_init__()
        self.series = normalize_points(self.series)

    def _has_data(self) -> bool:
        return any(value not in (None, 0) for value in iter_series_values(self.series))

    def default_options(self) -> dict[str, Any]:
        return {
            "plotOptions": {
                "heatmap": {
                    "radius": 3,
                    "enableShades": True,
                    "shadeIntensity": 0.6,
                }
            },
            "dataLabels": {"enabled": False},
            "xaxis": {"labels": {"style": {"fontSize": "10px"}}},
            "yaxis": {"labels": {"style": {"fontSize": "11px"}}},
            "legend": {"show": False},
            "grid": {"show": False},
            "stroke": {"width": 1, "colors": ["transparent"]},
        }


@dataclass(kw_only=True)
class ScatterConfig(ChartConfig):
    """Точечная диаграмма (x/y)."""

    type: ClassVar[str] = ChartType.SCATTER
    variant: ClassVar[str] = "scatter"
    default_height: ClassVar[int] = 300

    format: dict[str, str] = field(default_factory=lambda: {"value": "number", "x": "number"})
    x_title: str = ""
    y_title: str = ""

    def __post_init__(self) -> None:
        super().__post_init__()
        self.series = normalize_points(self.series)

    def default_options(self) -> dict[str, Any]:
        return {
            "chart": {"zoom": {"enabled": False}},
            "markers": {"size": 4, "strokeWidth": 2},
            "xaxis": {
                "title": {"text": self.x_title},
                "tickAmount": 5,
                "labels": {"style": {"fontSize": "11px"}},
            },
            "yaxis": {"title": {"text": self.y_title}},
            "legend": {"show": len(self.series) > 1},
            "dataLabels": {"enabled": False},
        }


@dataclass(kw_only=True)
class TreemapConfig(ChartConfig):
    """Древовидная карта (иерархия площадей)."""

    type: ClassVar[str] = ChartType.TREEMAP
    variant: ClassVar[str] = "treemap"
    default_height: ClassVar[int] = 320

    format: dict[str, str] = field(default_factory=lambda: {"value": "number"})

    def __post_init__(self) -> None:
        super().__post_init__()
        self.series = normalize_points(self.series)

    def default_options(self) -> dict[str, Any]:
        return {
            "plotOptions": {
                "treemap": {
                    "enableShades": True,
                    "shadeIntensity": 0.6,
                    "distributed": True,
                    "borderRadius": 4,
                }
            },
            "dataLabels": {"enabled": True},
            "stroke": {"width": 2},
            "legend": {"show": False},
        }


# ---------------------------------------------------------------------------
# Радиальные графики
# ---------------------------------------------------------------------------


@dataclass(kw_only=True)
class RadialBarConfig(ChartConfig):
    """Радиальные полосы (прогресс/заполненность)."""

    type: ClassVar[str] = ChartType.RADIAL_BAR
    variant: ClassVar[str] = "radial-bar"
    default_height: ClassVar[int] = 260

    format: dict[str, str] = field(default_factory=lambda: {"value": "percent"})
    hole: str = "60%"
    show_total: bool = False

    def __post_init__(self) -> None:
        super().__post_init__()
        self.series = [to_json_number(value) for value in self.series]
        if self.labels and len(self.labels) != len(self.series):
            raise ValueError(
                f"{type(self).__name__}: количество labels ({len(self.labels)}) "
                f"не совпадает с длиной серии ({len(self.series)})."
            )

    def _has_data(self) -> bool:
        # 0% — валидное значение, поэтому проверяем только наличие серии.
        return bool(self.series)

    def default_options(self) -> dict[str, Any]:
        return {
            "plotOptions": {
                "radialBar": {
                    "hollow": {"size": self.hole},
                    "dataLabels": {
                        "name": {"show": bool(self.labels), "fontSize": "12px"},
                        "value": {"show": True, "fontSize": "18px", "fontWeight": "bold"},
                        "total": {"show": self.show_total},
                    },
                }
            },
            "legend": {"show": len(self.series) > 1, "position": "bottom"},
            "stroke": {"lineCap": "round"},
            "dataLabels": {"enabled": False},
        }


@dataclass(kw_only=True)
class GaugeConfig(ChartConfig):
    """Стрелочный индикатор на основе radialBar."""

    type: ClassVar[str] = ChartType.RADIAL_BAR
    variant: ClassVar[str] = "gauge"
    default_height: ClassVar[int] = 240

    format: dict[str, str] = field(default_factory=lambda: {"value": "percent"})
    value: float | None = None
    max_value: float = 100.0
    label: str = ""
    hole: str = "70%"

    def __post_init__(self) -> None:
        super().__post_init__()
        if self.max_value <= 0:
            raise ValueError(f"{type(self).__name__}: max_value должен быть больше нуля.")
        if self.value is None:
            self.series = []
            return
        if self.value < 0:
            raise ValueError(f"{type(self).__name__}: value не может быть отрицательным.")

        percent = min(float(self.value) / float(self.max_value) * 100, 100.0)
        self.series = [round(percent, 2)]
        self.labels = [self.label or self.title or "Значение"]

    def _has_data(self) -> bool:
        return self.value is not None

    def default_options(self) -> dict[str, Any]:
        return {
            "plotOptions": {
                "radialBar": {
                    "startAngle": -120,
                    "endAngle": 120,
                    "hollow": {"size": self.hole},
                    "dataLabels": {
                        "name": {"show": bool(self.label), "fontSize": "12px", "offsetY": 20},
                        "value": {"show": True, "fontSize": "26px", "fontWeight": "bold", "offsetY": -12},
                        "total": {"show": False},
                    },
                }
            },
            "labels": self.labels,
            "legend": {"show": False},
            "stroke": {"lineCap": "round"},
        }


@dataclass(kw_only=True)
class PolarAreaConfig(ChartConfig):
    """Полярная диаграмма с равными углами."""

    type: ClassVar[str] = ChartType.POLAR_AREA
    variant: ClassVar[str] = "polar-area"
    default_height: ClassVar[int] = 280

    format: dict[str, str] = field(default_factory=lambda: {"value": "number"})

    def __post_init__(self) -> None:
        super().__post_init__()
        self.series = [to_json_number(value) for value in self.series]
        if self.labels and len(self.labels) != len(self.series):
            raise ValueError(
                f"{type(self).__name__}: количество labels ({len(self.labels)}) "
                f"не совпадает с длиной серии ({len(self.series)})."
            )

    def default_options(self) -> dict[str, Any]:
        return {
            "plotOptions": {
                "polarArea": {
                    "rings": {"strokeWidth": 1},
                    "spokes": {"strokeWidth": 1},
                }
            },
            "legend": {"show": True, "position": "bottom"},
            "yaxis": {"show": False},
            "stroke": {"width": 2},
            "dataLabels": {"enabled": False},
        }


__all__ = [
    "AreaConfig",
    "BarConfig",
    "BarsConfig",
    "DonutConfig",
    "GaugeConfig",
    "HeatmapConfig",
    "LineConfig",
    "PieConfig",
    "PolarAreaConfig",
    "RadialBarConfig",
    "ScatterConfig",
    "SparklineConfig",
    "TreemapConfig",
]
