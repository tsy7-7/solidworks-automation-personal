"""SolidWorks 语义实体引用。

把特征名、实体类型和几何签名组合成可审计引用，逐步减少对 Face1/Edge1
和屏幕坐标的依赖。模块不猜测 COM API；调用方负责提供候选实体的元数据。
"""
from __future__ import annotations

import hashlib
import json
import numbers
from dataclasses import asdict, dataclass
from typing import Any, Iterable, Mapping


@dataclass(frozen=True)
class SemanticEntityReference:
    """@brief 可序列化的语义实体引用。"""

    entity_type: str
    feature_name: str | None = None
    geometry_signature: str | None = None

    def to_dict(self) -> dict[str, Any]:
        """@brief 转为任务证据 JSON。"""
        return asdict(self)


def geometry_signature(values: Any, precision: int = 6) -> str:
    """@brief 对几何摘要做稳定哈希，避免把屏幕坐标写入任务。"""

    def normalize(value: Any) -> Any:
        if isinstance(value, numbers.Real) and not isinstance(value, bool):
            return round(float(value), precision)
        if isinstance(value, (list, tuple)):
            return [normalize(item) for item in value]
        if isinstance(value, Mapping):
            return {str(key): normalize(value[key]) for key in sorted(value, key=str)}
        return value

    canonical = json.dumps(normalize(values), ensure_ascii=False, separators=(",", ":"), sort_keys=True)
    return hashlib.sha256(canonical.encode("utf-8")).hexdigest()[:24]


def reference_from_metadata(entity_type: str, feature_name: str | None = None, geometry: Any = None) -> SemanticEntityReference:
    """@brief 从特征名、类型和几何摘要创建引用。"""
    return SemanticEntityReference(
        entity_type=str(entity_type),
        feature_name=str(feature_name) if feature_name else None,
        geometry_signature=geometry_signature(geometry) if geometry is not None else None,
    )


def resolve_semantic_reference(
    reference: SemanticEntityReference,
    candidates: Iterable[Mapping[str, Any]],
) -> dict[str, Any]:
    """只接受类型和全部已提供的标识匹配的实体。得分仅作诊断。"""
    matches, incomplete = [], []
    for candidate in candidates:
        if not reference.entity_type or candidate.get("entity_type", candidate.get("type")) != reference.entity_type:
            continue
        name = candidate.get("feature_name", candidate.get("name"))
        signature = candidate.get("geometry_signature")
        if reference.feature_name and name != reference.feature_name:
            continue
        if reference.geometry_signature and not signature:
            incomplete.append(candidate)
        elif not reference.geometry_signature or signature == reference.geometry_signature:
            matches.append(candidate)
    score = 4 + (3 if reference.feature_name else 0) + (5 if reference.geometry_signature else 0)
    if not matches and len(incomplete) < 2:
        return {"status": "not_found", "reference": reference.to_dict(), "candidates": []}
    if len(matches) != 1 or incomplete or score == 4:
        return {"status": "ambiguous", "score": score if matches else score - 5,
                "reference": reference.to_dict(), "candidates": [dict(item) for item in matches + incomplete]}
    return {"status": "resolved", "score": score, "reference": reference.to_dict(), "entity": dict(matches[0])}
