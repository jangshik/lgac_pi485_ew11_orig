from homeassistant.components.climate import ClimateEntity
from homeassistant.components.climate.const import ClimateEntityFeature, HVACMode
from homeassistant.const import PRECISION_TENTHS
from homeassistant.helpers.entity import DeviceInfo
from homeassistant.config_entries import ConfigEntry
from homeassistant.core import HomeAssistant
from homeassistant.helpers.entity_platform import AddEntitiesCallback
from homeassistant.helpers.dispatcher import async_dispatcher_connect
from .const import DOMAIN, CONF_TEMP_STEP, SIGNAL_NEW_DEVICE
from homeassistant.core import callback # 추가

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
            model="System Air Conditioner",
        )

    @property
    def supported_features(self):
        return ClimateEntityFeature.TARGET_TEMPERATURE | ClimateEntityFeature.FAN_MODE

    @property
    def hvac_mode(self):
        return HVACMode.COOL

    @property
    def target_temperature(self):
        return 25.0

    async def async_set_temperature(self, **kwargs):
        pass

    async def async_set_hvac_mode(self, hvac_mode):
        pass


async def async_setup_entry(hass: HomeAssistant, config_entry: ConfigEntry, async_add_entities: AddEntitiesCallback) -> None:
    hub = hass.data[DOMAIN][config_entry.entry_id]
    temp_step = config_entry.data.get(CONF_TEMP_STEP, 1.0)
    
    @callback
    def async_add_new_climate(group_idx, indoor_idx):
        """메인 이벤트 루프에서 안전하게 엔티티 추가"""
        async_add_entities([LGACAirConditioner(hub, group_idx, indoor_idx, temp_step)])

    # 새 기기 신호 대기
    config_entry.async_on_unload(
        async_dispatcher_connect(
            hass,
            f"{SIGNAL_NEW_DEVICE}_{config_entry.entry_id}",
            async_add_new_climate
        )
    )

    # 이미 감지된 기기들을 로드
    for group_idx, indoor_idx in hub.devices.keys():
        async_add_new_climate(group_idx, indoor_idx)