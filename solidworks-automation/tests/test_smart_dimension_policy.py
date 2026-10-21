"""Regression for clustered automatic dimensions; no SolidWorks session used."""
from types import SimpleNamespace
import pytest
from scripts import sw_parametric as parametric
from scripts import sw_part


class NoWrites:
    def __getattr__(self, name):
        raise AssertionError("Unexpected CAD access/write: " + name)


@pytest.mark.parametrize("state", ["under_defined", "over_defined", "unknown"])
def test_validation_rejects_unresolved_without_autodimension_or_origin_selection(monkeypatch, state):
    model = SimpleNamespace(SketchManager=SimpleNamespace(ActiveSketch=object()))
    evidence = dict(name="FarAwayHoles", constraint_state=state,
                    fully_defined=False, driving_dimension_count=1)
    monkeypatch.setattr(parametric, "sketch_feature", lambda *a: object())
    monkeypatch.setattr(parametric, "sketch_evidence", lambda f: evidence)
    with pytest.raises(parametric.ParametricSketchError, match="Smart Dimensions"):
        parametric.fully_define_active_sketch(model)


def test_completed_sketch_is_validated_without_solver_or_geometry_writes(monkeypatch):
    model = SimpleNamespace(SketchManager=SimpleNamespace(ActiveSketch=object()))
    evidence = dict(name="RelatedHoles", constraint_state="fully_defined",
                    fully_defined=True, driving_dimension_count=3)
    monkeypatch.setattr(parametric, "sketch_feature", lambda *a: object())
    monkeypatch.setattr(parametric, "sketch_evidence", lambda f: evidence)
    result = parametric.fully_define_active_sketch(model, relation_mask=518)
    assert result["mode"] == "validate_only"
    assert result["before"] == result["after"] == evidence
    assert result["solver_code"] is None


def test_legacy_bulk_dimension_entry_is_blocked_without_touching_model():
    result = sw_part.auto_dimension_sketch(NoWrites())
    assert result["status"] == "blocked"
    assert result["error_code"] == "AUTOMATIC_DIMENSIONING_DISABLED"


@pytest.mark.parametrize("position", [None, (1,), (1, 2, 3, 4), (float("nan"), 2)])
def test_missing_or_invalid_text_position_fails_before_any_com_write(position):
    with pytest.raises(ValueError, match="text_position_mm"):
        parametric.add_driving_dimension(
            NoWrites(), [NoWrites()], "HoleDiameter", 5,
            kind="diameter", text_position_mm=position)


def test_distinct_far_from_origin_positions_reach_smart_dimension_api(monkeypatch):
    import win32com.client
    positions, values = [], []
    preference = [True]
    app = SimpleNamespace(
        GetUserPreferenceToggle=lambda n: preference[0],
        SetUserPreferenceToggle=lambda n, value: preference.__setitem__(0, value))
    monkeypatch.setattr(win32com.client, "GetActiveObject", lambda n: app)
    dimension = SimpleNamespace(DrivenState=2, FullName="HoleDiameter@Holes",
                                SetSystemValue3=lambda *args: values.append(args) or 0)
    display = SimpleNamespace(GetDimension2=lambda i: dimension)
    model = SimpleNamespace(
        ClearSelection2=lambda b: None,
        SelectionManager=SimpleNamespace(CreateSelectData=lambda: SimpleNamespace()),
        AddDiameterDimension2=lambda *xyz: positions.append(xyz) or display)
    entity = SimpleNamespace(Select4=lambda append, data: True)
    # Two independent size groups on translated geometry, including nonzero Z.
    for name, pos in [("HoleDiameter", (140, 210, 50)), ("BossDiameter", (170, 240, 50))]:
        parametric.add_driving_dimension(model, [entity], name, 5,
                                        kind="diameter", text_position_mm=pos)
    assert positions == [(0.14, 0.21, 0.05), (0.17, 0.24, 0.05)]
    assert [item[0] for item in values] == [0.005, 0.005]
    assert preference[0] is True


def test_partial_selection_failure_clears_selection_without_auto_repair():
    events = []
    model = SimpleNamespace(
        ClearSelection2=lambda b: events.append("clear"),
        SelectionManager=SimpleNamespace(CreateSelectData=lambda: SimpleNamespace()))
    first = SimpleNamespace(Select4=lambda append, data: True)
    second = SimpleNamespace(Select4=lambda append, data: False)
    with pytest.raises(parametric.ParametricSketchError, match="selection failed"):
        parametric.add_driving_dimension(model, [first, second], "Pitch", 20,
                                        text_position_mm=(50, 80))
    assert events == ["clear", "clear"]
