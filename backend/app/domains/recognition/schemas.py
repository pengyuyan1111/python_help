from dataclasses import dataclass


@dataclass
class RecognitionResult:
    token: str
    predicted_label: str
    confidence: float
    temp_image_path: str
    original_filename: str
    mime_type: str
    size_bytes: int

    def to_dict(self) -> dict:
        return {
            "token": self.token,
            "predicted_label": self.predicted_label,
            "confidence": self.confidence,
            "temp_image_path": self.temp_image_path,
            "original_filename": self.original_filename,
            "mime_type": self.mime_type,
            "size_bytes": self.size_bytes,
        }
