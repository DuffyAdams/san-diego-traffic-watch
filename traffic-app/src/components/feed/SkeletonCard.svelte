<!-- Loading placeholder that matches the feed card dimensions. -->
<div class="skeleton-card" aria-hidden="true">
    <div class="media"></div>
    <div class="content">
        <div class="line" style="width: 55%"></div>
        <div class="line small" style="width: 38%"></div>
        <div class="line" style="width: 92%"></div>
        <div class="line" style="width: 70%"></div>
    </div>
</div>

<style>
    .skeleton-card {
        min-height: 366px;
        overflow: hidden;
        border-radius: var(--radius-lg);
        background: var(--bg-surface);
        box-shadow: var(--shadow-sm);
        animation: skeleton-pulse 1.6s ease-in-out infinite;
    }

    .media { height: 184px; background: var(--fill); }

    .content {
        display: grid;
        gap: 12px;
        padding: 18px 16px;
    }

    .line { height: 14px; border-radius: 5px; background: var(--fill); }
    .small { height: 11px; }

    @keyframes skeleton-pulse {
        50% { opacity: 0.6; }
    }
</style>
