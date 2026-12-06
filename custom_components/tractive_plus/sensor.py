"""Capteurs Tractive Plus."""

from __future__ import annotations

from collections.abc import Callable
import re
from dataclasses import dataclass
from datetime import datetime
from typing import Any

from homeassistant.components.sensor import (
    SensorDeviceClass,
    SensorEntity,
    SensorEntityDescription,
    SensorStateClass,
)
from homeassistant.const import (
    DEGREE,
    PERCENTAGE,
    EntityCategory,
    UnitOfLength,
    UnitOfSpeed,
    UnitOfTime,
)
from homeassistant.core import HomeAssistant
from homeassistant.helpers.entity_platform import AddConfigEntryEntitiesCallback
from homeassistant.util import dt as dt_util

from . import TractivePlusConfigEntry
from .coordinator import TractivePlusCoordinator
from .entity import TractivePlusEntity, async_add_new_objects

PARALLEL_UPDATES = 0


def _ts(value: Any) -> datetime | None:
    """Convertit un timestamp epoch ou ISO en datetime aware (UTC par défaut)."""
    if value in (None, 0, ""):
        return None
    if isinstance(value, str):
        parsed = dt_util.parse_datetime(value)
        if parsed is None:
            return None
        # `SensorDeviceClass.TIMESTAMP` exige un datetime "aware" : si l'API
        # renvoie un jour une chaîne ISO sans fuseau, on la traite comme UTC
        # plutôt que de laisser fuiter un datetime naïf vers Home Assistant.
        if parsed.tzinfo is None:
            return dt_util.as_utc(parsed)
        return parsed
    return dt_util.utc_from_timestamp(int(value))


def _ov(d: dict[str, Any], *path: str) -> Any:
    """Navigue dans le payload health/overview."""
    cur: Any = d.get("overview") or {}
    for key in path:
        if not isinstance(cur, dict):
            return None
        cur = cur.get(key)
    return cur


def _hour_value(distribution: Any) -> Any:
    """Minutes d'activite de l'heure locale en cours."""
    if not isinstance(distribution, list):
        return None
    hour = dt_util.now().hour
    return distribution[hour] if hour < len(distribution) else None


def _sum_or_none(*values: Any) -> Any:
    """Somme des valeurs connues ; None si aucune n'est renseignee."""
    known = [v for v in values if isinstance(v, (int, float))]
    return sum(known) if known else None


def _settings(d: dict[str, Any]) -> dict[str, Any]:
    return ((d.get("trackable") or {}).get("details") or {}).get(
        "activity_settings"
    ) or {}


# États bruts de l'API Tractive (« NORMAL », « KNOWN_WIFI »…) : exposés en
# minuscules comme capteurs « enum », ce qui permet de les traduire. Une valeur
# inconnue reste affichée telle quelle (ajoutée dynamiquement aux options).
ENUM_OPTIONS: dict[str, tuple[str, ...]] = {
    "sensor_used": ("gps", "known_wifi", "wifi", "phone", "cell", "kwifi",),
    "battery_state": ("full", "regular", "low", "critical", "charging",),
    "state_reason": ("operational", "power_saving", "charging", "not_reporting", "system_startup", "system_shutdown_user", "system_shutdown_battery_low", "out_of_battery",),
    "hw_status": ("ok", "error", "warning",),
    "clip_mounted_state": ("mounted", "unmounted", "not_mounted", "unknown_state",),
    "temperature_state": ("normal", "too_cold", "too_hot", "cold", "hot",),
    "battery_save_mode": ("on", "off", "true", "false",),
    "geofence_sensitivity": ("low", "medium", "high",),
    "zone_type": ("power_saving", "geofence", "safe_zone",),
    "subscription_status": ("active", "expired", "cancelled", "canceled", "paused", "pending", "trial",),
    "subscription_plan": ("basic", "premium", "unlimited",),
    "subscription_interval": ("monthly", "yearly", "annually", "biannually", "two_years", "five_years", "quarterly",),
    "resting_heart_rate_status": ("normal", "low", "high", "elevated", "very_high", "very_low", "insufficient_data", "no_data",),
    "resting_respiratory_rate_status": ("normal", "low", "high", "elevated", "very_high", "very_low", "insufficient_data", "no_data",),
    "bark_status": ("normal", "low", "high", "elevated", "very_high", "very_low", "insufficient_data", "no_data", "infrequent", "occasional", "frequent", "very_frequent",),
    "scratch_status": ("normal", "low", "high", "elevated", "very_high", "very_low", "insufficient_data", "no_data", "infrequent", "occasional", "frequent", "very_frequent",),
}


