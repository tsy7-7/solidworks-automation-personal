from types import SimpleNamespace as Obj
import pytest

from scripts import sw_write_guard as guard
from scripts.sw_entity_reference import reference_from_metadata, resolve_semantic_reference


@pytest.fixture
def job(tmp_path, monkeypatch):
    src = tmp_path / "base.SLDPRT"
    copy = tmp_path / "copy" / src.name
    copy.parent.mkdir()
    for path in (src, copy):
        path.write_bytes(b"dummy")
    doc = Obj(GetType=lambda: 1, GetPathName=str(copy), IsOpenedReadOnly=False,
              GetSaveFlag=False, ConfigurationManager=Obj(ActiveConfiguration=Obj(Name="A")))
    sw = Obj(ActiveDoc=doc, GetProcessID=lambda: 42)
    monkeypatch.setattr(guard, "process_started", lambda pid: "start")
    return guard.PartTarget(str(src), str(copy), "A", 42, "start"), sw


@pytest.mark.parametrize("mutation", ["wrong_path", "readonly", "dirty", "config", "pid",
                                       "restart", "unknown", "missing", "same_file", "doc_type"])
def test_blocks_drift(job, mutation, monkeypatch):
    t, sw = job
    doc = sw.ActiveDoc
    assert t.check(sw) is doc
    if mutation == "wrong_path":
        doc.GetPathName = t.source
    elif mutation == "readonly":
        doc.IsOpenedReadOnly = True
    elif mutation == "dirty":
        doc.GetSaveFlag = True
        assert t.check(sw, own_changes=True) is doc
    elif mutation == "config":
        doc.ConfigurationManager.ActiveConfiguration.Name = "B"
    elif mutation == "pid":
        sw.GetProcessID = 7
    elif mutation == "restart":
        monkeypatch.setattr(guard, "process_started", lambda pid: "later")
    elif mutation == "unknown":
        doc.GetSaveFlag = None
    elif mutation == "missing":
        sw.ActiveDoc = None
    elif mutation == "same_file":
        t = guard.PartTarget(t.copy, t.copy, "A", 42, "start")
    else:
        doc.GetType = 2
    with pytest.raises(guard.WriteBlocked):
        t.check(sw)


def test_only_one_matching_plane_allowed(job):
    t, sw = job
    ref = reference_from_metadata("planar_face", "base", {"normal": [0, 0, 1]})
    ok = dict(ref.to_dict(), face=object())
    wrong = dict(ok, geometry_signature="wall")
    assert t.face(sw, ref, lambda _: [wrong, ok]) is ok["face"]
    for bad in ([wrong], [dict(ok, entity_type="edge")], [dict(ok, feature_name="wall")],
                [ok, ok], [], [dict(ok, face=None)]):
        with pytest.raises(guard.WriteBlocked):
            t.face(sw, ref, lambda _: bad)
    bare = reference_from_metadata("planar_face")
    assert resolve_semantic_reference(bare, [ok])["status"] != "resolved"
    with pytest.raises(guard.WriteBlocked):
        t.face(sw, bare, lambda _: [ok])


def test_user_switch_during_scan(job):
    t, sw = job
    ref = reference_from_metadata("planar_face", geometry={"z": 0})
    def scan(doc):
        sw.ActiveDoc = None
        return [dict(ref.to_dict(), face=object())]
    with pytest.raises(guard.WriteBlocked):
        t.face(sw, ref, scan)


@pytest.mark.parametrize("wrong", ["returned", "current", "none"])
def test_activate_checks_both_documents_before_binding(wrong):
    from scripts.sw_session import SolidWorksSession
    session = SolidWorksSession.__new__(SolidWorksSession)
    intended = Obj(GetTitle="bracket", GetPathName="copy/bracket.SLDPRT")
    other = Obj(GetTitle="bracket", GetPathName="original/bracket.SLDPRT")
    session.model = None
    session.sw = Obj(ActiveDoc=other if wrong == "current" else intended,
                     ActivateDoc3=lambda *args: other if wrong == "returned" else intended)
    if wrong == "none":
        assert session.activate(intended) is intended
    else:
        with pytest.raises(RuntimeError):
            session.activate(intended)
        assert session.model is None
