"""Тесты расширения charts: конфигурации, payload и шаблоны."""

import json
import re
from decimal import Decimal

import pytest
from django.template.loader import render_to_string

from django_modules.charts import (
    AreaConfig,
    BarConfig,
    DonutConfig,
    GaugeConfig,
    HeatmapConfig,
    LineConfig,
    PALETTES,
    PieConfig,
    RadialBarConfig,
    ScatterConfig,
    TreemapConfig,
    deep_merge,
    get_chart_class,
)


def test_bar_payload_contract():
    chart = BarConfig(
        title="Места",
        labels=["A", "B"],
        series=[1, 2],
        unit="мест",
        chart_id="chart-test",
    )
    data = chart.as_dict()

    assert data["type"] == "bar"
    assert data["variant"] == "bar"
    assert data["chart_id"] == "chart-test"
    assert data["payload_id"] == "chart-test-data"
    assert data["has_data"] is True
    assert data["card_border"] is True

    payload = data["payload"]
    assert payload["series"] == [{"name": "Количество", "data": [1, 2]}]
    assert payload["labels"] == ["A", "B"]
    assert payload["unit"] == "мест"
    assert payload["format"] == {"value": "number", "axis": "number"}
    assert payload["options"]["plotOptions"]["bar"]["horizontal"] is False


def test_bar_normalizes_decimal():
    chart = BarConfig(labels=["A", "B"], series=[Decimal("1.5"), Decimal("2")])
    assert chart.payload["series"] == [{"name": "Количество", "data": [1.5, 2]}]


def test_bar_empty_values():
    assert BarConfig(series=[0, 0]).has_data is False
    assert BarConfig(series=[]).has_data is False
    assert BarConfig(series=[0, 1]).has_data is True


def test_bar_validates_labels_length_and_palette():
    with pytest.raises(ValueError, match="labels"):
        BarConfig(labels=["A"], series=[1, 2])

    with pytest.raises(ValueError, match="палитра"):
        BarConfig(palette="missing")

    with pytest.raises(ValueError, match="height"):
        BarConfig(height=10)

    assert "emerald" in PALETTES
    assert "balanced" in PALETTES


def test_donut_requires_labels_and_matching_length():
    with pytest.raises(ValueError, match="labels"):
        DonutConfig(series=[1])

    with pytest.raises(ValueError, match="labels"):
        DonutConfig(labels=["A"], series=[1, 2])

    chart = DonutConfig(labels=["A", "B"], series=[1, 2], unit="шт")
    assert chart.has_data is True
    assert (
        chart.payload["options"]["plotOptions"]["pie"]["donut"]["labels"]["total"]["show"]
        is True
    )
    assert PieConfig(labels=["A"], series=[1]).payload["type"] == "pie"


def test_gauge_converts_to_percent():
    chart = GaugeConfig(value=25, max_value=50, label="Занято")
    assert chart.series == [50.0]
    assert chart.labels == ["Занято"]
    assert chart.has_data is True
    assert chart.payload["format"]["value"] == "percent"

    empty = GaugeConfig()
    assert empty.has_data is False

    with pytest.raises(ValueError, match="max_value"):
        GaugeConfig(value=1, max_value=0)


def test_heatmap_and_points_validation():
    chart = HeatmapConfig(
        labels=["X", "Y"],
        series=[{"name": "row", "data": [{"x": "X", "y": 1}, {"x": "Y", "y": 0}]}],
    )
    assert chart.has_data is True
    assert chart.payload["series"][0]["data"][0] == {"x": "X", "y": 1}

    assert (
        HeatmapConfig(series=[{"name": "row", "data": [{"x": "X", "y": 0}]}]).has_data
        is False
    )

    with pytest.raises(TypeError):
        HeatmapConfig(series=[1, 2, 3])


def test_treemap_and_scatter_accept_points():
    treemap = TreemapConfig(series=[{"data": [{"x": "A", "y": 2}]}])
    assert treemap.has_data is True

    scatter = ScatterConfig(series=[{"name": "s", "data": [{"x": 1, "y": 2}]}])
    assert scatter.has_data is True
    assert scatter.payload["options"]["xaxis"]["title"]["text"] == ""