def _enum(value: Any) -> str | None:
    """Normalise un état brut de l'API en clé de traduction."""
    if value is None or value == "":
        return None
    if isinstance(value, bool):
        return "on" if value else "off"
    return re.sub(r"[^a-z0-9_]+", "_", str(value).strip().lower()).strip("_") or None


@dataclass(frozen=True, kw_only=True)
class TPSensorDescription(SensorEntityDescription):
    """Description d'un capteur Tractive Plus."""

    value_fn: Callable[[dict[str, Any]], Any]
    attrs_fn: Callable[[dict[str, Any]], dict[str, Any]] | None = None


def _psz_name(d: dict[str, Any]) -> Any:
    zid = d["pos"].get("power_saving_zone_id") or d["details"].get(
        "power_saving_zone_id"
    )
    zone = (d.get("psz") or {}).get(zid) or {}
    return zone.get("name")


TRACKER_SENSORS: tuple[TPSensorDescription, ...] = (
    TPSensorDescription(
        key="altitude",
        translation_key="altitude",
        native_unit_of_measurement=UnitOfLength.METERS,
        device_class=SensorDeviceClass.DISTANCE,
        state_class=SensorStateClass.MEASUREMENT,
        value_fn=lambda d: d["pos"].get("altitude"),
    ),
    TPSensorDescription(
        key="position_accuracy",
        translation_key="position_accuracy",
        native_unit_of_measurement=UnitOfLength.METERS,
        device_class=SensorDeviceClass.DISTANCE,
        state_class=SensorStateClass.MEASUREMENT,
        value_fn=lambda d: d["pos"].get("pos_uncertainty") or d["pos"].get("accuracy"),
    ),
    TPSensorDescription(
        key="sensor_used",
        translation_key="sensor_used",
        icon="mdi:crosshairs-gps",
        value_fn=lambda d: d["pos"].get("sensor_used"),
    ),
    TPSensorDescription(
        key="position_time",
        translation_key="position_time",
        device_class=SensorDeviceClass.TIMESTAMP,
        value_fn=lambda d: _ts(d["pos"].get("time")),
    ),
    TPSensorDescription(
        key="speed",
        translation_key="speed",
        native_unit_of_measurement=UnitOfSpeed.METERS_PER_SECOND,
        device_class=SensorDeviceClass.SPEED,
        state_class=SensorStateClass.MEASUREMENT,
        value_fn=lambda d: d["pos"].get("speed"),
    ),
    TPSensorDescription(
        key="course",
        translation_key="course",
        native_unit_of_measurement=DEGREE,
        icon="mdi:compass",
        value_fn=lambda d: d["pos"].get("course"),
    ),
    TPSensorDescription(
        key="battery_state",
        translation_key="battery_state",
        entity_category=EntityCategory.DIAGNOSTIC,
        icon="mdi:battery-heart-variant",
        value_fn=lambda d: d["details"].get("battery_state"),
    ),
    TPSensorDescription(
        key="state_reason",
        translation_key="state_reason",
        entity_category=EntityCategory.DIAGNOSTIC,
        icon="mdi:information-outline",
        value_fn=lambda d: d["details"].get("state_reason"),
    ),
    TPSensorDescription(
        key="hw_status",
        translation_key="hw_status",
        entity_category=EntityCategory.DIAGNOSTIC,
        value_fn=lambda d: d["hw"].get("hw_status"),
    ),
    TPSensorDescription(
        key="hw_report_time",
        translation_key="hw_report_time",
        device_class=SensorDeviceClass.TIMESTAMP,
        entity_category=EntityCategory.DIAGNOSTIC,
        value_fn=lambda d: _ts(d["hw"].get("time")),
    ),
    TPSensorDescription(
        key="clip_mounted_state",
        translation_key="clip_mounted_state",
        entity_category=EntityCategory.DIAGNOSTIC,
        icon="mdi:paperclip",
        value_fn=lambda d: d["hw"].get("clip_mounted_state"),
    ),
    TPSensorDescription(
        key="temperature_state",
        translation_key="temperature_state",
        entity_category=EntityCategory.DIAGNOSTIC,
        value_fn=lambda d: d["hw"].get("temperature_state"),
    ),
    TPSensorDescription(
        key="fw_version",
        translation_key="fw_version",
        entity_category=EntityCategory.DIAGNOSTIC,
        value_fn=lambda d: d["details"].get("fw_version"),
    ),
    TPSensorDescription(
        key="hw_edition",
        translation_key="hw_edition",
        entity_category=EntityCategory.DIAGNOSTIC,
        value_fn=lambda d: d["details"].get("hw_edition"),
    ),
    TPSensorDescription(
        key="battery_save_mode",
        translation_key="battery_save_mode",
        entity_category=EntityCategory.DIAGNOSTIC,
        icon="mdi:battery-clock",
        value_fn=lambda d: d["details"].get("battery_save_mode"),
    ),
    TPSensorDescription(
        key="geofence_sensitivity",
        translation_key="geofence_sensitivity",
        entity_category=EntityCategory.DIAGNOSTIC,
        icon="mdi:tune",
        value_fn=lambda d: d["details"].get("geofence_sensitivity"),
    ),
    TPSensorDescription(
        key="zone_name",
        translation_key="zone_name",
        icon="mdi:home-map-marker",
        value_fn=_psz_name,
    ),
    TPSensorDescription(
        key="zone_type",
        translation_key="zone_type",
        entity_category=EntityCategory.DIAGNOSTIC,
        value_fn=lambda d: d["details"].get("prioritized_zone_type"),
    ),
    TPSensorDescription(
        key="zone_entered_at",
        translation_key="zone_entered_at",
        device_class=SensorDeviceClass.TIMESTAMP,
        value_fn=lambda d: _ts(d["details"].get("prioritized_zone_entered_at")),
    ),
    TPSensorDescription(
        key="zone_last_seen_at",
        translation_key="zone_last_seen_at",
        device_class=SensorDeviceClass.TIMESTAMP,
        entity_category=EntityCategory.DIAGNOSTIC,
        value_fn=lambda d: _ts(d["details"].get("prioritized_zone_last_seen_at")),
    ),
    TPSensorDescription(
        key="subscription_status",
        translation_key="subscription_status",
        entity_category=EntityCategory.DIAGNOSTIC,
        icon="mdi:card-account-details-outline",
        value_fn=lambda d: d["subscription"].get("status"),
    ),
    TPSensorDescription(
        key="subscription_end",
        translation_key="subscription_end",
        device_class=SensorDeviceClass.TIMESTAMP,
        value_fn=lambda d: _ts(d["subscription"].get("valid_to")),
    ),
    TPSensorDescription(
        key="subscription_plan",
        translation_key="subscription_plan",
        entity_category=EntityCategory.DIAGNOSTIC,
        value_fn=lambda d: d["subscription"].get("plan_type_used"),
    ),
    TPSensorDescription(
        key="subscription_interval",
        translation_key="subscription_interval",
        entity_category=EntityCategory.DIAGNOSTIC,
        value_fn=lambda d: d["subscription"].get("billing_interval"),
    ),
)


