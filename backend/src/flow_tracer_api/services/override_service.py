"""List the overrides of a method along the MRO (flow_tracer addon, /flow_tracer/v1/overrides)."""

from flow_tracer_api.schemas import MethodOverrides
from flow_tracer_api.services.common.addon_calls import ask_addon
from flow_tracer_api.services.common.errors import EntrypointLookupError
from flow_tracer_api.services.common.ports import OdooClient

OVERRIDES_ROUTE = "/flow_tracer/v1/overrides"


class OverrideService:
    def __init__(self, client: OdooClient | None) -> None:
        self._client = client

    async def list_overrides(self, model: str, method: str) -> MethodOverrides:
        return await ask_addon(
            self._client,
            OVERRIDES_ROUTE,
            {"model": model, "method": method},
            target=f"{model}.{method} overrides",
            answer_type=MethodOverrides,
            refused=EntrypointLookupError,
        )
