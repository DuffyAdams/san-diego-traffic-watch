<script>
    // Shared across feed, map, and statistics views.
    import Plane from "lucide-svelte/icons/plane";
    import PawPrint from "lucide-svelte/icons/paw-print";
    import Wrench from "lucide-svelte/icons/wrench";
    import Ban from "lucide-svelte/icons/ban";
    import Flame from "lucide-svelte/icons/flame";
    import Cone from "lucide-svelte/icons/cone";
    import Skull from "lucide-svelte/icons/skull";
    import ShieldAlert from "lucide-svelte/icons/shield-alert";
    import Megaphone from "lucide-svelte/icons/megaphone";
    import Car from "lucide-svelte/icons/car";
    import TriangleAlert from "lucide-svelte/icons/triangle-alert";
    import Siren from "lucide-svelte/icons/siren";
    import Heart from "lucide-svelte/icons/heart";

    import { incidentCategory } from "../../utils/incidentAppearance.js";

    export let type;
    export let size = 16;
    export let fill = "none";
    export let color = "currentColor";

    // Types with a clearer symbol than their category; matched in any case.
    const iconByType = {
        "aircraft emergency": Plane,
        fatality: Skull,
        "report of death": Skull,
        "sig alert": Megaphone,
        "disturbing peace": Megaphone,
        "defective traffic signals": Cone,
        construction: Cone,
        "provide traffic control": ShieldAlert,
        "traffic break": ShieldAlert,
        "auto theft": Car,
        "abandoned vehicle": Car,
    };
    const iconByCategory = {
        collision: Car,
        fire: Flame,
        medical: Heart,
        hazard: TriangleAlert,
        closure: Ban,
        police: Siren,
        animal: PawPrint,
        roadwork: Wrench,
        other: Siren,
    };

    $: Icon = iconByType[(type || "").toLowerCase()] || iconByCategory[incidentCategory(type)];
</script>

<svelte:component this={Icon} {size} {fill} {color} />
