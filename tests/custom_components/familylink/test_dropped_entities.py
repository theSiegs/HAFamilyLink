"""The dropped fork features leave no orphan entities behind.

Earlier fork builds created per-app usage sensors, a last activity sensor per
device and an app usage event per child. Setup now removes their registry
entries and leaves every other entity alone.
"""

from __future__ import annotations

from homeassistant.helpers import entity_registry as er
from pytest_homeassistant_custom_component.common import MockConfigEntry

from custom_components.familylink.const import DOMAIN
from custom_components.familylink.devices import async_remove_dropped_entities

DROPPED = [
	("sensor", f"{DOMAIN}_1001_app_usage_com.google.android.youtube"),
	("sensor", f"{DOMAIN}_1001_tv-1_app_usage_com.netflix.ninja"),
	("sensor", f"{DOMAIN}_1001_phone-1_last_activity"),
	("event", f"{DOMAIN}_1001_app_usage_event"),
]
KEPT = [
	("sensor", f"{DOMAIN}_1001_top_app_1"),
	("sensor", f"{DOMAIN}_1001_screen_time_formatted"),
	("sensor", f"{DOMAIN}_1001_phone-1_daily_screen_time"),
	("sensor", f"{DOMAIN}_1001_phone-1_battery_level"),
	("switch", f"{DOMAIN}_1001_phone-1"),
]


async def test_dropped_entities_are_removed_and_the_rest_kept(hass) -> None:
	entry = MockConfigEntry(domain=DOMAIN, entry_id="entry-1")
	entry.add_to_hass(hass)
	other = MockConfigEntry(domain=DOMAIN, entry_id="entry-2")
	other.add_to_hass(hass)
	registry = er.async_get(hass)
	for domain, unique_id in DROPPED + KEPT:
		registry.async_get_or_create(domain, DOMAIN, unique_id, config_entry=entry)
	# Another entry's entities are not this setup's to remove
	registry.async_get_or_create("sensor", DOMAIN, f"{DOMAIN}_2002_app_usage_com.example", config_entry=other)

	assert async_remove_dropped_entities(hass, entry.entry_id) == len(DROPPED)

	for domain, unique_id in DROPPED:
		assert registry.async_get_entity_id(domain, DOMAIN, unique_id) is None, unique_id
	for domain, unique_id in KEPT:
		assert registry.async_get_entity_id(domain, DOMAIN, unique_id), unique_id
	assert registry.async_get_entity_id("sensor", DOMAIN, f"{DOMAIN}_2002_app_usage_com.example")

	# Nothing left to do on the next start
	assert async_remove_dropped_entities(hass, entry.entry_id) == 0
