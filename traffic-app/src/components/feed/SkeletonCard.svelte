<!-- Loading placeholder that matches the feed card dimensions. -->
<div class="skeleton-card" aria-hidden="true">
    <div class="media"></div>
    <div class="content">
        <div class="badge"></div>
        <div class="heading">
            <div class="line" style="width: 55%"></div>
            <div class="line small" style="width: 38%"></div>
        </div>
        <div class="line" style="width: 46%"></div>
        <div class="line" style="width: 92%"></div>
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

    .media { height: 168px; background: var(--fill); }

    .content {
        display: grid;
        grid-template-columns: 36px 1fr;
        align-items: center;
        gap: 14px 12px;
        padding: 14px 16px;
    }

    .badge { width: 36px; height: 36px; border-radius: 9px; background: var(--fill); }
    .heading { display: grid; gap: 8px; }
    .line { height: 14px; border-radius: 5px; background: var(--fill); }
    .content > .line { grid-column: 1 / -1; }
    .small { height: 11px; }

    @keyframes skeleton-pulse {
        50% { opacity: 0.6; }
    }
</style>
