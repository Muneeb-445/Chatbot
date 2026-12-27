"""Local OCR for scanned pages. The models come with the package, so it works offline."""

from __future__ import annotations

import logging
from functools import lru_cache
from typing import TYPE_CHECKING

import numpy as np

from app.core.config import get_settings
from app.core.logging_config import log_event

if TYPE_CHECKING:
    from PIL.Image import Image
    from rapidocr import RapidOCR

logger = logging.getLogger("chatbot.ocr")


@lru_cache(maxsize=1)
def _get_engine() -> RapidOCR:
    """Load the OCR models once, and only when the first scanned page arrives."""
    from rapidocr import RapidOCR

    log_event(logger, "info", "ocr_model_loading", "Loading OCR models")
    return RapidOCR(
        params={
            "EngineConfig.onnxruntime.intra_op_num_threads": get_settings().MAX_CPU_THREADS,
            "EngineConfig.onnxruntime.inter_op_num_threads": 1,
            "Global.use_cls": False,  # skips detecting upside-down lines, to save CPU time
            "Global.log_level": "error",
        }
    )


def read_text(image: Image) -> str:
    """Return the text in an image, one line per detected line."""
    pixels = np.asarray(image.convert("RGB"))[:, :, ::-1]  # the models expect BGR
    return "\n".join(_get_engine()(pixels).txts or [])
