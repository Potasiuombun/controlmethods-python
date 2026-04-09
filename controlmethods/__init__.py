"""ControlMethods: Pure-Python perceptual audio processing model."""

from controlmethods.perceptual_model import (
    PerceptualModel,
    gammatone_filter_response,
    interpolated_threshold_of_hearing,
    ISO226_FREQ,
    ISO226_SPL,
)

__version__ = "0.1.0"
__author__ = "Tudor Hind"
__all__ = [
    "PerceptualModel",
    "gammatone_filter_response",
    "interpolated_threshold_of_hearing",
    "ISO226_FREQ",
    "ISO226_SPL",
]
