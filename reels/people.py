"""Detect people in footage with YOLOX-s (Apache-2.0)."""
import hashlib
from pathlib import Path

import cv2
import numpy as np

from .quran import download

MODEL_URL = "https://github.com/Megvii-BaseDetection/YOLOX/releases/download/0.1.1rc0/yolox_s.onnx"
MODEL_SHA = "c5c2d13e59ae883e6af3b45daea64af4833a4951c92d116ec270d9ddbe998063"
MODEL = Path.home() / ".cache" / "quran-reels" / "yolox_s.onnx"
THRESHOLD, SIZE = 0.30, 640  # low on purpose: rejecting good footage is cheaper than showing a person
_session = None


def _net():
    global _session
    if _session is None:
        import onnxruntime
        if not MODEL.exists():
            MODEL.parent.mkdir(parents=True, exist_ok=True)
            download(MODEL_URL, MODEL)
        if hashlib.sha256(MODEL.read_bytes()).hexdigest() != MODEL_SHA:
            MODEL.unlink()
            raise RuntimeError("Person detector file is damaged; run again")
        _session = onnxruntime.InferenceSession(str(MODEL), providers=["CPUExecutionProvider"])
    return _session


def person_score(image: np.ndarray) -> float:
    r = SIZE / max(image.shape[:2])
    small = cv2.resize(image, None, fx=r, fy=r)
    canvas = np.full((SIZE, SIZE, 3), 114, np.float32)
    canvas[: small.shape[0], : small.shape[1]] = small[:SIZE, :SIZE]
    net = _net()
    out = net.run(None, {net.get_inputs()[0].name: canvas.transpose(2, 0, 1)[None]})[0][0]
    return float((out[:, 4] * out[:, 5]).max())


def has_person(video: Path, samples: int = 12) -> bool:
    cap = cv2.VideoCapture(str(video))
    total, checked = int(cap.get(cv2.CAP_PROP_FRAME_COUNT)), 0
    for i in np.linspace(0, max(total - 2, 0), samples).astype(int):
        cap.set(cv2.CAP_PROP_POS_FRAMES, int(i))
        ok, frame = cap.read()
        if not ok:
            continue
        checked += 1
        h = frame.shape[0]
        # Halves as well as the full frame, so small distant people are easier to see.
        for part in (frame, frame[: h * 6 // 10], frame[h * 4 // 10:]):
            if person_score(part) >= THRESHOLD:
                return True
    if not checked:
        raise RuntimeError("Could not read the footage")
    return False
