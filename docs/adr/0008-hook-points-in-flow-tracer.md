# ADR 0008: Hook points come from flow_tracer, not from flow_tracer_mcp

- **Status:** accepted
- **Date:** 2026-12-09
- **Extends:** [ADR 0007](0007-flow-tracer-mcp-addon.md)

## Context

The trace view showed only the implementations a recorded call ran through. A developer
looking for a place to hook in also needs the overrides that did not run, with file and line.
`flow_tracer_mcp` can already list them, but it is optional and meant for the MCP server
(ADR 0007), so the UI could not rely on it.

## Decision

- **A read-only route `/flow_tracer/v1/overrides` in `flow_tracer`.** It lists every class in
  the model's MRO that defines the method, most derived first, with module, file, line and a
  `calls_super` heuristic. Private methods are included. Access rules are those of the other
  routes: the server switch and the *Settings* group.
- **Same numbering as the trace.** `position` comes from the recorder's own target index, so
  it matches `mro_position` and the UI can mark which implementations ran.
- **Paths without the server layout.** Files are relative to the addon's directory or to
  Odoo's source root.
- **Backend and UI:** `GET /odoo/overrides/{model}/{method}` passes the answer on. The trace
  view loads it only while the *Hook points* section is open, cached per method. Fixture mode
  uses a recorded fixture.

## Consequences

- `flow_tracer` grows by one small route; it still needs nothing beyond Odoo itself.
- `flow_tracer_mcp` builds its `describe_method` on this route's function and only adds the
  signature, so the MCP server and the UI report the same overrides and positions.
- The trace schema is unchanged.
