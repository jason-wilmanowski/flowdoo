import type { MethodImplementation } from "@/api/types";
import type { Step } from "@/generated/trace";

import { hookPoints } from "./hookPoints";

const layer = (id: string, position: number | null): Step => ({
  id,
  parent_id: null,
  seq: 1,
  kind: "method_call",
  model: "sale.order",
  method: "_action_confirm",
  module: "sale",
  mro_position: position,
  calls_super: true,
  record_ids: [1],
  args_summary: null,
  return_summary: null,
  changes: [],
  duration_ms: 1,
  error: null,
});

const implementation = (position: number, module: string | null): MethodImplementation => ({
  position,
  module,
  file: module ? `${module}/models/sale_order.py` : "odoo/orm/models.py",
  line: 10 + position,
  calls_super: module !== null,
});

describe("hook points", () => {
  const implementations = [
    implementation(0, "sale_stock"),
    implementation(1, "sale_project"),
    implementation(2, "sale"),
  ];

  it("joins every implementation with the layers that ran", () => {
    const chain = [layer("s1", 0), layer("s2", 2)];

    const points = hookPoints(implementations, chain, chain[1] as Step);

    expect(points.map((p) => [p.position, p.module, p.stepId, p.current])).toEqual([
      [0, "sale_stock", "s1", false],
      [1, "sale_project", null, false],
      [2, "sale", "s2", true],
    ]);
  });

  it("keeps implementations when the position of a layer is unknown", () => {
    const unknown = layer("s1", null);

    const points = hookPoints(implementations, [unknown], unknown);

    expect(points.every((p) => p.stepId === null && !p.current)).toBe(true);
    expect(points).toHaveLength(3);
  });
});
