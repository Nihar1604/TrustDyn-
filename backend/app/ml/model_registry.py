"""Model registry managing lifecycle, versions, metrics, and artifact persistence."""

import json
import os
from dataclasses import asdict, dataclass
from datetime import datetime, timezone
from typing import Any, Dict, List, Optional

from app.core.config import get_settings


@dataclass
class ModelMetadata:
    """Metadata record for a trained ML model artifact."""

    model_name: str
    model_type: str
    version: str
    training_timestamp: str
    training_samples: int
    feature_count: int
    feature_names: List[str]
    metrics: Dict[str, Any]
    status: str = "ACTIVE"
    model_path: str = ""

    def to_dict(self) -> Dict[str, Any]:
        return asdict(self)

    @classmethod
    def from_dict(cls, data: Dict[str, Any]) -> "ModelMetadata":
        return cls(
            model_name=data.get("model_name", "unknown"),
            model_type=data.get("model_type", "unknown"),
            version=data.get("version", "1.0.0"),
            training_timestamp=data.get("training_timestamp", datetime.now(timezone.utc).isoformat()),
            training_samples=int(data.get("training_samples", 0)),
            feature_count=int(data.get("feature_count", 0)),
            feature_names=list(data.get("feature_names", [])),
            metrics=dict(data.get("metrics", {})),
            status=data.get("status", "ACTIVE"),
            model_path=data.get("model_path", ""),
        )


class MLModelRegistry:
    """Central registry tracking trained model artifacts and versions on disk."""

    def __init__(self, registry_dir: Optional[str] = None):
        settings = get_settings()
        self.registry_dir = registry_dir or os.path.abspath(settings.ml_model_dir)
        self.manifest_path = os.path.join(self.registry_dir, "manifest.json")
        self._ensure_dir()

    def _ensure_dir(self) -> None:
        os.makedirs(self.registry_dir, exist_ok=True)

    def _load_manifest(self) -> Dict[str, List[Dict[str, Any]]]:
        if not os.path.exists(self.manifest_path):
            return {}
        try:
            with open(self.manifest_path, "r", encoding="utf-8") as f:
                return json.load(f)
        except Exception:
            return {}

    def _save_manifest(self, manifest: Dict[str, List[Dict[str, Any]]]) -> None:
        self._ensure_dir()
        with open(self.manifest_path, "w", encoding="utf-8") as f:
            json.dump(manifest, f, indent=2)

    def register_model(self, metadata: ModelMetadata) -> None:
        """Register a newly trained model version in the manifest."""
        manifest = self._load_manifest()
        name = metadata.model_name
        if name not in manifest:
            manifest[name] = []

        # If marked ACTIVE, update previous versions of same model to ARCHIVED
        if metadata.status == "ACTIVE":
            for m in manifest[name]:
                if m.get("status") == "ACTIVE":
                    m["status"] = "ARCHIVED"

        manifest[name].append(metadata.to_dict())
        self._save_manifest(manifest)

    def get_metadata(self, model_name: str, version: Optional[str] = None) -> Optional[ModelMetadata]:
        """Retrieve metadata for a specific model name and version, defaulting to ACTIVE."""
        manifest = self._load_manifest()
        entries = manifest.get(model_name, [])
        if not entries:
            return None

        if version:
            for e in entries:
                if e.get("version") == version:
                    return ModelMetadata.from_dict(e)
            return None

        # Default to ACTIVE version, or latest if no active
        for e in reversed(entries):
            if e.get("status") == "ACTIVE":
                return ModelMetadata.from_dict(e)

        return ModelMetadata.from_dict(entries[-1])

    def list_models(self) -> List[ModelMetadata]:
        """List all registered models across versions."""
        manifest = self._load_manifest()
        models = []
        for name, entries in manifest.items():
            for e in entries:
                models.append(ModelMetadata.from_dict(e))
        return models

    def load_model(self, model_name: str, version: Optional[str] = None) -> Optional[Any]:
        """Load the model artifact object from disk."""
        meta = self.get_metadata(model_name=model_name, version=version)
        if not meta or not meta.model_path or not os.path.exists(meta.model_path):
            return None

        import joblib

        try:
            return joblib.load(meta.model_path)
        except Exception:
            return None


# Global singleton instance
default_model_registry = MLModelRegistry()
