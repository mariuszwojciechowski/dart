"""Awatary graczy z kontem (T10): zdjęcie zapisywane od nowa jako WebP 256×256 bez EXIF.
Warstwa bez FastAPI: błędy zgłasza `AvatarProblem`."""
import io
from pathlib import Path

import pillow_heif
from PIL import Image, ImageOps, UnidentifiedImageError
from sqlalchemy.orm import Session

from .. import config
from ..models import Player

pillow_heif.register_heif_opener()
Image.MAX_IMAGE_PIXELS = 40_000_000          # 1 GB RAM na VM: większe zdjęcie → 422 (decyzja właściciela)
SIZE = 256
QUALITY = 80


class AvatarProblem(Exception):
    """Plik nie jest zdjęciem albo jest za duży."""


def avatar_dir() -> Path:
    return config.DATA_DIR / "avatars"


def avatar_path(player_id: int, version: int) -> Path:
    return avatar_dir() / f"{player_id}-{version}.webp"


def avatar_url(player: Player) -> str | None:
    """Adres zdjęcia z wersją w `?v=`; gość nigdy nie ma awatara (decyzja 7)."""
    if player.user_id is None or player.avatar_version is None:
        return None
    return f"/api/players/{player.id}/avatar?v={player.avatar_version}"


def render(data: bytes) -> bytes:
    """Obraz → kwadrat ze środka 256 px, RGB, WebP. Bez metadanych (nowy plik)."""
    try:
        probe = Image.open(io.BytesIO(data))
        probe.verify()
        img = Image.open(io.BytesIO(data))            # verify() zużywa obiekt
        if img.width * img.height > Image.MAX_IMAGE_PIXELS:
            raise AvatarProblem("Zdjęcie jest zbyt duże.")
        img = ImageOps.exif_transpose(img)
        img = ImageOps.fit(img.convert("RGB"), (SIZE, SIZE), Image.LANCZOS)
    except AvatarProblem:
        raise
    except (UnidentifiedImageError, OSError, ValueError, SyntaxError, Image.DecompressionBombError):
        raise AvatarProblem("To nie jest obsługiwane zdjęcie.")
    out = io.BytesIO()
    img.save(out, format="WEBP", quality=QUALITY)
    return out.getvalue()


def set_avatar(db: Session, player: Player, data: bytes) -> None:
    """Zapis nowego pliku, commit, dopiero potem usunięcie starego (decyzja 2)."""
    webp = render(data)
    old = player.avatar_version
    version = (old or 0) + 1
    avatar_dir().mkdir(parents=True, exist_ok=True)
    avatar_path(player.id, version).write_bytes(webp)
    player.avatar_version = version
    db.commit()
    if old is not None:
        avatar_path(player.id, old).unlink(missing_ok=True)


def remove_file(player_id: int, version: int | None) -> None:
    if version is not None:
        avatar_path(player_id, version).unlink(missing_ok=True)


def delete_avatar(db: Session, player: Player) -> None:
    old = player.avatar_version
    player.avatar_version = None
    db.commit()
    if old is not None:
        avatar_path(player.id, old).unlink(missing_ok=True)
