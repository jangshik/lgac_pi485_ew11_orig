import logging
from typing import Any
from homeassistant.components.switch import SwitchEntity, SwitchDeviceClass
from homeassistant.config_entries import ConfigEntry
from homeassistant.core import HomeAssistant, callback
from homeassistant.helpers.entity import DeviceInfo
from homeassistant.helpers.entity_platform import AddEntitiesCallback
from homeassistant.helpers.dispatcher import async_dispatcher_connect
from .const import DOMAIN, SIGNAL_NEW_DEVICE, SIGNAL_UPDATE_DEVICE

_LOGGER = logging.getLogger(__name__)

class LGACLockSwitch(SwitchEntity):
    def __init__(self, hub, group_idx: int, indoor_idx: int):
        self.hub = hub
        self._group = group_idx
        self._indoor = indoor_idx
        
        display_idx = indoor_idx + 1
        self.entity_id = f"switch.lgac_{display_idx:02d}_lock"
        self._attr_unique_id = f"lgac_{group_idx:02x}_{indoor_idx:02x}_lock_sw"
        self._attr_name = f"에어컨 {display_idx:02d} 리모컨 잠금"
        self._attr_device_class = SwitchDeviceClass.SWITCH
        self._attr_is_on = False

    @property
    def device_info(self) -> DeviceInfo:
        display_idx = self._indoor + 1
        return DeviceInfo(
            identifiers={(DOMAIN, f"lgac_device_{self._group:02x}_{self._indoor:02x}")},
            name=f"에어컨 {display_idx:02d}",
            manufacturer="LG",
            model="System Air Conditioner (EW11)",
        )

    async def async_turn_on(self, **kwargs: Any) -> None:
        self._attr_is_on = True
        await self.hub.send_command(self._group, self._indoor, "lock_on", 1)
        self.async_write_ha_state()

    async def async_turn_off(self, **kwargs: Any) -> None:
        self._attr_is_on = False
        await self.hub.send_command(self._group, self._indoor, "lock_off", 0)
        self.async_write_ha_state()

    @callback
    def _handle_update(self, data):
        self._attr_is_on = data.get("is_locked", self._attr_is_on)
        self.async_write_ha_state()

    async def async_added_to_hass(self):
        signal = f"{SIGNAL_UPDATE_DEVICE}_{self.platform.config_entry.entry_id}_{self._group}_{self._indoor}"
        self.async_on_remove(async_dispatcher_connect(self.hass, signal, self._handle_update))


async def async_setup_entry(hass: HomeAssistant, config_entry: ConfigEntry, async_add_entities: AddEntitiesCallback) -> None:
    hub = hass.data[DOMAIN][config_entry.entry_id]
    
    @callback
    def async_add_new_switch(group_idx, indoor_idx):
        async_add_entities([LGACLockSwitch(hub, group_idx, indoor_idx)])

    config_entry.async_on_unload(
        async_dispatcher_connect(hass, f"{SIGNAL_NEW_DEVICE}_{config_entry.entry_id}", async_add_new_switch)
    )

    for group_idx, indoor_idx in hub.devices.keys():
        async_add_new_switch(group_idx, indoor_idx)