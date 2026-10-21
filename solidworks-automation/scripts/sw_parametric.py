"""Intentional Smart Dimensions and read-only constraint validation.

Never generate bulk origin-based dimensions as a side effect of sketch exit.
"""
from __future__ import annotations
import math

try:
    from .sw_connect import get_com_member as com
except ImportError:
    from sw_connect import get_com_member as com

CONSTRAINT_STATES = {1: "unknown", 2: "under_defined", 3: "fully_defined",
                     4: "over_defined", 5: "no_solution", 6: "invalid_solution", 7: "autosolve_off"}
SKETCH_TYPES = {"ProfileFeature", "3DProfileFeature"}


class ParametricSketchError(RuntimeError):
    pass


def walk_features(model):
    """Include absorbed sketches; avoid revisiting subfeatures in the top-level list."""
    seen = set()

    def walk(feature, sub=False):
        while feature is not None:
            key = (str(com(feature, "Name")), str(com(feature, "GetTypeName2")))
            if key not in seen:
                seen.add(key)
                yield feature
                child = com(feature, "GetFirstSubFeature")
                if child is not None:
                    yield from walk(child, True)
            feature = com(feature, "GetNextSubFeature" if sub else "GetNextFeature")

    yield from walk(com(model, "FirstFeature"))


def sketch_feature(model, active=None):
    """ISketch does not expose GetFeature in SW2026. Resolve its owning IFeature."""
    active = active if active is not None else com(model.SketchManager, "ActiveSketch")
    if active is None:
        raise ParametricSketchError("No active sketch")
    for feature in walk_features(model):
        if com(feature, "GetTypeName2") not in SKETCH_TYPES:
            continue
        candidate = com(feature, "GetSpecificFeature2")
        if candidate is not None and candidate._oleobj_ == active._oleobj_:
            return feature
    raise ParametricSketchError("Cannot resolve the active sketch feature")


def dimension_inventory(feature):
    result, seen = [], set()
    display = com(feature, "GetFirstDisplayDimension")
    while display is not None:
        dimension = com(display, "GetDimension2", 0)
        if dimension is None:
            raise ParametricSketchError("DisplayDimension has no model dimension")
        name = str(com(dimension, "FullName"))
        if name in seen:
            break
        seen.add(name)
        result.append({"name": name, "value_si": float(com(dimension, "SystemValue")),
                       "driven_state": int(com(dimension, "DrivenState")),
                       "read_only": bool(com(dimension, "ReadOnly"))})
        display = com(feature, "GetNextDisplayDimension", display)
    return result


def sketch_evidence(feature):
    sketch = com(feature, "GetSpecificFeature2")
    state = int(com(sketch, "GetConstrainedStatus"))
    dimensions = dimension_inventory(feature)
    return {"name": str(com(feature, "Name")), "constraint_code": state,
            "constraint_state": CONSTRAINT_STATES.get(state, "unknown"),
            "fully_defined": state == 3, "dimensions": dimensions,
            "driving_dimension_count": sum(d["driven_state"] == 2 for d in dimensions)}


def inspect_parametric_sketches(model, *, reference_sketches=None):
    """Read-only; reference exemptions require explicit name -> reason mapping.

Fully constrained, externally derived sketches may have no local dimensions.
Required user-editable parameters are checked with require_driving_dimensions.
"""
    exemptions = reference_sketches or {}
    if any(not str(reason).strip() for reason in exemptions.values()):
        raise ValueError("Each reference-sketch exemption needs a reason")
    records, errors = [], []
    try:
        for feature in walk_features(model):
            if com(feature, "GetTypeName2") not in SKETCH_TYPES:
                continue
            name = str(com(feature, "Name"))
            try:
                record = sketch_evidence(feature)
                record["reference_reason"] = exemptions.get(name)
                records.append(record)
            except Exception as exc:
                errors.append({"sketch": name, "error": str(exc)})
    except Exception as exc:
        errors.append({"error": str(exc)})
    failed = [r["name"] for r in records
              if not ((r["fully_defined"] and r["driving_dimension_count"] > 0)
                      or (r["constraint_code"] in (2, 3) and r["reference_reason"]))]
    return {"status": "fail" if errors or failed else "pass", "sketch_count": len(records),
            "sketches": records, "unresolved_sketches": failed, "errors": errors}


