"""ShotForge - AI video prompt compiler & preflight checker."""
from .core import (MODEL_ALIASES, MODEL_PROFILES, Report, check_scene, check_shot,
                   compile_prompt, compile_scene, is_scene, load_shot, resolve_model)

__version__ = "0.4.0"
__all__ = ["MODEL_ALIASES", "MODEL_PROFILES", "Report", "check_scene", "check_shot",
           "compile_prompt", "compile_scene", "is_scene", "load_shot", "resolve_model",
           "__version__"]
