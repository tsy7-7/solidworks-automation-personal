"""Behavioral regressions: never silently accept bad sketches or duplicate a part."""
from pathlib import Path
from types import SimpleNamespace
import pytest
from scripts.sw_part_job import PartJob, PartJobError
from scripts import sw_parametric as parametric
from scripts.sw_review import evaluate_review_report


class FakeModel:
    def __init__(self):
        self.path = ''
        self.features = []
    def GetTitle(self):
        return 'test-part'
    def GetPathName(self):
        return self.path


class FakeSession:
    def __init__(self):
        self.documents = []
        self.new_count = 0
        self.sw = SimpleNamespace(GetDocuments=lambda: self.documents,
                                  GetDocumentCount=lambda: len(self.documents),
                                  GetOpenDocumentByName=self.get_open)
    def get_open(self, path):
        return next((d for d in self.documents if d.path == path), None)
    def new_part(self):
        self.new_count += 1
        doc = FakeModel()
        self.documents.append(doc)
        return doc
    def save(self, model, path):
        Path(path).write_bytes(b'native-checkpoint-fixture')
        model.path = path
        return True
    def activate(self, model):
        self.model = model
    def open(self, *args, **kwargs):
        raise AssertionError('already-open model must be reused')


def make_job(tmp_path, session, **kwargs):
    return PartJob(session, tmp_path / 'part.SLDPRT', job_id='part', parameters=kwargs or {'length': 20})


def test_partial_stage_preserves_model_and_requires_explicit_repair(tmp_path):
    session = FakeSession()
    job = make_job(tmp_path, session)
    def build(m):
        m.features.append('body')
        raise ValueError('failure after geometry')
    valid = lambda m: m.features == ['body']
    with pytest.raises(ValueError):
        job.stage('body', build, validate=valid)
    resumed = make_job(tmp_path, session)
    assert resumed.model is job.model
    with pytest.raises(PartJobError, match='partial'):
        resumed.stage('body', build, validate=valid)
    resumed.stage('body', build, validate=valid, repair=lambda m: None)
    resumed.stage('body', lambda m: pytest.fail('completed stage replayed'), validate=valid)
    assert session.new_count == 1
    assert resumed.model.features == ['body']


def test_existing_output_and_parameter_changes_never_create_new_part(tmp_path):
    session = FakeSession()
    job = make_job(tmp_path, session)
    with pytest.raises(PartJobError, match='identity'):
        make_job(tmp_path, session, length=30)
    assert session.new_count == 1
    job.manifest_path.unlink()
    with pytest.raises(PartJobError, match='exists'):
        make_job(tmp_path, session)
    assert session.new_count == 1


def test_failed_initial_save_prevents_duplicate_on_retry(tmp_path):
    session = FakeSession()
    session.save = lambda *args: False
    with pytest.raises(PartJobError, match='save failed'):
        make_job(tmp_path, session)
    with pytest.raises(PartJobError, match='missing'):
        make_job(tmp_path, session)
    assert session.new_count == 1


def test_document_growth_blocks_stage_without_closing_user_documents(tmp_path):
    session = FakeSession()
    user_doc = FakeModel()
    session.documents.append(user_doc)
    job = make_job(tmp_path, session)
    with pytest.raises(PartJobError, match='document count'):
        job.stage('bad', lambda m: session.new_part(), validate=lambda m: True)
    assert user_doc in session.documents
    assert job.state['stages']['bad']['status'] == 'partial'


@pytest.mark.parametrize('state,exempt,expected', [(2,False,'fail'), (3,False,'pass'),
    (4,True,'fail'), (1,True,'fail'), (5,True,'fail'), (2,True,'pass')])
def test_readback_constraint_state_controls_acceptance(monkeypatch, state, exempt, expected):
    feature = SimpleNamespace(Name='Profile', GetTypeName2='ProfileFeature')
    monkeypatch.setattr(parametric, 'walk_features', lambda m: iter([feature]))
    monkeypatch.setattr(parametric, 'sketch_evidence', lambda f: {
        'name': f.Name, 'constraint_code': state, 'fully_defined': state == 3, 'driving_dimension_count': 1})
    report = parametric.inspect_parametric_sketches(object(), reference_sketches={'Profile': 'reference only'} if exempt else None)
    assert report['status'] == expected


def test_read_errors_never_become_reference_exemptions(monkeypatch):
    feature = SimpleNamespace(Name='Profile', GetTypeName2='ProfileFeature')
    monkeypatch.setattr(parametric, 'walk_features', lambda m: iter([feature]))
    def broken(f):
        raise RuntimeError('COM read failed')
    monkeypatch.setattr(parametric, 'sketch_evidence', broken)
    assert parametric.inspect_parametric_sketches(object(), reference_sketches={'Profile': 'reference'})['status'] == 'fail'


