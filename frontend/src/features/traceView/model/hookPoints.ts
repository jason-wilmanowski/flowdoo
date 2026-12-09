import type { MethodImplementation } from "@/api/types";
import type { Step } from "@/generated/trace";

export interface HookPoint extends MethodImplementation {
  /** The step of this implementation in the selected call; null if it did not run there. */
  stepId: string | null;
  /** The implementation of the selected step. */
  current: boolean;
}

/**
 * Every implementation of the selected step's method along the MRO, joined with the layers
 * the recorded call ran through (same numbering: mro_position).
 */
export function hookPoints(
  implementations: readonly MethodImplementation[],
  chain: readonly Step[],
  step: Step,
): HookPoint[] {
  const ran = new Map<number, string>();
  for (const layer of chain) {
    if (layer.mro_position !== null) ran.set(layer.mro_position, layer.id);
  }
  return implementations.map((implementation) => ({
    ...implementation,
    stepId: ran.get(implementation.position) ?? null,
    current: implementation.position === step.mro_position,
  }));
}
