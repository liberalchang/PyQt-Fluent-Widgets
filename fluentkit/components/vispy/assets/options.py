# coding:utf-8
"""三维场景资源读取选项定义"""

from dataclasses import dataclass
import math
from typing import Any, Optional, Union


@dataclass
class ReadOptions:
    """资源读取选项（不按文件名猜测单位或业务坐标）"""

    sample_step: int = 1
    max_points: Optional[int] = None
    scale: float = 1.0
    target_up: Optional[str] = None
    convert_yup_to_zup: Optional[bool] = None
    image_plane_scale: float = 1.0
    image_plane: str = "xz"
    flip_image_v: bool = True
    allow_open3d: bool = True
    format_hint: Optional[Union[Any, str]] = None

    def normalized_step(self) -> int:
        step = int(self.sample_step)
        if step < 1:
            raise ValueError(f"sample_step 必须 >= 1，当前为 {self.sample_step}")
        return step

    def normalized_scale(self) -> float:
        s = float(self.scale)
        if not math.isfinite(s) or s <= 0.0:
            raise ValueError(f"scale 必须为正有限数，当前为 {self.scale}")
        return s

    def normalized_image_scale(self) -> float:
        s = float(self.image_plane_scale)
        if not math.isfinite(s) or s <= 0.0:
            raise ValueError(f"image_plane_scale 必须为正有限数，当前为 {self.image_plane_scale}")
        return s
