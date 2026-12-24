from types import SimpleNamespace as Obj
import pytest

from scripts import sw_part
from scripts.sw_design_intent import DesignIntent


def fixture():
    calls = []
    definition = Obj(D1TotalInstances=3, D1Spacing=0.014, D1ReverseDirection=True)
    feature = Obj(GetTypeName2="LPattern", GetDefinition=lambda: definition)
    def create(*args):
        calls.append(args)
        return feature
    model = Obj(FeatureManager=Obj(FeatureLinearPattern5=create),
                SelectionManager=Obj(CreateSelectData=lambda: Obj(), GetSelectedObjectCount2=lambda m: 2 if m == -1 else 1),
                GetPathName="Part.SLDPRT", ClearSelection2=lambda all_: None, ForceRebuild3=lambda top: not top)
    kwargs = dict(count=3, pitch_mm=14, reverse=True, check_target=lambda: model)
    seed = Obj(Select2=lambda add, mark: add and mark == 4)
    line = Obj(Select4=lambda add, data: not add and data.Mark == 1)
    return calls, model, feature, seed, line, kwargs


def test_native_selection_units_and_contract():
    calls, model, feature, seed, line, kwargs = fixture()
    assert sw_part.linear_pattern_one_direction(seed, line, **kwargs) is feature
    assert calls == [(3, .014, 1, .01, True, False, "", "", False, False, False, False,
                      False, False, True, True, False, False, 0., 0., False, False)]


@pytest.mark.parametrize("invalid", ["seed", "line", "mark", "pitch", "count", "switch"])
def test_no_creation_after_bad_input(invalid):
    calls, model, feature, seed, line, kwargs = fixture()
    if invalid == "seed":
        seed.Select2 = lambda *_: False
    if invalid == "line":
        line.Select4 = lambda *_: False
    if invalid == "mark":
        model.SelectionManager.GetSelectedObjectCount2 = lambda mark: 2
    if invalid == "switch":
        kwargs["check_target"] = iter([model, Obj(GetPathName="Another.SLDPRT")]).__next__
    if invalid == "pitch":
        kwargs["pitch_mm"] = float("nan")
    if invalid == "count":
        kwargs["count"] = 1
    with pytest.raises((ValueError, RuntimeError)):
        sw_part.linear_pattern_one_direction(seed, line, **kwargs)
    assert not calls


@pytest.mark.parametrize("field,value", [("D1TotalInstances", 2), ("D1Spacing", .14), ("D1ReverseDirection", False)])
def test_bad_readback_no_retry(field, value):
    calls, model, feature, seed, line, kwargs = fixture()
    setattr(feature.GetDefinition(), field, value)
    with pytest.raises(RuntimeError):
        sw_part.linear_pattern_one_direction(seed, line, **kwargs)
    assert len(calls) == 1


def test_geometry_independent_of_definition():
    _, model, feature, seed, line, kwargs = fixture()
    kwargs.pop("check_target")
    d = DesignIntent("row").add_holes("h", "3", "derived", plane="front", diameter_mm=3.4,
            centers_mm=[(0, 0), (0, 14), (0, 28)], mount_normal=(0, 0, 1))
    d.confirm()
    def check(holes):
        return sw_part.verify_linear_row(feature, d, {"holes": holes}, group="h", **kwargs)
    holes = [dict(position_mm=[0, y, 0], axis=[0, 0, -1], diameter_mm=3.4) for y in (0, 14, 28)]
    assert check(holes)["geometry"]["overall"] == "unverified"
    for bad in [holes[:1], holes + holes[:1], holes[:2] + [dict(holes[-1], axis=[0, 1, 0])]]:
        with pytest.raises(RuntimeError):
            check(bad)
    d.items[0].data["centers_mm"][-1] = (0, 29)
    with pytest.raises(ValueError):
        check(holes)


def test_legacy_vector_does_not_call_com():
    with pytest.raises(ValueError, match="linear_pattern_one_direction"):
        sw_part.linear_pattern(None, "Seed", 0, 0, 1, .014, 2)
