"""Project-specific CV content generation."""

from .content_builder import build_general_cv, build_project_cv
from .models import CVContent, CVProject

__all__ = ["CVContent", "CVProject", "build_general_cv", "build_project_cv"]
