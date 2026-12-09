import { createStore } from "zustand/vanilla";

import type { AppError } from "@/api/errors";
import type { MethodOverrides } from "@/api/types";
import type { DataSource } from "@/datasource/types";
import { isAbort, toAppError, type Phase } from "@/stores/async";

export interface OverridesState {
  /** "model.method" shown; null until something was asked for. */
  key: string | null;
  overrides: MethodOverrides | null;
  phase: Phase;
  error: AppError | null;
  /** Show the overrides of model.method; a newer call supersedes an older one still loading. */
  show: (model: string, method: string) => Promise<void>;
}

/** Hook points of a method: its implementations along the MRO, cached per method. */
export function createOverridesStore(source: DataSource) {
  let loading: AbortController | null = null;
  const cache = new Map<string, MethodOverrides>();

  return createStore<OverridesState>()((set, get) => ({
    key: null,
    overrides: null,
    phase: "idle",
    error: null,
    async show(model, method) {
      const key = `${model}.${method}`;
      if (key === get().key && get().phase !== "error") return;
      loading?.abort();
      const cached = cache.get(key);
      if (cached) {
        loading = null;
        set({ key, overrides: cached, phase: "ready", error: null });
        return;
      }
      const controller = new AbortController();
      loading = controller;
      set({ key, overrides: null, phase: "loading", error: null });
      try {
        const overrides = await source.listOverrides(model, method, { signal: controller.signal });
        cache.set(key, overrides);
        if (loading === controller) set({ overrides, phase: "ready" });
      } catch (error) {
        if (loading === controller && !isAbort(error)) {
          set({ phase: "error", error: toAppError(error) });
        }
      }
    },
  }));
}
