"""Every implementation of a method along the MRO, for the hook view of the UI.

Positions are the same as ``mro_position`` in a trace (both come from the target index),
so the UI can mark which implementations a recorded call ran through.
"""

import inspect
import os

from odoo import release
from odoo.modules.module import get_module_path

from .targets import get_index

# odoo is a namespace package (no __file__); release.py sits in its root.
_ODOO_ROOT = os.path.dirname(os.path.dirname(os.path.abspath(release.__file__)))


def describe_overrides(env, model: str, method: str) -> dict:
    model_cls = type(env[model])
    classes = get_index(env.registry).implementations(model_cls, method)
    if not classes:
        raise AttributeError(f"The method '{model}.{method}' does not exist")
    return {
        "model": model,
        "method": method,
        "implementations": [
            _describe(position, cls, method) for position, cls in enumerate(classes)
        ],
    }


def _describe(position: int, cls: type, method: str) -> dict:
    code = _code_of(vars(cls)[method])
    module = _module_of(cls)
    return {
        "position": position,
        "module": module,
        "file": _relative(code.co_filename, module) if code else None,
        "line": code.co_firstlineno if code else None,
        # Heuristic: super is referenced in the body; the call may still be conditional.
        "calls_super": "super" in code.co_names if code else None,
    }


def _code_of(attr):
    if isinstance(attr, (classmethod, staticmethod)):
        attr = attr.__func__
    if not inspect.isfunction(attr):
        return None  # e.g. a field or constant of the same name
    return inspect.unwrap(attr).__code__


def _module_of(cls: type) -> str | None:
    """The addon that defines the class; None for Odoo core (``BaseModel``)."""
    if not cls.__module__.startswith("odoo.addons."):
        return None
    return getattr(cls, "_module", None) or cls.__module__.split(".")[2]


def _relative(filename: str, module: str | None) -> str:
    """Path from the addon's own directory (``sale/models/sale_order.py``), or from Odoo's
    source root for core; never the absolute path of the server."""
    module_path = get_module_path(module, display_warning=False) if module else None
    if module_path and filename.startswith(module_path + os.sep):
        return os.path.relpath(filename, os.path.dirname(module_path))
    if filename.startswith(_ODOO_ROOT + os.sep):
        return os.path.relpath(filename, _ODOO_ROOT)
    return os.path.basename(filename)
