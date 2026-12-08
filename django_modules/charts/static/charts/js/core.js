/**
 * core.js — единый рендерер графиков ApexCharts.
 *
 * Контракт с Python:
 *   payload = {
 *     type, variant, series, labels, options, palette, height,
 *     unit, decimals, format, empty_message, error_message
 *   }
 *
 * Python строит опции ApexCharts (тип, plotOptions, оси), JS добавляет
 * тему проекта, цвета палитры, форматтеры значений и жизненный цикл
 * (mount/destroy/resize, HTMX).
 *
 * Новый тип графика не требует изменений здесь: достаточно наследника
 * ChartConfig с валидными опциями ApexCharts.
 */
(function () {
    'use strict';

    const PALETTES = {
        balanced: ['#4f6bed', '#008f80', '#b87900', '#c94a6b', '#6d4bc7', '#0b8fa8', '#2f8f50', '#c96a2e', '#64748b', '#b4534b', '#a91db8', '#6f8a12'],
        emerald: ['#10b981', '#059669', '#34d399', '#0d9488', '#14b8a6', '#0f766e', '#06b6d4', '#0891b2', '#22d3ee', '#047857', '#2dd4bf', '#67e8f9'],
        indigo: ['#6366f1', '#4f46e5', '#818cf8', '#3b82f6', '#2563eb', '#60a5fa', '#8b5cf6', '#7c3aed', '#a78bfa', '#1d4ed8', '#0ea5e9', '#38bdf8'],
        warm: ['#f59e0b', '#f97316', '#ef4444', '#fbbf24', '#fb923c', '#dc2626', '#fcd34d', '#ea580c', '#fca5a5', '#eab308', '#fdba74', '#fecaca'],
        orchid: ['#ec4899', '#db2777', '#f472b6', '#d946ef', '#a21caf', '#e879f9', '#c026d3', '#f9a8d4', '#be185d', '#9d174d', '#86198f', '#fbcfe8'],
        stone: ['#78716c', '#57534e', '#a8a29e', '#44403c', '#d6d3d1', '#292524', '#e7e5e4', '#9ca3af', '#6b7280', '#4b5563', '#374151', '#1f2937'],
        night: ['#1e293b', '#0f172a', '#334155', '#475569', '#64748b', '#94a3b8', '#312e81', '#3730a3', '#4338ca', '#1e3a8a', '#1e40af', '#cbd5e1'],
    };

    const observers = new WeakMap();

    // ------------------------------------------------------------------
    // Тема
    // ------------------------------------------------------------------

    function cssVar(name, fallback) {
        const value = getComputedStyle(document.documentElement).getPropertyValue(name);
        return (value || '').trim() || fallback;
    }

    function surfaceColor() {
        const bodyColor = getComputedStyle(document.body).backgroundColor;
        if (bodyColor && bodyColor !== 'rgba(0, 0, 0, 0)' && bodyColor !== 'transparent') {
            return bodyColor;
        }
        return cssVar('--bs-body-bg', '#ffffff');
    }

    function palette(name) {
        return PALETTES[name] || PALETTES.balanced;
    }

    // ------------------------------------------------------------------
    // Опции
    // ------------------------------------------------------------------

    function deepMerge(base, override) {
        const result = Object.assign({}, base);
        Object.keys(override || {}).forEach(function (key) {
            const current = result[key];
            const value = override[key];
            if (
                current && typeof current === 'object' && !Array.isArray(current) &&
                value && typeof value === 'object' && !Array.isArray(value)
            ) {
                result[key] = deepMerge(current, value);
            } else {
                result[key] = value;
            }
        });
        return result;
    }

    function seriesColorCount(payload) {
        const series = payload.series || [];
        if (!series.length) return 1;

        if (payload.type === 'donut' || payload.type === 'pie' || payload.type === 'polarArea' || payload.type === 'radialBar') {
            return series.length;
        }
        if (payload.type === 'bar') {
            const distributed = payload.options && payload.options.plotOptions &&
                payload.options.plotOptions.bar && payload.options.plotOptions.bar.distributed;
            if (distributed && series[0] && Array.isArray(series[0].data)) return series[0].data.length || 1;
            return series.length;
        }
        if (series.every(function (item) { return item && typeof item === 'object' && Array.isArray(item.data); })) {
            return series.length;
        }
        return 1;
    }

    function getColors(payload) {
        const base = palette(payload.palette);
        const count = seriesColorCount(payload);
        const colors = [];
        for (let index = 0; index < count; index += 1) {
            colors.push(base[index % base.length]);
        }
        return colors;
    }

    function baseOptions(payload) {
        const reduced = window.matchMedia && window.matchMedia('(prefers-reduced-motion: reduce)').matches;
        const isDark = document.documentElement.dataset.theme === 'dark';

        return {
            chart: {
                type: payload.type,
                height: Number(payload.height) || 240,
                fontFamily: cssVar('--dm-font-sans', cssVar('--docbox-font-sans', "'Inter', system-ui, -apple-system, sans-serif")),
                foreColor: cssVar('--dm-ink-muted', cssVar('--docbox-ink-muted', cssVar('--bs-secondary-color', '#64748b'))),
                toolbar: { show: false },
                animations: { enabled: !reduced, easing: 'easeinout', speed: 500 },
                background: 'transparent',
                parentHeightOffset: 0,
            },
            colors: getColors(payload),
            series: payload.series || [],
            labels: payload.labels || [],
            dataLabels: { enabled: false },
            legend: { fontSize: '11px', itemMargin: { horizontal: 8, vertical: 4 } },
            grid: {
                borderColor: cssVar('--bs-border-color', 'rgba(148, 163, 184, 0.25)'),
                strokeDashArray: 4,
            },
            tooltip: { theme: isDark ? 'dark' : 'light', y: {} },
            states: { hover: { filter: { type: 'lighten', value: 0.08 } } },
        };
    }

    function applyTypeDefaults(options, payload) {
        if (payload.type === 'donut' || payload.type === 'pie') {
            options.stroke = options.stroke || {};
            if (!options.stroke.colors) options.stroke.colors = [surfaceColor()];
            if (options.stroke.width === undefined) options.stroke.width = 2;
        }
        if (payload.type === 'treemap' && options.dataLabels) {
            options.dataLabels.formatter = function (text) { return text; };
        }
    }

    function formatNumber(value, payload) {
        if (value === null || value === undefined || value === '') return '—';
        const number = Number(value);
        if (!Number.isFinite(number)) return String(value);

        const decimals = Number.isInteger(payload.decimals) ? payload.decimals : 0;
        const text = new Intl.NumberFormat('ru-RU', {
            maximumFractionDigits: decimals,
            minimumFractionDigits: 0,
        }).format(number);

        if ((payload.format || {}).value === 'percent') return text + '%';
        return payload.unit ? text + ' ' + payload.unit : text;
    }

    function formatAxis(value, payload) {
        const number = Number(value);
        if (!Number.isFinite(number)) return value;
        return new Intl.NumberFormat('ru-RU', {
            notation: 'compact',
            maximumFractionDigits: 1,
        }).format(number);
    }

    function applyFormatters(options, payload) {
        const format = payload.format || {};
        const formatValue = function (value) { return formatNumber(value, payload); };

        options.tooltip = options.tooltip || {};
        options.tooltip.y = options.tooltip.y || {};
        if (typeof options.tooltip.y.formatter !== 'function') {
            options.tooltip.y.formatter = formatValue;
        }
        if (format.x === 'number') {
            options.tooltip.x = options.tooltip.x || {};
            if (typeof options.tooltip.x.formatter !== 'function') {
                options.tooltip.x.formatter = formatValue;
            }
        }

        const horizontalBar = payload.type === 'bar' && payload.options &&
            payload.options.plotOptions && payload.options.plotOptions.bar &&
            payload.options.plotOptions.bar.horizontal;

        if (format.axis && format.axis !== 'none' && !horizontalBar) {
            options.yaxis = options.yaxis || {};
            options.yaxis.labels = options.yaxis.labels || {};
            if (typeof options.yaxis.labels.formatter !== 'function') {
                options.yaxis.labels.formatter = function (value) { return formatAxis(value, payload); };
            }
        }

        if (horizontalBar) {
            options.xaxis = options.xaxis || {};
            options.xaxis.labels = options.xaxis.labels || {};
            if (typeof options.xaxis.labels.formatter !== 'function') {
                options.xaxis.labels.formatter = function (value) { return formatAxis(value, payload); };
            }
        }

        const radial = options.plotOptions && options.plotOptions.radialBar;
        if (radial && radial.dataLabels && radial.dataLabels.value &&
            typeof radial.dataLabels.value.formatter !== 'function') {
            radial.dataLabels.value.formatter = formatValue;
        }

        if (options.dataLabels && options.dataLabels.enabled &&
            payload.type !== 'treemap' && typeof options.dataLabels.formatter !== 'function') {
            options.dataLabels.formatter = function (value) {
                return typeof value === 'number' ? formatValue(value) : value;
            };
        }

        if (payload.type === 'donut' || payload.type === 'pie') {
            const total = (payload.series || []).reduce(function (sum, value) {
                return sum + (Number(value) || 0);
            }, 0);
            const donut = options.plotOptions && options.plotOptions.pie && options.plotOptions.pie.donut;
            if (donut && donut.labels && donut.labels.total && donut.labels.total.show) {
                donut.labels.total.formatter = function () { return formatValue(total); };
            }
        }
    }

    function buildOptions(payload) {
        const options = deepMerge(baseOptions(payload), payload.options || {});
        options.chart = options.chart || {};
        options.chart.type = payload.type;
        options.chart.height = Number(payload.height) || options.chart.height || 240;
        applyTypeDefaults(options, payload);
        applyFormatters(options, payload);
        return options;
    }

    // ------------------------------------------------------------------
    // Жизненный цикл
    // ------------------------------------------------------------------

    function destroy(el) {
        if (!el) return;

        const chart = el.__chart;
        if (chart && typeof chart.destroy === 'function') {
            try {
                chart.destroy();
            } catch (error) {
                console.error('Charts: destroy error', error);
            }
        }
        delete el.__chart;

        const observer = observers.get(el);
        if (observer) {
            observer.disconnect();
            observers.delete(el);
        }
        delete el.dataset.chartState;
    }

    function fail(el, message) {
        destroy(el);

        const box = document.createElement('div');
        box.className = 'chart-empty chart-empty--error';
        box.textContent = message || 'Не удалось построить график';
        el.replaceChildren(box);
        el.dataset.chartState = 'error';
    }

    function observeResize(el, chart) {
        if (typeof ResizeObserver === 'undefined') return;

        let frame = 0;
        let lastWidth = el.clientWidth;
        const observer = new ResizeObserver(function (entries) {
            const width = entries[0] && entries[0].contentRect ? entries[0].contentRect.width : 0;
            if (!width || Math.abs(width - lastWidth) < 2) return;

            lastWidth = width;
            cancelAnimationFrame(frame);
            frame = requestAnimationFrame(function () {
                try {
                    chart.resize();
                } catch (error) {
                    console.error('Charts: resize error', error);
                }
            });
        });

        observer.observe(el);
        observers.set(el, observer);
    }

    function mount(el) {
        if (!el || el.dataset.chartState === 'ready' || el.dataset.chartState === 'loading') return;
        el.dataset.chartState = 'loading';

        const payloadNode = el.dataset.payloadId
            ? document.getElementById(el.dataset.payloadId)
            : null;
        if (!payloadNode) {
            fail(el, 'Данные графика не найдены');
            return;
        }

        let payload;
        try {
            payload = JSON.parse(payloadNode.textContent || '');
        } catch (error) {
            console.error('Charts: invalid payload', error);
            fail(el, 'Некорректные данные графика');
            return;
        }

        if (!window.ApexCharts) {
            fail(el, 'Библиотека графиков не загружена');
            return;
        }

        let chart;
        try {
            chart = new window.ApexCharts(el, buildOptions(payload));
            el.__chart = chart;
            const rendering = chart.render();
            if (rendering && typeof rendering.catch === 'function') {
                rendering.catch(function (error) {
                    console.error('Charts: render error', error);
                    fail(el, payload.error_message || 'Не удалось построить график');
                });
            }
        } catch (error) {
            console.error('Charts: render error', error);
            fail(el, payload.error_message || 'Не удалось построить график');
            return;
        }

        el.dataset.chartState = 'ready';
        observeResize(el, chart);
    }

    function destroyTree(root) {
        if (!root) return;
        if (root.nodeType === 1 && root.matches && root.matches('[data-chart]')) {
            destroy(root);
        }
        if (root.querySelectorAll) {
            root.querySelectorAll('[data-chart]').forEach(destroy);
        }
    }

    function mountAll(root) {
        if (!root) return;
        if (root !== document && root.nodeType === 1 && root.matches && root.matches('[data-chart]')) {
            mount(root);
        }
        if (root.querySelectorAll) {
            root.querySelectorAll('[data-chart]').forEach(mount);
        }
    }

    // HTMX: перед удалением узла уничтожаем графики (включая сам узел),
    // после вставки — инициализируем новые. Слушатели на document, чтобы
    // не зависеть от наличия document.body в момент загрузки скрипта.
    document.addEventListener('htmx:beforeCleanupElement', function (event) {
        destroyTree(event.target);
    });
    document.addEventListener('htmx:afterSettle', function (event) {
        mountAll(event.target);
    });
    // Смена темы: пересоздаём графики, чтобы подхватить цвета и шрифт.
    // dm:themechange — событие библиотеки; docbox:themechange оставлено
    // для совместимости с проектом «Документы».
    function refreshTheme() {
        destroyTree(document);
        mountAll(document);
    }
    document.addEventListener('dm:themechange', refreshTheme);
    document.addEventListener('docbox:themechange', refreshTheme);

    if (document.readyState === 'loading') {
        document.addEventListener('DOMContentLoaded', function () { mountAll(document); });
    } else {
        mountAll(document);
    }

    window.ChartsCore = {
        buildOptions: buildOptions,
        destroy: destroy,
        destroyTree: destroyTree,
        formatValue: formatNumber,
        getColors: getColors,
        mount: mount,
        mountAll: mountAll,
        palettes: PALETTES,
        refreshTheme: refreshTheme,
    };
})();
