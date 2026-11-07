import { writable } from "svelte/store";

/**
 * A lazily imported component as an explicit state machine:
 *
 *   idle ──load──▶ loading ──ok──▶ ready
 *                     └──fail──▶ failed
 *
 * `failed` is terminal for the page's lifetime: browsers cache a failed module
 * fetch (network error or HTTP error) and reject every later `import()` of the
 * same URL without a new request, so only a reload can recover. The status
 * lets the UI say so instead of showing a spinner that never resolves.
 * `load()` never rejects; it resolves to the component or `null`.
 *
 * @template T
 * @param {() => Promise<{ default: T }>} importer
 */
export function lazyComponent(importer) {
  /** @type {{ status: "idle" | "loading" | "ready" | "failed", component: T | null }} */
  let state = { status: "idle", component: null };
  const store = writable(state);
  /** @type {Promise<T | null> | null} */
  let pending = null;

  function set(next) {
    state = next;
    store.set(next);
  }

  /** @returns {Promise<T | null>} */
  function load() {
    if (state.status === "ready" || state.status === "failed") {
      return Promise.resolve(state.component);
    }
    if (pending) return pending;
    set({ status: "loading", component: null });
    pending = importer().then(
      (module) => {
        set({ status: "ready", component: module.default });
        return module.default;
      },
      (error) => {
        console.warn("Lazy component failed to load", error);
        set({ status: "failed", component: null });
        return null;
      },
    );
    return pending;
  }

  return { subscribe: store.subscribe, load };
}