def test_line_and_area_options():
    line = LineConfig(labels=["A", "B"], series=[1, 2])
    assert line.payload["options"]["stroke"]["curve"] == "smooth"
    assert line.payload["options"]["xaxis"]["categories"] == ["A", "B"]

    area = AreaConfig(labels=["A", "B"], series=[1, 2], opacity=0.5)
    assert area.payload["options"]["fill"]["gradient"]["opacityFrom"] == 0.5


def test_radial_bar_allows_zero():
    chart = RadialBarConfig(labels=["A"], series=[0])
    assert chart.has_data is True


def test_deep_merge_keeps_nested_defaults():
    merged = deep_merge(
        {"plotOptions": {"bar": {"horizontal": False, "borderRadius": 4}}},
        {"plotOptions": {"bar": {"horizontal": True}}},
    )
    assert merged["plotOptions"]["bar"]["horizontal"] is True
    assert merged["plotOptions"]["bar"]["borderRadius"] == 4


def test_registry_exposes_all_variants():
    assert get_chart_class("bar") is BarConfig
    assert get_chart_class("donut").variant == "donut"
    assert get_chart_class("heatmap").variant == "heatmap"

    with pytest.raises(KeyError):
        get_chart_class("missing")


def test_payload_is_json_serializable():
    chart = BarConfig(
        title="T",
        labels=["A"],
        series=[Decimal("1.5")],
        options={"tooltip": {"enabled": True}},
    )
    dumped = json.dumps(chart.payload)
    assert "1.5" in dumped
    assert '"type": "bar"' in dumped


# ── Шаблоны ─────────────────────────────────────────────────────


def _payload_from_html(html):
    match = re.search(
        r'<script id="(?P<id>[^"]+-data)" type="application/json">(?P<data>.*?)</script>',
        html,
        re.DOTALL,
    )
    assert match, html
    return match.group("id"), json.loads(match.group("data"))


def test_widget_renders_mount_payload_and_no_boolean_class():
    chart = DonutConfig(
        title="Типы", labels=["A", "B"], series=[1, 2], chart_id="chart-widget"
    )
    html = render_to_string("charts/components/widget.html", {"chart": chart.as_dict()})

    assert 'id="chart-widget"' in html
    assert "data-chart" in html
    assert 'data-chart-type="donut"' in html
    assert 'role="img"' in html
    assert "card True" not in html
    assert "shadow-sm border" in html

    payload_id, payload = _payload_from_html(html)
    assert payload_id == "chart-widget-data"
    assert payload["type"] == "donut"
    assert payload["series"] == [1, 2]


def test_widget_renders_empty_state():
    chart = BarConfig(title="Пусто", labels=["A"], series=[0], chart_id="chart-empty")
    html = render_to_string("charts/components/widget.html", {"chart": chart.as_dict()})

    assert "data-chart" not in html
    assert "application/json" not in html
    assert "Нет данных" in html
    assert "bi-inbox" in html


def test_widget_without_border():
    chart = BarConfig(series=[1], labels=["A"], card_border=False, card_class="custom")
    html = render_to_string("charts/components/widget.html", {"chart": chart.as_dict()})
    assert "card h-100 shadow-sm custom" in html


def test_chart_slot_keeps_stable_id_and_uses_inner_swap():
    html = render_to_string(
        "charts/blocks/slot.html",
        {
            "slot_id": "card-chart-x",
            "url": "/chart/x/",
            "height": 280,
            "mode": "static",
            "interval": 30,
            "extra_class": "",
        },
    )
    assert 'id="card-chart-x"' in html
    assert 'hx-get="/chart/x/"' in html
    assert 'hx-swap="innerHTML"' in html
    assert "chart-skeleton" in html
    assert "height: 280px" in html
    assert "load once" in html


def test_chart_slot_polling_trigger():
    html = render_to_string(
        "charts/blocks/slot.html",
        {
            "slot_id": "card-chart-y",
            "url": "/chart/y/",
            "height": 240,
            "mode": "polling",
            "interval": 15,
            "extra_class": "",
        },
    )
    assert "every 15s" in html
    assert "load once" in html
