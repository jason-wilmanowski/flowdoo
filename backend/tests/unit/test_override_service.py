from http import HTTPStatus

import pytest

from flow_tracer_api.integrations.odoo import OdooCallError, OdooClientError, OdooUnreachableError
from flow_tracer_api.services import (
    EntrypointLookupError,
    OdooGatewayUnavailableError,
    OdooRequestError,
)
from flow_tracer_api.services.common.ports import OdooClient
from flow_tracer_api.services.override_service import OverrideService
from tests.unit.test_entrypoint_service import SignatureClient

OVERRIDES = {
    "model": "res.partner",
    "method": "write",
    "implementations": [
        {
            "position": 0,
            "module": "base",
            "file": "base/models/res_partner.py",
            "line": 856,
            "calls_super": True,
        },
        {
            "position": 1,
            "module": None,
            "file": "odoo/orm/models.py",
            "line": 4340,
            "calls_super": False,
        },
    ],
}


def _client(error: OdooClientError | None = None, answer: object = None) -> SignatureClient:
    return SignatureClient(answer=OVERRIDES if answer is None else answer, error=error)


def _service(client: SignatureClient | None) -> OverrideService:
    typed: OdooClient | None = client
    return OverrideService(typed)


async def test_list_overrides_asks_the_addon() -> None:
    client = _client()

    overrides = await _service(client).list_overrides("res.partner", "write")

    assert client.posted == [
        ("/flow_tracer/v1/overrides", {"model": "res.partner", "method": "write"})
    ]
    assert [i.module for i in overrides.implementations] == ["base", None]
    assert overrides.implementations[0].file == "base/models/res_partner.py"
    assert overrides.implementations[1].calls_super is False


@pytest.mark.parametrize("status", [400, 403, 404])
async def test_request_errors_are_passed_on(status: int) -> None:
    client = _client(error=OdooCallError(f"refused with HTTP {status}", status))

    with pytest.raises(EntrypointLookupError) as exc_info:
        await _service(client).list_overrides("res.partner", "nope")

    assert exc_info.value.status_code == status


@pytest.mark.parametrize(
    "error",
    [OdooCallError("boom", 500), OdooUnreachableError("down")],
)
async def test_odoo_failures_are_bad_gateway(error: OdooClientError) -> None:
    with pytest.raises(OdooRequestError) as exc_info:
        await _service(_client(error=error)).list_overrides("res.partner", "write")

    assert exc_info.value.status_code == HTTPStatus.BAD_GATEWAY


async def test_unusable_answer_is_bad_gateway() -> None:
    with pytest.raises(OdooRequestError, match=r"x.y overrides"):
        await _service(_client(answer={"model": "x"})).list_overrides("x", "y")


async def test_not_configured_is_503() -> None:
    with pytest.raises(OdooGatewayUnavailableError):
        await _service(None).list_overrides("res.partner", "write")
