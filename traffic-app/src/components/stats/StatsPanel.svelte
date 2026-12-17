<script>
    import { onMount, createEventDispatcher } from "svelte";
    import { fade } from "../../utils/motion.js";
    import { formatIncidentType } from "../../utils/incidentAppearance.js";
    import { formatDateTime, formatNumber, t } from "../../utils/i18n.js";

    import { classifyActivity } from "../../utils/activityStatus.js";

    const dispatch = createEventDispatcher();
    export let eventsToday = 0;
    export let eventsLastHour = 0;
    export let eventsActive = 0;
    export let totalIncidents = 0;
    export let timeFilter = "day";
    // The period the supplied data describes. It lags `timeFilter` while the
    // next period's request is in flight, so the chart never reshapes one
    // period's buckets under another period's labels.
    export let dataPeriod = null;
    // True while the data on screen is not yet for the selected period/source.
    export let pending = false;
    $: period = dataPeriod || timeFilter;
    export let hourlyData = [];
    export let previousPeriodData = null;
    export let incidentsByType = {};
    export let topLocations = {};
    export let selectedTypes = new Set();
    export let selectedLocations = new Set();
    export let historicalCurrentHourAverage = null;
    export let historicalHourSampleCount = 0;
    export let referenceTime = "";

    function parseReferenceTime(value) {
        const fallback = new Date();
        if (!value) return fallback;

        const parsed = new Date(value);
        return Number.isNaN(parsed.getTime()) ? fallback : parsed;
    }

    let currentTime = parseReferenceTime(referenceTime);
    let hoveredIndex = null;

    $: expectedBucketCount =
        period === "day"
            ? 24
            : period === "week"
              ? 7
              : period === "month"
                ? 30
                : 12;
    $: chartData = normalizeChartData(hourlyData, expectedBucketCount);
    // An absent or incomplete comparison is unknown, not zero activity.
    $: comparisonData = Array.isArray(previousPeriodData) &&
        previousPeriodData.length === expectedBucketCount &&
        previousPeriodData.every(value => Number.isFinite(value) && value >= 0)
            ? previousPeriodData : [];
    $: hasComparison = comparisonData.length === expectedBucketCount;
    $: currentPeriodLabel = t({
        day: "diagnostics.current24Hours", week: "diagnostics.current7Days",
        month: "diagnostics.current30Days", year: "diagnostics.current12Months",
    }[period]);
    $: previousPeriodLabel = t({
        day: "diagnostics.previousWeek24Hours", week: "diagnostics.previous7Days",
        month: "diagnostics.previous30Days", year: "diagnostics.previous12Months",
    }[period]);
    $: unavailableLabel = t(period === "day" ? "diagnostics.previousWeekUnavailable" : "diagnostics.previousPeriodUnavailable");
    $: typeEntries = Object.entries(incidentsByType);
    $: locationEntries = Object.entries(topLocations);
    $: maxTypeCount = Math.max(...typeEntries.map(([, count]) => count), 1);
    $: maxLocationCount = Math.max(...locationEntries.map(([, count]) => count), 1);

    // Div-based chart computations
    $: maxValue = Math.max(0, ...chartData, ...comparisonData);
    $: yMax = Math.max(maxValue * 1.15, 10);

    $: activityStatus = classifyActivity({
        current: eventsLastHour,
        average: historicalCurrentHourAverage,
        sampleCount: historicalHourSampleCount,
        hasData: Array.isArray(hourlyData) && hourlyData.length > 0,
    });
    $: statusColor = {
        highActivity: "var(--error-color)",
        elevatedIncidents: "var(--accent-warning)",
        lightIncidents: "var(--text-muted)",
        nominal: "var(--accent-success)",
    }[activityStatus] || "var(--text-muted)";
    // Update currentTime every minute
    onMount(() => {
        const interval = setInterval(() => {
            currentTime = new Date(currentTime.getTime() + 60000);
        }, 60000);

        return () => {
            clearInterval(interval);
        };
    });

    $: if (referenceTime) {
        currentTime = parseReferenceTime(referenceTime);
    }

    $: sectionTitle =
        period === "day"
            ? t("diagnostics.activity24Hours")
            : period === "week"
              ? t("diagnostics.activity7Days")
              : period === "month"
                ? t("diagnostics.activity30Days")
                : t("diagnostics.yearlyActivity");

    $: chartLabels =
        period === "day"
            ? Array.from({ length: 24 }, (_, i) => {
                  const time = new Date(
                      currentTime.getTime() - (23 - i) * 60 * 60 * 1000,
                  );
                  return formatDateTime(time, {
                      hour: "numeric",
                  });
              })
            : period === "week"
              ? Array.from({ length: 7 }, (_, i) => {
                    const date = new Date(currentTime);
                    date.setDate(date.getDate() - (6 - i));
                    return formatDateTime(date, {
                        weekday: "short",
                    });
                })
              : period === "month"
                ? Array.from({ length: 30 }, (_, i) => {
                      const date = new Date(currentTime);
                      date.setDate(date.getDate() - (29 - i));
                      return formatDateTime(date, {
                          day: "numeric",
                      });
                  })
                : Array.from({ length: 12 }, (_, i) => {
                      const date = new Date(currentTime);
                      date.setDate(1);
                      date.setMonth(currentTime.getMonth() - (11 - i));
                      return formatDateTime(date, {
                          month: "short",
                      });
                  });

    function normalizeChartData(values, expectedLength) {
        const data = Array.isArray(values) ? values.map(Number) : [];
        if (data.length === 0) return [];
        if (data.length === expectedLength) return data;
        if (data.length > expectedLength) return data.slice(data.length - expectedLength);
        return [...Array(expectedLength - data.length).fill(0), ...data];
    }

    function setTimeFilter(newFilter) {
        dispatch("filterTime", newFilter);
    }

    function filterByType(type) {
        dispatch("filterType", type);
    }

    function filterByLocation(location) {
        dispatch("filterLocation", location);
    }

    function resetTypeFilters() {
        dispatch("resetTypeFilters");
    }

    function resetLocationFilters() {
        dispatch("resetLocationFilters");
    }
