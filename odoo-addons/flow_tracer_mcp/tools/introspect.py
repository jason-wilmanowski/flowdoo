"""What the server has resolved for a method or a field, read from the registry."""

import inspect
import re

from odoo.addons.flow_tracer.tracing import describe_overrides

ADDON_PATH = re.compile(r"(?:/addons/|/mnt/[^/]+/)(.+)$")


def source_path(filename):
    found = ADDON_PATH.search(filename)
    return found.group(1) if found else filename


def describe_method(env, model, method):
    """Every implementation in the MRO that defines the method, most derived first.

    The list comes from flow_tracer (the hook points of the UI), so positions match
    ``mro_position`` in a trace; this adds the signature and whether the method is private.
    """
    answer = describe_overrides(env, model, method)
    function = inspect.unwrap(
        next(c.__dict__[method] for c in type(env[model]).__mro__ if method in c.__dict__)
    )
    return {
        "model": model,
        "method": method,
        "private": method.startswith("_"),
        "signature": _signature(function),
        "implementations": answer["implementations"],
    }


def _signature(function):
    try:
        return str(inspect.signature(function))
    except (TypeError, ValueError):
        return None  # not a function, e.g. a field of the same name


def describe_field(env, model, field_name):
    """How a field gets its value and which stored fields follow it."""
    records = env[model]
    field = records._fields.get(field_name)
    if field is None:
        raise AttributeError(f"The field '{model}.{field_name}' does not exist")
    depends = field.get_depends(records)[0] if field.compute or field.related else ()
    return {
        "model": model,
        "field": field_name,
        "type": field.type,
        "stored": bool(field.store),
        "compute": field.compute if isinstance(field.compute, str) else None,
        "related": ".".join(field.related) if field.related else None,
        "depends_on": list(depends),
        "recomputes": sorted(_dependents(env, field))[:50],
    }


def _dependents(env, field):
    found = set()
    _collect(env.registry.get_trigger_tree([field]), found)
    return found


def _collect(tree, found):
    found.update(f"{item.model_name}.{item.name}" for item in tree.root)
    for child in tree.values():
        _collect(child, found)
