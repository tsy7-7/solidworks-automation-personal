"""标准基准面的草图坐标 <-> 模型坐标映射（纯数学，不依赖 COM）。

SolidWorks 默认坐标：X 向右，Y 向上，Z 指向屏幕外。
草图局部 (x, y) 与模型的对应关系**不是**直观的“同名轴”：

  前视 Front : 草图x=模型X, 草图y=模型Y, 法向=+Z
  上视 Top   : 草图x=模型X, 草图y=模型-Z, 法向=+Y   <- 草图y 与模型Z 反号
  右视 Right : 草图x=模型-Z, 草图y=模型Y, 法向=+X   <- 草图x 与模型Z 反号

依据：2060 角码复盘中 B-Rep 回读的孔轴线——上视草图 (25,16) 对应模型 (25,0,-16)，
右视草图 (6,28) 对应模型 (·,28,-6)；三个坐标系均满足 x_草图 × y_草图 = 法向（右手系）。
所有长度单位由调用者保持一致（毫米进毫米出，或米进米出）。
"""
from __future__ import annotations
import math


def parallel_axes(left, right):
    """无向轴线平行筛查。沿用同轴孔分组的点积容差，非加工公差。"""
    def unit(values):
        if isinstance(values, (str, bytes, dict)):
            return None
        try:
            x, y, z = map(float, values)
        except (TypeError, ValueError, OverflowError):
            return None
        length = math.hypot(x, y, z)
        if not math.isfinite(length) or length <= 1e-12:
            return None
        return (x / length, y / length, z / length)

    a, b = unit(left), unit(right)
    return a is not None and b is not None and abs(sum(x * y for x, y in zip(a, b))) >= 1 - 1e-5

# 每个平面: (草图x轴的模型方向, 草图y轴的模型方向, 法向)
_PLANES = {
    "front": ((1, 0, 0), (0, 1, 0), (0, 0, 1)),
    "top": ((1, 0, 0), (0, 0, -1), (0, 1, 0)),
    "right": ((0, 0, -1), (0, 1, 0), (1, 0, 0)),
}

_ALIASES = {
    "front": "front", "front plane": "front", "前视": "front", "前视基准面": "front",
    "top": "top", "top plane": "top", "上视": "top", "上视基准面": "top",
    "right": "right", "right plane": "right", "右视": "right", "右视基准面": "right",
}


def plane_key(plane_name: str) -> str:
    """把 'Front Plane' / '上视基准面' 等名称规范成 front/top/right。"""
    key = _ALIASES.get(str(plane_name).strip().lower())
    if key is None:
        raise ValueError(f"不是标准基准面: {plane_name!r}（仅支持前/上/右视，其他面请先查证变换）")
    return key


def plane_axes(plane_name: str):
    """返回 (x轴方向, y轴方向, 法向)，均为模型坐标单位向量。"""
    return _PLANES[plane_key(plane_name)]


def sketch_to_model(plane_name: str, x: float, y: float, offset: float = 0.0):
    """草图点 (x, y) 加沿法向偏移 offset，换算为模型坐标 (X, Y, Z)。"""
    ax, ay, an = plane_axes(plane_name)
    return tuple(x * ax[i] + y * ay[i] + offset * an[i] for i in range(3))


def model_to_sketch(plane_name: str, point):
    """模型点 (X, Y, Z) 换算为 (草图x, 草图y, 沿法向偏移)。"""
    ax, ay, an = plane_axes(plane_name)
    p = [float(v) for v in point[:3]]
    return tuple(sum(p[i] * axis[i] for i in range(3)) for axis in (ax, ay, an))