</script>

<div class="event-counters">
    <div class="top-row">
        <div class="stats-grid">
            <div class="stat-card">
                <div class="stat-value">{formatNumber(eventsToday)}</div>
                <div class="stat-label">{t("diagnostics.today")}</div>
            </div>
            <div class="stat-card">
                <div class="stat-value">{formatNumber(eventsLastHour)}</div>
                <div class="stat-label">{t("diagnostics.lastHour")}</div>
            </div>
            <div class="stat-card">
                <div class="stat-value">{formatNumber(eventsActive)}</div>
                <div class="stat-label">{t("diagnostics.active")}</div>
            </div>
            <div class="stat-card">
                <div class="stat-value">{formatNumber(totalIncidents)}</div>
                <div class="stat-label">{t("diagnostics.total")}</div>
            </div>
        </div>
        <div class="time-period-section">
            <span class="section-label" id="stats-time-period">{t("diagnostics.timePeriod")}</span>
            <div class="time-buttons" role="group" aria-labelledby="stats-time-period">
                <button
                    class="time-button"
                    class:active={timeFilter === "day"}
                    aria-pressed={timeFilter === "day"}
                    type="button"
                    on:click={() => setTimeFilter("day")}>{t("diagnostics.oneDay")}</button
                >
                <button
                    class="time-button"
                    class:active={timeFilter === "week"}
                    aria-pressed={timeFilter === "week"}
                    type="button"
                    on:click={() => setTimeFilter("week")}>{t("diagnostics.week")}</button
                >
                <button
                    class="time-button"
                    class:active={timeFilter === "month"}
                    aria-pressed={timeFilter === "month"}
                    type="button"
                    on:click={() => setTimeFilter("month")}>{t("diagnostics.month")}</button
                >
                <button
                    class="time-button"
                    class:active={timeFilter === "year"}
                    aria-pressed={timeFilter === "year"}
                    type="button"
                    on:click={() => setTimeFilter("year")}>{t("diagnostics.year")}</button
                >
            </div>
        </div>
    </div>

    <!-- Activity Chart -->
    <div class="activity-chart-section" class:pending aria-busy={pending}>
        <div class="activity-header">
            <h3>{sectionTitle}</h3>
            {#if period === "day"}
                <div class="status-indicator" role="status" style="color: {statusColor};">
                    <span class="status-dot"></span>
                    <span>{t(`status.${activityStatus}`)}</span>
                </div>
            {/if}
        </div>
        {#if chartData.length > 0}
            <div class="chart-legend">
                <span><i class="legend-swatch current-swatch"></i>{currentPeriodLabel}</span>
                <span>
                    {#if hasComparison}<i class="legend-swatch previous-swatch"></i>{/if}
                    {hasComparison ? previousPeriodLabel : unavailableLabel}
                </span>
            </div>
        {/if}

        <div class="custom-chart-container">
            {#if chartData && chartData.length > 0}
                <div class="chart-bars">
                    {#each chartData as value, i (`${period}-${i}`)}
                        <!-- svelte-ignore a11y-no-static-element-interactions -->
                        <div
                            class="bar-wrapper"
                            role="img"
                            aria-label={hasComparison
                                ? t("diagnostics.periodComparison", { time: chartLabels[i], current: value, previous: comparisonData[i], currentLabel: currentPeriodLabel, previousLabel: previousPeriodLabel })
                                : `${chartLabels[i]}: ${t("diagnostics.incidentsCount", { count: value })}`}
                            on:mouseenter={() => (hoveredIndex = i)}
                            on:mouseleave={() => (hoveredIndex = null)}
                        >
                            <div class="bar-container">
                                {#if hasComparison}
                                    <div
                                        class="comparison-bar"
                                        class:empty={comparisonData[i] === 0}
                                        style="height: {(comparisonData[i] / yMax) * 100}%"
                                    ></div>
                                {/if}
                                <div
                                    class="bar"
                                    class:spike={period === "day" && activityStatus === "highActivity" && i === chartData.length - 1}
                                    style="height: {(value / yMax) * 100}%"
                                >
                                    {#if hoveredIndex === i}
                                        <div
                                            class="chart-tooltip"
                                            class:align-start={i < chartData.length / 4}
                                            class:align-end={i >= chartData.length * 0.75}
                                            transition:fade={{ duration: 100 }}
                                        >
                                            <div class="tooltip-title">
                                                {chartLabels[i]}
                                            </div>
                                            <div class="tooltip-value">
                                                {#if hasComparison}{currentPeriodLabel}: {/if}
                                                {formatNumber(value)}
                                            </div>
                                            {#if hasComparison}
                                                <div class="tooltip-value">
                                                    {previousPeriodLabel}: {formatNumber(comparisonData[i])}
                                                </div>
                                            {/if}
                                        </div>
                                    {/if}
                                </div>
                            </div>
                            <!-- X-axis labels (render a subset depending on period) -->
                            <div
                                class="x-label-container"
                                class:mobile-hide-label={i !== chartLabels.length - 1 && ((period === "day" && i % 6 !== 0) || (period === "year" && i % 3 !== 0))}
                            >
                                {#if period === "day"}
                                    {#if i % 3 === 0 || i === chartLabels.length - 1}
                                        <span class="x-label">{chartLabels[i]}</span>
                                    {/if}
                                {:else if period === "week"}
                                    <span class="x-label"
                                        >{chartLabels[i].split(" ")[0]}</span
                                    >
                                {:else if period === "month"}
                                    {#if i % 5 === 0 || i === chartLabels.length - 1}
                                        <span class="x-label"
                                            >{chartLabels[i]}</span
                                        >
                                    {/if}
                                {:else}
                                    <span class="x-label">{chartLabels[i]}</span
                                    >
                                {/if}
                            </div>
                        </div>
                    {/each}
                </div>
            {:else}
                <div class="no-data-msg">{t("diagnostics.noActivityData")}</div>
            {/if}
        </div>
    </div>

    <!-- Breakdowns -->
    <div class="incident-breakdown-grid">
        <div class="breakdown-card">
            <div class="breakdown-header">
                <h3>{t("diagnostics.byType")}</h3>
                {#if selectedTypes.size > 0}
                    <button
                        class="reset-button"
                        on:click={resetTypeFilters}
                        type="button"
                        aria-label={t("actions.resetTypeFilters")}
                    >
                        {t("actions.reset")}
                    </button>
                {/if}
            </div>
            <div class="breakdown-list">
                {#each typeEntries as [type, count]}
                    <button
                        class="breakdown-item"
                        type="button"
                        class:selected={selectedTypes.has(type)}
                        aria-pressed={selectedTypes.has(type)}
                        on:click={() => filterByType(type)}
                    >
                        <span class="breakdown-text">
                            <span class="breakdown-name">{formatIncidentType(type)}</span>
                            <span class="breakdown-count">{formatNumber(count)}</span>
                        </span>
                        <span class="breakdown-track"><span class="breakdown-count-bar" style="width: {(count / maxTypeCount) * 100}%"></span></span>
                    </button>
                {/each}
            </div>
        </div>
        <div class="breakdown-card">
            <div class="breakdown-header">
                <h3>{t("diagnostics.topLocations")}</h3>
                {#if selectedLocations.size > 0}
                    <button
                        class="reset-button"
                        on:click={resetLocationFilters}
                        type="button"
                        aria-label={t("actions.resetLocationFilters")}
                    >
                        {t("actions.reset")}
                    </button>
                {/if}
            </div>
            <div class="breakdown-list">
                {#each locationEntries as [location, count]}
                    <button
                        class="breakdown-item"
                        type="button"
                        class:selected={selectedLocations.has(location)}
                        aria-pressed={selectedLocations.has(location)}
                        on:click={() => filterByLocation(location)}
                    >
                        <span class="breakdown-text">
                            <span class="breakdown-name">{location}</span>
                            <span class="breakdown-count">{formatNumber(count)}</span>
                        </span>
                        <span class="breakdown-track"><span class="breakdown-count-bar" style="width: {(count / maxLocationCount) * 100}%"></span></span>
                    </button>
                {/each}
            </div>
        </div>
    </div>
</div>

<style>
    .event-counters {
        display: grid;
        gap: 20px 32px;
        margin-top: 20px;
        padding: 20px;
        border-radius: var(--radius-lg);
        background: var(--bg-surface);
        box-shadow: var(--shadow-sm);
    }

    h3 { margin: 0; font-size: 1.0625rem; font-weight: 600; }

    .top-row {
        display: flex;
        align-items: center;
        justify-content: space-between;
        gap: 24px;
    }

    .stats-grid { display: grid; grid-template-columns: repeat(4, auto); gap: 40px; }
    .stat-card { display: flex; flex-direction: column; min-width: 0; }

    .stat-value {
        font-size: 1.625rem;
        font-weight: 700;
        line-height: 1.2;
        letter-spacing: -0.02em;
        font-variant-numeric: tabular-nums;
    }

    .stat-label { color: var(--text-muted); font-size: 0.8125rem; white-space: nowrap; }

    .section-label {
        position: absolute;
        width: 1px;
        height: 1px;
        overflow: hidden;
        clip-path: inset(50%);
        white-space: nowrap;
    }

    .time-buttons { display: flex; gap: 2px; padding: 2px; border-radius: 10px; background: var(--fill); }

    .time-button {
        position: relative;
        flex: 1 1 0;
        min-width: 72px;
        min-height: 32px;
        padding: 0 10px;
        border: 0;
        border-radius: 8px;
        background: transparent;
        color: var(--text-main);
        font-size: 0.8125rem;
        font-weight: 500;
        white-space: nowrap;
        cursor: pointer;
    }

    .time-button::after { content: ""; position: absolute; inset: -6px 0; }
    .time-button:hover:not(.active) { background: var(--hover-bg); }
    .time-button.active { background: var(--segment-active); box-shadow: var(--shadow-sm); font-weight: 600; }

    .activity-chart-section { min-width: 0; transition: opacity 0.15s ease; }

    /* Dim only when a response is slow; fast responses never flash. */
    .activity-chart-section.pending { opacity: 0.55; transition: opacity 0.2s ease 0.15s; }

    .activity-header { display: flex; align-items: center; justify-content: space-between; gap: 12px; }

    .status-indicator { display: flex; align-items: center; gap: 6px; font-size: 0.8125rem; font-weight: 600; }
    .status-dot { width: 8px; height: 8px; border-radius: 50%; background: currentColor; }

    .chart-legend { display: flex; flex-wrap: wrap; gap: 4px 14px; margin-top: 4px; color: var(--text-muted); font-size: 0.75rem; }
    .chart-legend > span { display: inline-flex; align-items: center; gap: 5px; }
    .legend-swatch { width: 9px; height: 9px; flex: none; border-radius: 2px; }
    .current-swatch { background: var(--accent-primary); }
    .previous-swatch, .comparison-bar { background: color-mix(in srgb, var(--text-muted) 38%, var(--bg-surface)); }

    .custom-chart-container { display: flex; align-items: flex-end; height: 140px; margin: 14px 0 24px; }
    .chart-bars { display: flex; width: 100%; height: 100%; gap: 4px; }

    .bar-wrapper { position: relative; flex: 1; min-width: 0; height: 100%; }
    .bar-wrapper:hover { z-index: 10; }

    .bar-container {
        position: relative;
        display: flex;
        align-items: flex-end;
        height: 100%;
        border-bottom: 1px solid var(--border-color);
    }

    .bar, .comparison-bar { width: 100%; border-radius: 4px 4px 0 0; transition: height 0.35s var(--ease-out); }
    .comparison-bar { position: absolute; bottom: 0; pointer-events: none; }
    .comparison-bar.empty { visibility: hidden; }
    .bar { position: relative; min-height: 2px; background: var(--accent-primary); }
    .bar.spike { background: var(--error-color); }
    .bar-wrapper:hover .bar { filter: brightness(1.15); }

    .x-label-container { position: absolute; top: calc(100% + 6px); left: 50%; }
    .x-label { position: absolute; transform: translateX(-50%); color: var(--text-muted); font-size: 0.6875rem; white-space: nowrap; }

    /* Keep the outer labels inside the chart instead of clipping at its edges. */
    .bar-wrapper:first-child .x-label-container { left: 0; }
    .bar-wrapper:first-child .x-label { transform: none; }
    .bar-wrapper:last-child .x-label-container { left: 100%; }
    .bar-wrapper:last-child .x-label { transform: translateX(-100%); }

    .chart-tooltip {
        position: absolute;
        bottom: calc(100% + 8px);
        left: 50%;
        z-index: 10;
        padding: 8px 12px;
        translate: -50%;
        border: 1px solid var(--border-color);
        border-radius: var(--radius-sm);
        background: var(--bg-surface);
        box-shadow: var(--shadow-md);
        font-size: 0.8125rem;
        white-space: nowrap;
        pointer-events: none;
    }

    .chart-tooltip.align-start { left: 0; translate: 0; }
    .chart-tooltip.align-end { left: auto; right: 0; translate: 0; }
    .tooltip-title { color: var(--text-muted); }
    .tooltip-value { color: var(--text-main); font-weight: 600; font-variant-numeric: tabular-nums; }

    .no-data-msg { width: 100%; align-self: center; color: var(--text-muted); text-align: center; }

    .incident-breakdown-grid { display: grid; grid-template-columns: repeat(2, minmax(0, 1fr)); gap: 24px; }
    .breakdown-card { min-width: 0; }
    .breakdown-header { display: flex; align-items: center; justify-content: space-between; min-height: 28px; margin-bottom: 4px; }

    .reset-button {
        position: relative;
        padding: 0;
        border: 0;
        background: transparent;
        color: var(--accent-primary);
        font-size: 0.8125rem;
        cursor: pointer;
    }

    .reset-button::after { content: ""; position: absolute; inset: -12px; }

    .breakdown-list { max-height: 188px; margin-inline: -8px; overflow-y: auto; overscroll-behavior: contain; scrollbar-width: thin; }

    .breakdown-item {
        display: block;
        width: 100%;
        min-height: 44px;
        padding: 6px 8px;
        border: 0;
        border-radius: var(--radius-sm);
        background: transparent;
        color: var(--text-main);
        font-size: 0.875rem;
        text-align: left;
        cursor: pointer;
    }

    .breakdown-item:hover { background: var(--hover-bg); }
    .breakdown-item.selected { background: var(--primary-lightest); color: var(--accent-primary); font-weight: 600; }
    .breakdown-item:focus-visible { outline-offset: -3px; }

    .breakdown-text { display: flex; justify-content: space-between; gap: 8px; }
    .breakdown-name { overflow: hidden; text-overflow: ellipsis; white-space: nowrap; }
    .breakdown-count { flex: none; color: var(--text-muted); font-variant-numeric: tabular-nums; }
    .breakdown-track { display: block; height: 4px; margin-top: 5px; border-radius: 2px; background: var(--fill); }
    .breakdown-count-bar { display: block; height: 100%; border-radius: 2px; background: var(--accent-primary); transition: width 0.35s var(--ease-out); }

    @media (min-width: 1000px) {
        .event-counters { grid-template-columns: minmax(0, 1.3fr) minmax(0, 1fr); }
        .top-row { grid-column: 1 / -1; }
    }

    @media (max-width: 768px) {
        .event-counters { gap: 16px; margin-top: 16px; padding: 16px; }
        .top-row { flex-direction: column; align-items: stretch; gap: 14px; }
        .stats-grid { grid-template-columns: repeat(4, minmax(0, 1fr)); gap: 8px; }
        .stat-value { font-size: 1.375rem; }
        .stat-label { font-size: 0.75rem; }
        .time-button { min-width: 0; padding: 0 4px; }
        .custom-chart-container { height: 96px; }
        .chart-bars { gap: 2px; }
        .mobile-hide-label { visibility: hidden; }
        .incident-breakdown-grid { gap: 16px; }
        .incident-breakdown-grid h3 { font-size: 0.9375rem; }
    }
</style>