PET_SENSORS: tuple[TPSensorDescription, ...] = (
    TPSensorDescription(
        key="resting_heart_rate_status",
        translation_key="resting_heart_rate_status",
        icon="mdi:heart-pulse",
        value_fn=lambda d: _ov(d, "restingHeartRate", "status"),
        attrs_fn=lambda d: {"day_offset": _ov(d, "restingHeartRate", "dayOffset")},
    ),
    TPSensorDescription(
        key="resting_respiratory_rate_status",
        translation_key="resting_respiratory_rate_status",
        icon="mdi:lungs",
        value_fn=lambda d: _ov(d, "restingRespiratoryRate", "status"),
        attrs_fn=lambda d: {
            "day_offset": _ov(d, "restingRespiratoryRate", "dayOffset")
        },
    ),
    TPSensorDescription(
        key="bark_status",
        translation_key="bark_status",
        icon="mdi:dog-side",
        value_fn=lambda d: _ov(d, "bark", "status"),
        attrs_fn=lambda d: {"day_offset": _ov(d, "bark", "dayOffset")},
    ),
    TPSensorDescription(
        key="scratch_status",
        translation_key="scratch_status",
        icon="mdi:paw",
        value_fn=lambda d: _ov(d, "scratch", "status"),
        attrs_fn=lambda d: {"day_offset": _ov(d, "scratch", "dayOffset")},
    ),
    TPSensorDescription(
        key="health_alerts",
        translation_key="health_alerts",
        icon="mdi:alert-decagram",
        state_class=SensorStateClass.MEASUREMENT,
        value_fn=lambda d: _ov(d, "healthAlerts", "unseenCount"),
    ),
    TPSensorDescription(
        key="activity_goal_progress",
        translation_key="activity_goal_progress",
        native_unit_of_measurement=PERCENTAGE,
        state_class=SensorStateClass.MEASUREMENT,
        icon="mdi:target",
        value_fn=lambda d: round(
            100
            * (_ov(d, "activity", "minutesActive") or 0)
            / _ov(d, "activity", "minutesGoal")
        )
        if _ov(d, "activity", "minutesGoal")
        else None,
    ),
    TPSensorDescription(
        key="sleep_total",
        translation_key="sleep_total",
        native_unit_of_measurement=UnitOfTime.MINUTES,
        state_class=SensorStateClass.MEASUREMENT,
        icon="mdi:sleep",
        value_fn=lambda d: _sum_or_none(
            _ov(d, "sleep", "minutesDaySleep"), _ov(d, "sleep", "minutesNightSleep")
        ),
    ),
    TPSensorDescription(
        key="activity_current_hour",
        translation_key="activity_current_hour",
        native_unit_of_measurement=UnitOfTime.MINUTES,
        state_class=SensorStateClass.MEASUREMENT,
        icon="mdi:chart-timeline-variant",
        value_fn=lambda d: _hour_value(_ov(d, "activity", "hourlyDistribution")),
        attrs_fn=lambda d: {
            "hourly_distribution": _ov(d, "activity", "hourlyDistribution")
        },
    ),
    TPSensorDescription(
        key="activity_synced_at",
        translation_key="activity_synced_at",
        device_class=SensorDeviceClass.TIMESTAMP,
        entity_category=EntityCategory.DIAGNOSTIC,
        value_fn=lambda d: _ts(_ov(d, "activityDataSyncedAt")),
    ),
    TPSensorDescription(
        key="daily_distance_goal",
        translation_key="daily_distance_goal",
        native_unit_of_measurement=UnitOfLength.METERS,
        device_class=SensorDeviceClass.DISTANCE,
        icon="mdi:map-marker-distance",
        value_fn=lambda d: _settings(d).get("daily_distance_goal"),
    ),
    TPSensorDescription(
        key="daily_points_goal",
        translation_key="daily_points_goal",
        icon="mdi:trophy-outline",
        value_fn=lambda d: _settings(d).get("daily_goal"),
    ),
)


