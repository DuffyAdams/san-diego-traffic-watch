<script>
    import Zap from "lucide-svelte/icons/zap";
    import { t } from "../../utils/i18n.js";

    export let active = false;
</script>

<span class="active-status" class:active>
    {#if active}<Zap size={12} fill="currentColor" aria-hidden="true" />{/if}{t(active ? "status.active" : "status.inactive")}
</span>

<style>
    .active-status {
        display: inline-flex;
        align-items: center;
        gap: 4px;
        flex: none;
        color: var(--text-muted);
        font-size: 0.8125rem;
        white-space: nowrap;
    }

    .active {
        padding: 4px 8px;
        border-radius: 9px;
        background: var(--alert-bg);
        color: #fff;
        font-size: 0.6875rem;
        font-weight: 700;
        line-height: 1.35;
        letter-spacing: 0.03em;
        text-transform: uppercase;
    }
</style>
