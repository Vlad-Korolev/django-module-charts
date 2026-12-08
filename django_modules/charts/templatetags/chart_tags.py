# django_modules/charts/templatetags/chart_tags.py
"""Теги подключения ресурсов и слотов графиков.

Использование::

    {% load chart_tags %}

    {% block extra_head %}
      {% chart_css %}
    {% endblock %}

    {% block js_app %}
      {% chart_js %}
    {% endblock %}

    {% chart_slot "card-chart-statuses" url height=280 %}
"""

from django import template
from django.templatetags.static import static
from django.utils.html import format_html

register = template.Library()


@register.simple_tag(takes_context=True)
def chart_css(context) -> str:
    """Подключает CSS ApexCharts и оформление графиков один раз на запрос."""
    if context.get("_charts_css_rendered"):
        return ""
    context["_charts_css_rendered"] = True
    return format_html(
        '<link href="{}" rel="stylesheet">\n<link href="{}" rel="stylesheet">',
        static("charts/apexcharts/css/apexcharts.css"),
        static("charts/css/charts.css"),
    )


@register.simple_tag(takes_context=True)
def chart_js(context) -> str:
    """Подключает ApexCharts и единый рендерер один раз на запрос."""
    if context.get("_charts_js_rendered"):
        return ""
    context["_charts_js_rendered"] = True
    return format_html(
        '<script src="{}"></script>\n<script src="{}"></script>',
        static("charts/apexcharts/js/apexcharts.min.js"),
        static("charts/js/core.js"),
    )


@register.inclusion_tag("charts/blocks/placeholder.html")
def chart_placeholder(height: int = 240) -> dict:
    """Скелетон загрузки графика."""
    return {"height": height}


@register.inclusion_tag("charts/blocks/slot.html")
def chart_slot(
    slot_id: str,
    url: str,
    height: int = 240,
    mode: str = "static",
    interval: int = 30,
    extra_class: str = "",
) -> dict:
    """Слот графика с HTMX-загрузкой.

    Слот — стабильная обёртка страницы: именно он хранит ``hx-get`` и
    ``hx-swap="innerHTML"``. Ответ (``charts/components/widget.html``) содержит только
    карточку, поэтому id слота не теряется после swap.

    Args:
        slot_id: DOM-id слота (стабильный, например ``card-chart-statuses``).
        url: URL эндпоинта, возвращающего ``charts/components/widget.html``.
        height: Высота скелетона и графика по умолчанию.
        mode: ``static`` — загрузка один раз; ``polling`` — периодическая.
        interval: Интервал polling в секундах (только для ``mode="polling"``).
        extra_class: Дополнительные классы слота.
    """
    return {
        "slot_id": slot_id,
        "url": url,
        "height": height,
        "mode": mode,
        "interval": interval,
        "extra_class": extra_class,
    }
