<script>
    import { t } from "../../utils/i18n.js";

    export let active = false;
</script>

<span class="active-status" class:active>{t(active ? "status.active" : "status.inactive")}</span>

<style>
    .active-status {
        display: inline-flex;
        align-items: center;
        gap: 6px;
        flex: none;
        color: var(--text-muted);
        font-size: 0.8125rem;
        white-space: nowrap;
    }

    .active { color: var(--accent-secondary); font-weight: 600; }

    .active::before {
        content: "";
        width: 8px;
        height: 8px;
        border-radius: 50%;
        background: currentColor;
    }
</style>
