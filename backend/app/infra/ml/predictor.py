from __future__ import annotations

from functools import lru_cache
import os
from pathlib import Path
import sys
from typing import List, Optional, Tuple

from flask import current_app
from PIL import Image as PILImage

from ...common.errors import AppError


torch = None
models = None
transforms = None
_IMPORT_ERROR = None


def _try_import_runtime() -> None:
    global torch, models, transforms, _IMPORT_ERROR

    if torch is not None and models is not None and transforms is not None:
        return

    try:
        import torch as imported_torch
        from torchvision import models as imported_models
        from torchvision import transforms as imported_transforms

        torch = imported_torch
        models = imported_models
        transforms = imported_transforms
        _IMPORT_ERROR = None
        return
    except Exception as exc:
        _IMPORT_ERROR = exc

    vendor_dir = Path(__file__).resolve().parents[3] / "vendor_torch"
    torch_lib_dir = vendor_dir / "torch" / "lib"
    if vendor_dir.exists():
        if hasattr(os, "add_dll_directory") and torch_lib_dir.exists():
            os.add_dll_directory(str(torch_lib_dir))
        vendor_path = str(vendor_dir)
        if vendor_path not in sys.path:
            sys.path.insert(0, vendor_path)

    try:
        import torch as imported_torch
        from torchvision import models as imported_models
        from torchvision import transforms as imported_transforms

        torch = imported_torch
        models = imported_models
        transforms = imported_transforms
        _IMPORT_ERROR = None
    except Exception as exc:
        torch = None
        models = None
        transforms = None
        _IMPORT_ERROR = exc


_try_import_runtime()


class PredictorUnavailableError(AppError):
    status_code = 500
    code = "PREDICTOR_UNAVAILABLE"


class RecognitionPredictor:
    def __init__(self, model_path: str, labels: List[str]):
        self.model_path = model_path
        self.labels = labels
        self._model = None

    def predict(self, image: PILImage.Image) -> Tuple[str, float]:
        if torch is None or models is None or transforms is None:
            detail = str(_IMPORT_ERROR) if _IMPORT_ERROR is not None else "torch and torchvision are required for recognition"
            raise PredictorUnavailableError(f"recognition runtime is unavailable: {detail}")

        model = self._get_or_load_model()
        image_tensor = self._preprocess(image)

        with torch.no_grad():
            output = model(image_tensor)
            probabilities = torch.nn.functional.softmax(output, dim=1)
            _, predicted = torch.max(output, 1)

        predicted_idx = predicted.item()
        if predicted_idx < 0 or predicted_idx >= len(self.labels):
            predicted_idx = 0

        return self.labels[predicted_idx], float(probabilities[0][predicted_idx].item())

    def _get_or_load_model(self):
        if self._model is not None:
            return self._model

        if not current_app:
            raise PredictorUnavailableError("flask application context is required")

        if not self.model_path:
            raise PredictorUnavailableError("model path is not configured")

        model = models.resnet50(pretrained=False)
        model.fc = torch.nn.Linear(model.fc.in_features, len(self.labels))

        try:
            state_dict = torch.load(self.model_path, map_location=torch.device("cpu"))
        except FileNotFoundError as exc:
            raise PredictorUnavailableError(f"model file not found: {self.model_path}") from exc

        if hasattr(state_dict, "state_dict"):
            state_dict = state_dict.state_dict()

        model.load_state_dict(state_dict, strict=False)
        model.eval()
        self._model = model
        return self._model

    def _preprocess(self, image: PILImage.Image):
        pipeline = transforms.Compose(
            [
                transforms.Resize(256),
                transforms.CenterCrop(224),
                transforms.ToTensor(),
                transforms.Normalize(
                    mean=[0.485, 0.456, 0.406],
                    std=[0.229, 0.224, 0.225],
                ),
            ]
        )
        return pipeline(image).unsqueeze(0)


@lru_cache(maxsize=1)
def get_predictor() -> RecognitionPredictor:
    return RecognitionPredictor(
        model_path=current_app.config["MODEL_PATH"],
        labels=list(current_app.config["RECOGNITION_LABELS"]),
    )
