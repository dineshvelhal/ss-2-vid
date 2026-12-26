"""Data classes and exceptions shared by the whole library."""
from __future__ import annotations


class Ss2vidError(Exception):
    """Base class for every error the library raises on purpose."""


class EncodeError(Ss2vidError):
    """FFmpeg could not produce the video."""
