from .base import Platform, Job, ApplyResult
from .wuyou import WuYouPlatform
from .zhaopin import ZhaoPinPlatform
from .liepin import LiePinPlatform
from .yingjiesheng import YingJieShengPlatform
from .boss import BossPlatform

PLATFORMS = {
    "51job": WuYouPlatform,
    "zhaopin": ZhaoPinPlatform,
    "liepin": LiePinPlatform,
    "yingjiesheng": YingJieShengPlatform,
    "boss": BossPlatform,
}


def get_platform(name: str) -> Platform:
    cls = PLATFORMS.get(name)
    if not cls:
        raise ValueError(f"Unknown platform: {name}, available: {list(PLATFORMS.keys())}")
    return cls()
