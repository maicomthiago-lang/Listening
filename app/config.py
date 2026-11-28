from dataclasses import dataclass, asdict
from pathlib import Path
import json, os

if os.getenv("OUVETAG_CONFIG_FILE"):
    PATH = Path(os.environ["OUVETAG_CONFIG_FILE"])
elif os.getenv("VERCEL"):
    PATH = Path("/tmp/ouvetag/config.json")
else:
    PATH = Path(os.getenv("XDG_CONFIG_HOME", Path.home() / ".config")) / "ouvetag" / "config.json"


@dataclass
class Settings:
    base_dir: str = ""
    folder_name: str = "Listen"
    organization: str = "single"      # single | artist | song
    format: str = "video"             # video | audio
    quality: int = 2160               # 720 | 1080 | 1440 | 2160
    audio_format: str = "mp3"
    audio_bitrate: str = "320"
    mode: str = "ondemand"            # ondemand | continuous
    auto_save: bool = True
    auto_youtube: bool = True
    playlist_name: str = "Listen — Offline"
    auto_playlist: bool = True
    device: str | None = None
    segment_seconds: float = 10.0
    scan_interval: float = 11.0
    confidence_min: float = 0.55
    cooldown_minutes: int = 8

    @classmethod
    def load(cls):
        if PATH.exists():
            try:
                data = json.loads(PATH.read_text())
                return cls(**{k: v for k, v in data.items() if k in cls.__annotations__})
            except Exception:
                pass
        return cls()

    def save(self):
        PATH.parent.mkdir(parents=True, exist_ok=True)
        PATH.write_text(json.dumps(asdict(self), indent=2, ensure_ascii=False))