async def async_setup_entry(
    hass: HomeAssistant,
    entry: TractivePlusConfigEntry,
    async_add_entities: AddConfigEntryEntitiesCallback,
) -> None:
    """Ajoute les capteurs Tractive Plus (y compris pour un nouvel animal)."""
    coordinator = entry.runtime_data

    def _build(kind: str, obj_id: str) -> list[TractivePlusSensor]:
        descriptions = TRACKER_SENSORS if kind == "trackers" else PET_SENSORS
        return [
            TractivePlusSensor(coordinator, kind, obj_id, desc) for desc in descriptions
        ]

    async_add_new_objects(entry, coordinator, async_add_entities, _build)


class TractivePlusSensor(TractivePlusEntity, SensorEntity):
    """Capteur Tractive Plus."""

    entity_description: TPSensorDescription

    def __init__(
        self,
        coordinator: TractivePlusCoordinator,
        kind: str,
        obj_id: str,
        description: TPSensorDescription,
    ) -> None:
        """Initialise le capteur."""
        super().__init__(coordinator, kind, obj_id)
        self.entity_description = description
        self._attr_unique_id = f"{obj_id}_plus_{description.key}"
        self._enum_options = ENUM_OPTIONS.get(description.key)
        if self._enum_options is not None:
            self._attr_device_class = SensorDeviceClass.ENUM

    @property
    def native_value(self) -> Any:
        """Valeur du capteur."""
        try:
            value = self.entity_description.value_fn(self._obj)
        except (KeyError, TypeError, ValueError, ZeroDivisionError, IndexError):
            return None
        return _enum(value) if self._enum_options is not None else value

    @property
    def options(self) -> list[str] | None:
        """Valeurs possibles (enum), plus la valeur actuelle si elle est nouvelle."""
        if self._enum_options is None:
            return super().options
        current = self.native_value
        if current is not None and current not in self._enum_options:
            return [*self._enum_options, current]
        return list(self._enum_options)

    @property
    def extra_state_attributes(self) -> dict[str, Any] | None:
        """Attributs supplementaires."""
        if self.entity_description.attrs_fn is None:
            return None
        try:
            return self.entity_description.attrs_fn(self._obj)
        except (KeyError, TypeError, ValueError):
            return None
