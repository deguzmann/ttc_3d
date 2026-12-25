from dataclasses import dataclass
from pathlib import Path
import os

ROOT = Path(__file__).resolve().parents[1]


@dataclass(frozen=True)
class Settings:
    base_url: str
    api_key: str
    model: str
    blender_path: str
    data_dir: Path
    api_timeout: int = 120
    blender_timeout: int = 240
    max_repairs: int = 1

    @classmethod
    def load(cls):
        from dotenv import load_dotenv
        load_dotenv(ROOT / ".env")
        data = Path(os.getenv("TTC_DATA_DIR", "data")).expanduser()
        if not data.is_absolute():
            data = ROOT / data
        repairs = int(os.getenv("TTC_MAX_REPAIRS", "1"))
        if not 0 <= repairs <= 2:
            raise ValueError("TTC_MAX_REPAIRS: 0–2")
        api = int(os.getenv("TTC_API_TIMEOUT", "120"))
        blender = int(os.getenv("TTC_BLENDER_TIMEOUT", "240"))
        if min(api, blender) <= 0:
            raise ValueError("Тайм-аут должен быть положительным")
        return cls(os.getenv("OPENAI_BASE_URL", "http://localhost:8000/v1").rstrip("/"),
                   os.getenv("OPENAI_API_KEY", "local"),
                   os.getenv("OPENAI_MODEL", ""), os.getenv("BLENDER_PATH", ""),
                   data.resolve(), api, blender, repairs)
