"""装配干涉报告无 COM 门禁测试。"""
from __future__ import annotations

from types import SimpleNamespace as Obj
import pytest
from scripts.sw_assembly import get_interference_detection, review_adjustable_mount


def test_interference_report_pass_and_warn():
    class Item:
        Name = "干涉-1"
        Volume = 1.25

    class Detection:
        TreatSubAssembliesAsComponents = True
        TreatCoincidenceAsInterference = True

        def Done(self):
            return None

        def GetInterferenceCount(self):
            return 1

        def GetInterference(self, index):
            assert index == 0
            return Item()

    class Model:
        InterferenceDetection = Detection()

    report = get_interference_detection(Model())
    assert report["status"] == "warn"
    assert report["interference_count"] == 1
    assert report["manual_review_required"] is True
    assert report["items"][0]["name"] == "干涉-1"


def test_interference_report_blocks_when_api_is_unavailable():
    report = get_interference_detection(object())
    assert report["status"] == "blocked"
    assert report["interference_count"] is None
    assert report["manual_review_required"] is True


def measure(count, rows=()):
    events = []
    mgr = Obj(TreatSubAssembliesAsComponents=True, TreatCoincidenceAsInterference=True,
              IgnoreHiddenBodies=True, ShowIgnoredInterferences=False,
              GetInterferences=lambda: events.append("rows") or rows,
              GetInterferenceCount=lambda: events.append("count") or count,
              Done=lambda: events.append("done"))
    result = get_interference_detection(Obj(InterferenceDetectionManager=mgr))
    assert events == ["rows", "count", "done"]
    assert mgr.IgnoreHiddenBodies and not mgr.ShowIgnoredInterferences
    assert mgr.TreatSubAssembliesAsComponents and mgr.TreatCoincidenceAsInterference
    return result


@pytest.mark.parametrize("count", [None, -1, False, "0", 0.0, 2])
def test_unreliable_count_or_details_blocked(count):
    result = measure(count)
    assert result["status"] == "blocked" and result["interference_count"] is None


def test_native_interference_must_be_reported():
    result = measure(1, [Obj(Components=[Obj(Name2="arm"), Obj(Name2="mount")], Volume=1e-6)])
    assert result["status"] == "warn"
    assert result["items"][0]["name"] == "arm, mount"


def test_motion_does_not_follow_from_static_check():
    clean = measure(0)
    assert clean["status"] == "pass" and clean["scope"] == "single_pose"
    names = ["low", "middle", "high"]
    notes = {k: {"status": "pass", "note": f"test evidence {k}"}
             for k in ("engagement", "tool_access", "removal", "cable_clearance")}
    def review(samples):
        return review_adjustable_mount(samples, required_poses=names, checks=notes)
    assert review({"low": clean})["missing_poses"] == ["middle", "high"]
    all_poses = {p: measure(0) for p in names}
    report = review(all_poses)
    assert report["status"] == "review_required"
    assert not report["continuous_motion_verified"]
    notes["removal"]["status"] = "fail"
    assert review(all_poses)["pending_checks"] == ["removal"]
    assert review(all_poses)["status"] == "blocked"
    all_poses["high"] = measure(None)
    assert review(all_poses)["missing_poses"] == ["high"]
    all_poses["extra"] = dict(clean, interference_count=1)
    assert review(all_poses)["conflicts"] == ["extra"]


def test_legacy_missing_count_never_becomes_zero():
    mgr = Obj(TreatSubAssembliesAsComponents=True, TreatCoincidenceAsInterference=True,
              GetInterferenceCount=lambda: None, Done=lambda: None)
    assert get_interference_detection(Obj(InterferenceDetection=mgr))["status"] == "blocked"


@pytest.mark.parametrize("mode", ["same", "copied", "padded", "missing", "fresh"])
def test_unique_interference_samples(mode):
    first = measure(0)
    other = {"same": first, "copied": dict(first), "missing": dict(first, sample_id=None),
             "padded": dict(first, sample_id=" " + first["sample_id"].upper() + " "),
             "fresh": measure(0)}[mode]
    notes = {k: {"status": "pass", "note": k} for k in
             ("engagement", "tool_access", "removal", "cable_clearance")}
    result = review_adjustable_mount({"near": first, "far": other}, required_poses=["near", "far"], checks=notes)
    assert result["status"] == ("review_required" if mode == "fresh" else "blocked")
    assert result["reused_samples"] == (["far"] if mode in ("same", "copied", "padded") else [])
