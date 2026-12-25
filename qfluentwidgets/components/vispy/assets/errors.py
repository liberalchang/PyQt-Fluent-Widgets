# coding:utf-8
"""三维场景资产读取与处理的结构化异常定义"""

from typing import Any, Dict, Optional, Union


class SceneError(Exception):
    """结构化三维场景读取/处理异常"""

    def __init__(
        self,
        reason: str,
        *,
        code: str = "READ_ERROR",
        source: str = "",
        asset_format: Optional[Union[Any, str]] = None,
        hint: str = "",
        job_id: str = "",
    ):
        self.code = code
        self.source = source
        if hasattr(asset_format, "value"):
            self.asset_format = asset_format.value
        else:
            self.asset_format = asset_format or ""
        self.reason = reason
        self.hint = hint
        self.job_id = job_id
        msg = reason
        if hint:
            msg = f"{reason}（建议：{hint}）"
        super().__init__(msg)

    def to_dict(self) -> Dict[str, str]:
        return {
            "code": self.code,
            "source": self.source,
            "format": self.asset_format,
            "reason": self.reason,
            "hint": self.hint,
            "job_id": self.job_id,
        }
