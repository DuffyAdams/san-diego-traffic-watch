<script>
    // The colored symbol that identifies an incident type across the app.
    import IncidentIcon from "./IncidentIcon.svelte";
    import { incidentColor } from "../../utils/incidentAppearance.js";

    export let type;
    export let size = 36;
</script>

<span class="incident-badge" style="--badge-size: {size}px; --badge-color: {incidentColor(type)}" aria-hidden="true">
    <IncidentIcon {type} size={Math.round(size * 0.53)} />
</span>

<style>
    .incident-badge {
        width: var(--badge-size);
        height: var(--badge-size);
        flex: none;
        display: grid;
        place-items: center;
        border-radius: calc(var(--badge-size) * 0.26);
        background: var(--badge-color);
        color: #fff;
    }
</style>
