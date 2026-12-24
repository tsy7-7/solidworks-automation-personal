# 工作副本和目标面

只讨论设计时不改模型。修改已有零件前，按用户指定的源文件、工作副本、目标配置和已确认的工作进程建立记录。用进程号加启动时间区分多个实例。先查源件和依赖的未保存状态，磁盘旧版不能覆盖内存新改动。核实副本所有可写引用已重定向，原件、库件只读。装配体和工程图另核引用树和配置，不套用零件检查器。

## 现有零件写入前

先用 `Get-Process -Name SLDWORKS | Select-Object Id,StartTime,Responding` 识别实例。必须独立核实 PID 与指定窗口的对应关系。从已确认的 PID 保存一次启动时间，重试时复用原记录，禁止用当时的活动窗口重新生成预期值。只允许一个写入者。

```python
from sw_write_guard import PartTarget, process_started
from sw_entity_reference import reference_from_metadata

target = PartTarget(source_path, copy_path, config_name, work_pid, process_started(work_pid))
part = session.checked_part(target)
reference = reference_from_metadata("planar_face", geometry=confirmed_signature)
face = target.face(session.sw, reference, scan_faces)
```

- `confirmed_signature` 由已确认的接口独立取得。至少包含统一坐标系的有向法向、平面位置及边界或邻接特征，统一毫米和舍入规则。`scan_faces(part)` 每次重新枚举，针对实际测得的每个平面返回 `{**reference_from_metadata("planar_face", geometry=measured).to_dict(), "face": face_object}`。不要将预期签名填到候选，也不要用 Face7 或同名标题代替实测。改孔后面积、边界可能变化，需复核新签名。
- 选择前、切除前及保存前分别重读，使用返回的文档对象，检查选择返回值、选择标记和数量。首次检查必须干净。只在同一独占阶段内、明确是本任务刚产生的修改时，才向后续核验传 `own_changes=True`。该参数不证明归属。重连或用户接管后禁止沿用。
- 检查器不自动隔离文件、不锁进程，也不能侦测全部人工接管。用户正在改图、阻塞弹窗、串用引用、RPC 中断或保存结果不明时，立即停写并记录最后成功阶段。仅做离线分析。禁止关闭其他窗口、结束进程、盲目重试或为过检查强制激活目标。

SW2026 本机 Interop 34.0.0.5070 核对了 GetProcessID、ActiveDoc、GetType、GetPathName、ConfigurationManager.ActiveConfiguration.Name、IsOpenedReadOnly 和 GetSaveFlag。离线模拟覆盖切窗与状态变化，具体 COM 环境仍须复核。