def fully_define_active_sketch(model, *, relation_mask=518):
    """Compatibility name: VALIDATE only; do not add dimensions or relations.

relation_mask is retained for old callers but is not used. The caller must
create intentional geometric relations and Smart Dimensions before this check.
"""
    active = com(model.SketchManager, "ActiveSketch")
    if active is None:
        raise ParametricSketchError("Constraint validation requires an active sketch")
    feature = sketch_feature(model, active)
    evidence = sketch_evidence(feature)
    if not evidence["fully_defined"]:
        raise ParametricSketchError(
            f"Sketch {evidence['name']} remains {evidence['constraint_state']}; "
            "repair remaining DOFs with intentional relations and Smart Dimensions. "
            "Automatic origin dimensions are disabled; preserve and edit this sketch.")
    if evidence["driving_dimension_count"] == 0:
        raise ParametricSketchError(
            "Fully constrained but no driving dimensions; inspect fixed/derived geometry")
    return {"before": evidence, "after": evidence, "solver_code": None,
            "mode": "validate_only"}


def add_driving_dimension(model, entities, name, value_mm, *, kind="linear", text_position_mm=None):
    """Add an intentional native Smart Dimension with explicit text placement.

text_position_mm is the API text location in model coordinates (mm), not a
screen pixel or an untransformed local sketch point. Supply (x,y,z), or (x,y)
only for model XY / z=0. Non-XY sketches require a verified coordinate transform.
"""
    methods = {"linear": "AddDimension2", "horizontal": "AddHorizontalDimension2",
               "vertical": "AddVerticalDimension2", "diameter": "AddDiameterDimension2",
               "radius": "AddRadialDimension2"}
    if kind not in methods or not math.isfinite(value_mm) or value_mm <= 0 or not name or "@" in name:
        raise ValueError("Invalid dimension kind, value or short name")
    if text_position_mm is None:
        raise ValueError("Explicit text_position_mm required; plan separate dimension lanes")
    position = tuple(float(v) / 1000 for v in text_position_mm)
    if len(position) not in (2, 3) or not all(math.isfinite(v) for v in position):
        raise ValueError("text_position_mm requires two or three finite coordinates")
    x, y, z = position if len(position) == 3 else (*position, 0.0)
    entities = tuple(entities)
    if not entities:
        raise ValueError("Select the intended dimension entities explicitly")
    try:
        return _create_driving_dimension(model, entities, name, value_mm,
                                         methods[kind], (x, y, z))
    finally:
        # Keep partial dimensions for inspection; only clear selection. Cleanup
        # must not mask the original COM exception or silently replay creation.
        try:
            model.ClearSelection2(True)
        except Exception:
            pass


def _create_driving_dimension(model, entities, name, value_mm, method, position):
    model.ClearSelection2(True)
    for index, entity in enumerate(entities):
        data = com(model.SelectionManager, "CreateSelectData")
        data.Mark = 0
        if not entity.Select4(index > 0, data):
            raise ParametricSketchError("Dimension entity selection failed")
    # Native AddDimension APIs can block on the user's 'input value on create'
    # dialog. Suppress it only for this operation, restoring the exact preference.
    import win32com.client
    app = win32com.client.GetActiveObject("SldWorks.Application")
    previous_prompt = bool(app.GetUserPreferenceToggle(10))  # swInputDimValOnCreate
    try:
        app.SetUserPreferenceToggle(10, False)
        if bool(app.GetUserPreferenceToggle(10)):
            raise ParametricSketchError("Cannot suppress dimension input dialog")
        display = getattr(model, method)(*position)
    finally:
        app.SetUserPreferenceToggle(10, previous_prompt)
    if display is None:
        raise ParametricSketchError(f"Cannot create dimension {name}")
    dimension = com(display, "GetDimension2", 0)
    dimension.Name = name
    if int(com(dimension, "DrivenState")) != 2:
        raise ParametricSketchError(f"{name} is a reference dimension, not driving")
    status = int(dimension.SetSystemValue3(float(value_mm) / 1000, 1, None))
    if status != 0:
        raise ParametricSketchError(f"Cannot set {name}, status={status}")
    return str(com(dimension, "FullName"))


def require_driving_dimensions(model, names):
    """Fail on missing, reference or read-only parameters rather than naming metadata."""
    evidence = []
    for name in names:
        dimension = model.Parameter(name)
        if dimension is None or int(com(dimension, "DrivenState")) != 2 or bool(com(dimension, "ReadOnly")):
            raise ParametricSketchError(f"Missing/non-editable driving dimension: {name}")
        evidence.append({"name": name, "value_si": float(com(dimension, "SystemValue"))})
    return evidence


def link_dimension_equation(model, target, expression):
    """Add a native equation once, before checkpointing the owning build stage.

Use named master dimensions for coupled geometry. Do not replay equation writes
after a partial stage without inspecting the equation manager first.
IEquationMgr.Add2(index, equation, solve) was verified against SW2026 interop.
"""
    if model.Parameter(target) is None or not expression.strip():
        raise ParametricSketchError(f"Missing equation target: {target}")
    manager = com(model, "GetEquationMgr")
    index = int(manager.Add2(-1, f'"{target}" = {expression}', True))
    if index < 0:
        raise ParametricSketchError(f"Equation rejected: {target} = {expression}")
    return index