def test_reference_dimension_is_not_editable():
    model = SimpleNamespace(Parameter=lambda n: SimpleNamespace(DrivenState=1, ReadOnly=False))
    with pytest.raises(parametric.ParametricSketchError, match='non-editable'):
        parametric.require_driving_dimensions(model, ['Width@Profile'])


def test_fully_fixed_sketch_without_driving_dimensions_does_not_pass(monkeypatch):
    feature = SimpleNamespace(Name='FixedProfile', GetTypeName2='ProfileFeature')
    monkeypatch.setattr(parametric, 'walk_features', lambda m: iter([feature]))
    monkeypatch.setattr(parametric, 'sketch_evidence', lambda f: {
        'name': f.Name, 'constraint_code': 3, 'fully_defined': True, 'driving_dimension_count': 0})
    assert parametric.inspect_parametric_sketches(object())['status'] == 'fail'
    assert parametric.inspect_parametric_sketches(object(), reference_sketches={'FixedProfile': 'externally derived reference'})['status'] == 'pass'


def test_final_review_rejects_under_defined_sketches():
    report = evaluate_review_report({'checks': {'parametric_sketches_fully_defined': False}})
    assert report['status'] == 'fail'
    assert any(i['code'] == 'sketches_not_fully_defined' for i in report['issues'])


def test_default_sketch_context_checks_definition_and_exits_on_failure(monkeypatch):
    from scripts import sw_part
    events = []
    monkeypatch.setattr(sw_part, 'start_sketch', lambda *a: events.append('start'))
    monkeypatch.setattr(sw_part, '_capture_sketch_ref', lambda *a, **k: SimpleNamespace(name='Profile'))
    monkeypatch.setattr(sw_part, 'end_sketch', lambda *a, **k: events.append('end'))
    def reject(*a):
        events.append('validate')
        raise parametric.ParametricSketchError('under defined')
    monkeypatch.setattr(parametric, 'fully_define_active_sketch', reject)
    with pytest.raises(parametric.ParametricSketchError):
        with sw_part.sketch(object()):
            events.append('draw')
    assert events == ['start', 'draw', 'validate', 'end']


def test_dimension_prompt_preference_is_restored_on_api_failure(monkeypatch):
    import win32com.client
    events = []
    setting = [True]
    def set_toggle(n, v):
        setting[0] = v
        events.append(v)
        return False  # SW can report False although the desired state is set.
    app = SimpleNamespace(GetUserPreferenceToggle=lambda n: setting[0],
                          SetUserPreferenceToggle=set_toggle)
    monkeypatch.setattr(win32com.client, 'GetActiveObject', lambda n: app)
    def fail(*args):
        raise RuntimeError('dimension API failed')
    model = SimpleNamespace(ClearSelection2=lambda b: None,
                            SelectionManager=SimpleNamespace(CreateSelectData=lambda: SimpleNamespace()),
                            AddDiameterDimension2=fail)
    entity = SimpleNamespace(Select4=lambda a, d: True)
    with pytest.raises(RuntimeError, match='dimension API failed'):
        parametric.add_driving_dimension(model, [entity], 'Diameter', 4,
                                        kind='diameter', text_position_mm=(20, 15))
    assert events == [False, True]


def test_manual_end_sketch_also_validates_and_exits_on_failure(monkeypatch):
    from scripts import sw_part
    events = []
    model = SimpleNamespace(SketchManager=SimpleNamespace(InsertSketch=lambda b: events.append('exit')))
    monkeypatch.setattr(sw_part, '_capture_sketch_ref', lambda *a, **k: None)
    def reject(*a):
        raise parametric.ParametricSketchError('no dimensions')
    monkeypatch.setattr(parametric, 'fully_define_active_sketch', reject)
    with pytest.raises(parametric.ParametricSketchError):
        sw_part.end_sketch(model)
    assert events == ['exit']


def test_activate_verifies_actual_document_instead_of_only_return_value():
    from scripts.sw_session import SolidWorksSession
    target = SimpleNamespace(GetTitle=lambda: 'part', GetPathName=lambda: 'part.sldprt')
    other = SimpleNamespace(GetTitle=lambda: 'assembly', GetPathName=lambda: 'assembly.sldasm')
    session = SolidWorksSession.__new__(SolidWorksSession)
    def pretend_activate(title, pref, option, error):
        assert option == 1  # Never wait for swUserDecision in an automation stage.
        return target
    session.sw = SimpleNamespace(ActivateDoc3=pretend_activate, ActiveDoc=other)
    with pytest.raises(RuntimeError, match='Cannot activate'):
        session.activate(target)
    session.sw.ActiveDoc = target
    assert session.activate(target) is target
