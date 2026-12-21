"""Photo de profil de l'animal Tractive Plus."""

from __future__ import annotations

import logging

from homeassistant.components.image import ImageEntity
from homeassistant.core import HomeAssistant, callback
from homeassistant.helpers.entity_platform import AddConfigEntryEntitiesCallback
from homeassistant.util import dt as dt_util

from . import TractivePlusConfigEntry
from .api import TractivePlusError
from .const import MAX_IMAGE_BYTES
from .coordinator import TractivePlusCoordinator
from .entity import TractivePlusEntity, async_add_new_objects

_LOGGER = logging.getLogger(__name__)

PARALLEL_UPDATES = 0


def _detect_content_type(data: bytes) -> str:
    """Detecte le type MIME d'une image d'apres ses premiers octets."""
    if data.startswith(b"\x89PNG"):
        return "image/png"
    if data.startswith(b"RIFF") and data[8:12] == b"WEBP":
        return "image/webp"
    if data.startswith(b"GIF8"):
        return "image/gif"
    return "image/jpeg"


async def async_setup_entry(
    hass: HomeAssistant,
    entry: TractivePlusConfigEntry,
    async_add_entities: AddConfigEntryEntitiesCallback,
) -> None:
    """Ajoute l'entite photo de profil pour chaque animal."""
    coordinator = entry.runtime_data

    def _build(kind: str, obj_id: str) -> list[ImageEntity]:
        if kind != "pets":
            return []
        return [TractivePetImage(hass, coordinator, obj_id)]

    async_add_new_objects(entry, coordinator, async_add_entities, _build)


class TractivePetImage(TractivePlusEntity, ImageEntity):
    """Entite image exposant la photo de profil de l'animal."""

    _attr_translation_key = "pet_photo"

    def __init__(
        self,
        hass: HomeAssistant,
        coordinator: TractivePlusCoordinator,
        pet_id: str,
    ) -> None:
        """Initialise l'entite photo de profil."""
        TractivePlusEntity.__init__(self, coordinator, "pets", pet_id)
        ImageEntity.__init__(self, hass)
        self._attr_has_entity_name = True
        self._attr_unique_id = f"{pet_id}_plus_pet_photo"
        self._cached_picture_id: str | None = None
        self._cached_bytes: bytes | None = None
        self._last_picture_id: str | None = self._picture_id
        if self._last_picture_id:
            self._attr_image_last_updated = dt_util.utcnow()

    @property
    def _picture_id(self) -> str | None:
        """Identifiant de la photo de profil actuelle."""
        details = (self._obj.get("trackable") or {}).get("details") or {}
        pic_id = details.get("profile_picture_id")
        return str(pic_id) if pic_id else None

    @callback
    def _handle_coordinator_update(self) -> None:
        """Invalide le cache image si la photo de profil a change."""
        pic_id = self._picture_id
        if pic_id != self._last_picture_id:
            self._last_picture_id = pic_id
            self._cached_picture_id = None
            self._cached_bytes = None
            self._attr_image_last_updated = dt_util.utcnow() if pic_id else None
        super()._handle_coordinator_update()

    async def async_image(self) -> bytes | None:
        """Telecharge (et met en cache) la photo de profil de l'animal."""
        pic_id = self._picture_id
        if not pic_id:
            return None
        if self._cached_picture_id == pic_id and self._cached_bytes is not None:
            return self._cached_bytes
        try:
            data = await self.coordinator.request(
                f"media/resource/{pic_id}", max_bytes=MAX_IMAGE_BYTES
            )
        except TractivePlusError as err:
            _LOGGER.debug(
                "Photo de profil indisponible pour %s (%s): %s",
                self._obj_id,
                pic_id,
                err,
            )
            return None
        if not isinstance(data, bytes) or not data:
            return None
        self._attr_content_type = _detect_content_type(data)
        self._cached_picture_id = pic_id
        self._cached_bytes = data
        return data
