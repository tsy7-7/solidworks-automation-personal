"""Resume a single task-owned part across process restarts without duplicating it.

The manifest records durable stages only after a successful native save. It is
not permission to overwrite an unrelated existing file or close user documents.
COM writes to this job must be serialized by the caller.
"""
from __future__ import annotations
import json
from pathlib import Path

try:
    from .sw_connect import get_com_member as com
except ImportError:
    from sw_connect import get_com_member as com


class PartJobError(RuntimeError):
    pass


class PartJob:
    def __init__(self, session, output_path, *, job_id, parameters):
        self.session = session
        self.path = Path(output_path).resolve()
        self.manifest_path = self.path.with_suffix(".job.json")
        self.model = None
        self.preexisting_titles = [str(com(doc, "GetTitle")) for doc in (com(session.sw, "GetDocuments") or [])]
        if self.manifest_path.exists():
            self.state = json.loads(self.manifest_path.read_text(encoding="utf-8"))
            if (self.state["job_id"] != job_id or self.state["output_path"] != str(self.path)
                    or self.state["parameters"] != parameters):
                raise PartJobError("Job identity/parameters differ; use a distinct output or an explicit parameter-edit workflow")
            self.model = session.sw.GetOpenDocumentByName(str(self.path))
            if self.model is None:
                if not self.path.exists():
                    raise PartJobError("Manifest exists but part is missing; refusing to create a duplicate")
                self.model = session.open(str(self.path), silent=True)
        else:
            if self.path.exists() or session.sw.GetOpenDocumentByName(str(self.path)) is not None:
                raise PartJobError("Output already exists without this job's manifest")
            self.path.parent.mkdir(parents=True, exist_ok=True)
            # Write ownership intent before creating a document, so a later retry
            # never silently creates another part after a failed initial save.
            self.state = {"schema_version": 1, "job_id": job_id, "output_path": str(self.path),
                          "parameters": parameters, "stages": {}, "created_title": None}
            self._write()
            self.model = session.new_part()
            if self.model is None:
                raise PartJobError("NewPart returned None")
            self.state["created_title"] = str(com(self.model, "GetTitle"))
            self._write()
            self.checkpoint()
        session.model = self.model
        session.activate(self.model)

    def _write(self):
        temporary = self.manifest_path.with_suffix(".json.tmp")
        temporary.write_text(json.dumps(self.state, ensure_ascii=False, indent=2), encoding="utf-8")
        temporary.replace(self.manifest_path)

    def checkpoint(self):
        if not self.session.save(self.model, str(self.path)):
            raise PartJobError("Native checkpoint save failed; keeping the same document for repair")
        if not self.path.is_file() or self.path.stat().st_size == 0:
            raise PartJobError("Checkpoint did not produce a nonempty native file")

    def stage(self, name, build, *, validate, repair=None, max_attempts=2):
        """Require independent validation; never silently replay a partial stage.

validate(model) checks expected named features, sketch status and geometry.
After failure, an explicit repair callback must inspect/reuse the partial stage.
It must not create another document. Completed stages are validated and skipped.
"""
        record = self.state["stages"].get(name)
        self.session.activate(self.model)
        if record and record["status"] == "complete":
            if not validate(self.model):
                raise PartJobError(f"Completed stage {name} no longer validates")
            return {"stage": name, "resumed": True}
        attempts = int(record.get("attempts", 0)) if record else 0
        if record and repair is None:
            raise PartJobError(f"Stage {name} is partial; inspect it and provide repair(model), do not restart NewPart")
        if attempts >= max_attempts:
            raise PartJobError(f"Stage {name} retry limit reached; inspect the saved part before retrying")
        record = {"status": "running", "attempts": attempts + 1}
        self.state["stages"][name] = record
        self._write()
        before_count = int(com(self.session.sw, "GetDocumentCount"))
        try:
            (repair if attempts else build)(self.model)
            if int(com(self.session.sw, "GetDocumentCount")) != before_count:
                raise PartJobError("A stage changed document count; inspect ownership before closing any document")
            if Path(str(com(self.model, "GetPathName"))).resolve() != self.path:
                raise PartJobError("Stage changed the managed document path")
            if not validate(self.model):
                raise PartJobError(f"Stage {name} failed its acceptance checks")
            self.checkpoint()
            record["status"] = "complete"
        except Exception as exc:
            record["status"] = "partial"
            record["error"] = str(exc)
            raise
        finally:
            self._write()
        return {"stage": name, "resumed": False}

    def close(self):
        """Close only this saved task part; never call CloseAllDocuments/ExitApp."""
        self.checkpoint()
        return self.session.close(self.model)
