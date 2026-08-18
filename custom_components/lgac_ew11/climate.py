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
from .const import DOMAIN, CONF_TEMP_STEP, SIGNAL_NEW_DEVICE

class LGACAirConditioner(ClimateEntity):
    """에어컨 실내기 독립 기기 엔티티"""

    def __init__(self, hub, group_idx, indoor_idx, temp_step):
        self.hub = hub
        self._group = group_idx
        self._indoor = indoor_idx
        self._temp_step = temp_step
        
        display_idx = indoor_idx + 1
        
        # 엔티티 ID 및 고유 ID 설정
        self.entity_id = f"climate.lgac_{display_idx:02d}_cm"
        self._attr_unique_id = f"lgac_{group_idx:02x}_{indoor_idx:02x}_cm"
        self._attr_name = f"에어컨 {display_idx:02d}"
        
        # [필수 설정] 온도 표시 정밀도 및 섭씨 단위 지정
        self._attr_precision = PRECISION_TENTHS
        self._attr_temperature_unit = UnitOfTemperature.CELSIUS
        
        # [필수 설정] 에어컨이 지원하는 작동 모드 정의 (에러 방지)
        self._attr_hvac_modes = [
            HVACMode.COOL,
            HVACMode.DRY,
            HVACMode.FAN_ONLY,
            HVACMode.AUTO,
            HVACMode.OFF
        ]
        
        # [필수 설정] 지원하는 풍속 모드 정의
        self._attr_fan_modes = ["low", "medium", "high", "auto"]

    @property
    def target_temperature_step(self):
        """초기 구성 시 선택한 조절 단위(0.5 또는 1.0) 반영"""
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
        return (
            ClimateEntityFeature.TARGET_TEMPERATURE | 
            ClimateEntityFeature.FAN_MODE
        )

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

    async def async_set_fan_mode(self, fan_mode):
        pass


async def async_setup_entry(
    hass: HomeAssistant, 
    config_entry: ConfigEntry, 
    async_add_entities: AddEntitiesCallback
) -> None:
    """climate 엔티티 동적 생성 진입점"""
    hub = hass.data[DOMAIN][config_entry.entry_id]
    temp_step = config_entry.data.get(CONF_TEMP_STEP, 1.0)
    
    @callback
    def async_add_new_climate(group_idx, indoor_idx):
        async_add_entities([LGACAirConditioner(hub, group_idx, indoor_idx, temp_step)])

    # 실시간 감지 신호 연결
    config_entry.async_on_unload(
        async_dispatcher_connect(
            hass,
            f"{SIGNAL_NEW_DEVICE}_{config_entry.entry_id}",
            async_add_new_climate
        )
    )

    # 이미 감지된 기기 로드
    for group_idx, indoor_idx in hub.devices.keys():
        async_add_new_climate(group_idx, indoor_idx)