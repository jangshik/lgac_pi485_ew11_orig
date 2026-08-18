from homeassistant.components.climate import ClimateEntity
from homeassistant.components.climate.const import (
    ClimateEntityFeature, HVACMode
)
from homeassistant.const import UnitOfTemperature, PRECISION_TENTHS
from homeassistant.helpers.entity import DeviceInfo
from homeassistant.config_entries import ConfigEntry
from homeassistant.core import HomeAssistant, callback
from homeassistant.helpers.entity_platform import AddEntitiesCallback
from homeassistant.helpers.dispatcher import async_dispatcher_connect
from .const import DOMAIN, CONF_TEMP_STEP, SIGNAL_NEW_DEVICE, SIGNAL_UPDATE_DEVICE

class LGACAirConditioner(ClimateEntity):
    def __init__(self, hub, group_idx, indoor_idx, temp_step):
        self.hub = hub
        self._group = group_idx
        self._indoor = indoor_idx
        self._temp_step = temp_step
        
        display_idx = indoor_idx + 1
        self.entity_id = f"climate.lgac_{display_idx:02d}_cm"
        self._attr_unique_id = f"lgac_{group_idx:02x}_{indoor_idx:02x}_cm"
        self._attr_name = f"에어컨 {display_idx:02d}"
        
        self._attr_precision = PRECISION_TENTHS
        self._attr_temperature_unit = UnitOfTemperature.CELSIUS
        
        # 지원하는 모드 정의 (난방 제외)
        self._attr_hvac_modes = [
            HVACMode.COOL, HVACMode.DRY, HVACMode.FAN_ONLY, 
            HVACMode.AUTO, HVACMode.OFF
        ]
        self._attr_fan_modes = ["silent", "low", "medium", "high", "power", "auto"]
        self._attr_swing_modes = ["fix", "auto", "vertical", "horizontal"]
        
        # [핵심 수정] AttributeError 방지를 위한 현재 상태 속성 필수 초기화
        self._attr_hvac_mode = HVACMode.OFF
        self._attr_current_temperature = 24.0
        self._attr_target_temperature = 24.0
        self._attr_fan_mode = "medium"
        self._attr_swing_mode = "fix"

    @property
    def target_temperature_step(self):
        return self._temp_step

    @property
    def device_info(self) -> DeviceInfo:
        display_idx = self._indoor + 1
        return DeviceInfo(
            identifiers={(DOMAIN, f"lgac_device_{self._group:02x}_{self._indoor:02x}")},
            name=f"에어컨 {display_idx:02d}",
            manufacturer="LG",
            model="System Air Conditioner (EW11)",
        )

    @property
    def supported_features(self):
        return (
            ClimateEntityFeature.TARGET_TEMPERATURE | 
            ClimateEntityFeature.FAN_MODE |
            ClimateEntityFeature.SWING_MODE
        )

    async def async_set_temperature(self, **kwargs):
        temp = kwargs.get("temperature")
        if temp is not None:
            self._attr_target_temperature = temp
            await self.hub.send_command(self._group, self._indoor, "temp", temp)
            self.async_write_ha_state()

    async def async_set_hvac_mode(self, hvac_mode):
        self._attr_hvac_mode = hvac_mode
        await self.hub.send_command(self._group, self._indoor, "hvac", hvac_mode)
        self.async_write_ha_state()

    async def async_set_fan_mode(self, fan_mode):
        self._attr_fan_mode = fan_mode
        await self.hub.send_command(self._group, self._indoor, "fan", fan_mode)
        self.async_write_ha_state()

    async def async_set_swing_mode(self, swing_mode):
        self._attr_swing_mode = swing_mode
        await self.hub.send_command(self._group, self._indoor, "swing", swing_mode)
        self.async_write_ha_state()

    @callback
    def _handle_update(self, data):
        """실시간 패킷 수신 시 상태 동기화"""
        self._attr_current_temperature = data.get("current_temperature", self._attr_current_temperature)
        self._attr_target_temperature = data.get("target_temperature", self._attr_target_temperature)
        self._attr_fan_mode = data.get("fan_mode", self._attr_fan_mode)
        self._attr_swing_mode = data.get("swing_mode", self._attr_swing_mode)
        
        hvac_str = data.get("hvac_mode")
        if hvac_str:
            try:
                self._attr_hvac_mode = HVACMode(hvac_str)
            except ValueError:
                pass
                
        self.async_write_ha_state()

    async def async_added_to_hass(self):
        signal = f"{SIGNAL_UPDATE_DEVICE}_{self.hub.entry_id}_{self._group}_{self._indoor}"
        self.async_on_remove(async_dispatcher_connect(self.hass, signal, self._handle_update))


async def async_setup_entry(hass: HomeAssistant, config_entry: ConfigEntry, async_add_entities: AddEntitiesCallback) -> None:
    hub = hass.data[DOMAIN][config_entry.entry_id]
    temp_step = config_entry.data.get(CONF_TEMP_STEP, 1.0)
    
    @callback
    def async_add_new_climate(group_idx, indoor_idx):
        async_add_entities([LGACAirConditioner(hub, group_idx, indoor_idx, temp_step)])

    config_entry.async_on_unload(
        async_dispatcher_connect(hass, f"{SIGNAL_NEW_DEVICE}_{config_entry.entry_id}", async_add_new_climate)
    )

    for group_idx, indoor_idx in hub.devices.keys():
        async_add_new_climate(group_idx, indoor_idx)