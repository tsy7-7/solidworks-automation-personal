"""只读核验已保存、已隔离的零件工作副本。禁止用活动窗口猜目标。"""
from dataclasses import dataclass
from pathlib import Path

try:
    from .sw_connect import get_com_member as read
    from .sw_entity_reference import resolve_semantic_reference
except ImportError:
    from sw_connect import get_com_member as read
    from sw_entity_reference import resolve_semantic_reference


class WriteBlocked(RuntimeError):
    """调用方必须停止，不能自动激活、重放写入或关闭文档。"""


def process_started(pid):
    """返回进程创建时间。读取失败时不降级为只匹配 PID。"""
    import win32api
    import win32process
    handle = win32api.OpenProcess(0x1000, False, pid)
    try:
        return win32process.GetProcessTimes(handle)["CreationTime"].isoformat()
    finally:
        handle.Close()


def _part_path(value):
    path = Path(value)
    if not path.is_absolute() or path.suffix.lower() != ".sldprt" or not path.is_file():
        raise WriteBlocked("工作副本和源零件都需要已保存的 SLDPRT 完整路径")
    return path.resolve(strict=True)


@dataclass(frozen=True)
class PartTarget:
    source: str
    copy: str
    configuration: str
    pid: int
    started: str

    def check(self, sw, *, own_changes=False):
        """返回核验过的当前文档。每次写入和保存前重读，不激活任何窗口。"""
        try:
            original, target = _part_path(self.source), _part_path(self.copy)
            if original.samefile(target):
                raise WriteBlocked("工作副本指向原件")
            if not self.configuration.strip() or type(own_changes) is not bool:
                raise WriteBlocked("配置或修改归属不明确")
            if (type(self.pid) is not int or self.pid <= 0 or not self.started
                    or read(sw, "GetProcessID") != self.pid or process_started(self.pid) != self.started):
                raise WriteBlocked("实例或启动时间变化")
            # ActiveDoc 是 COM 属性，不能对返回的 dispatch 对象调用默认方法。
            doc = sw.ActiveDoc
            if doc is None or read(doc, "GetType") != 1 or _part_path(read(doc, "GetPathName")) != target:
                raise WriteBlocked("活动文档不是指定零件副本")
            if doc.ConfigurationManager.ActiveConfiguration.Name != self.configuration:
                raise WriteBlocked("活动配置不一致")
            if read(doc, "IsOpenedReadOnly") is not False:
                raise WriteBlocked("只读状态不允许写入")
            dirty = read(doc, "GetSaveFlag")
            if type(dirty) is not bool or (dirty and not own_changes):
                raise WriteBlocked("未保存修改归属未确认")
            return doc
        except WriteBlocked:
            raise
        except Exception as exc:
            raise WriteBlocked(f"无法核对工作副本，已停止写入：{exc}") from exc

    def face(self, sw, reference, scan_faces, *, own_changes=False):
        """scan_faces(doc) 现场重扫，候选用 face 字段携带本次 COM 面对象。"""
        if not reference.geometry_signature or reference.entity_type != "planar_face":
            raise WriteBlocked("必须先独立确认目标平面几何签名")
        doc = self.check(sw, own_changes=own_changes)
        result = resolve_semantic_reference(reference, scan_faces(doc))
        face = result.get("entity", {}).get("face")
        if result["status"] != "resolved" or face is None:
            raise WriteBlocked("安装面缺失或不唯一，重新测量，禁止复用旧面号")
        self.check(sw, own_changes=own_changes)
        return face
