from homeassistant.components.climate import ClimateEntity
from homeassistant.components.climate.const import (
    ClimateEntityFeature, HVACMode
)
from homeassistant.const import PRECISION_TENTHS
from homeassistant.helpers.entity import DeviceInfo
from homeassistant.config_entries import ConfigEntry
from homeassistant.core import HomeAssistant
from homeassistant.helpers.entity_platform import AddEntitiesCallback
from .const import DOMAIN, CONF_TEMP_STEP

class LGACAirConditioner(ClimateEntity):
    """에어컨 실내기 독립 기기 엔티티"""

    def __init__(self, hub, group_idx, indoor_idx, temp_step):
        self.hub = hub
        self._group = group_idx
        self._indoor = indoor_idx
        self._temp_step = temp_step
        
        # 내부 인덱스(0부터)를 UI 인덱스(1부터)로 치환
        display_idx = indoor_idx + 1
        
        # 엔티티 ID 강제 지정 (예: climate.lgac_01_cm)
        self.entity_id = f"climate.lgac_{display_idx:02d}_cm"
        self._attr_unique_id = f"lgac_{group_idx:02x}_{indoor_idx:02x}_cm"
        self._attr_name = f"에어컨 {display_idx:02d}"

        # 소수점 1자리 표시 강제
        self._attr_precision = PRECISION_TENTHS

    @property
    def target_temperature_step(self):
        """초기 구성 시 선택한 조절 단위(0.5 또는 1.0) 반영"""
        return self._temp_step

    @property
    def device_info(self) -> DeviceInfo:
        """기기(Device) 탭에서 하나의 에어컨으로 묶어주는 설정"""
        display_idx = self._indoor + 1
        return DeviceInfo(
            identifiers={(DOMAIN, f"lgac_device_{self._group:02x}_{self._indoor:02x}")},
            name=f"에어컨 {display_idx:02d}",
            manufacturer="LG",
            model="System Air Conditioner (via EW11)",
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


async def async_setup_entry(
    hass: HomeAssistant,
    config_entry: ConfigEntry,
    async_add_entities: AddEntitiesCallback,
) -> None:
    """climate 엔티티 생성 진입점"""
    hub = hass.data[DOMAIN][config_entry.entry_id]
    temp_step = config_entry.data.get(CONF_TEMP_STEP, 1.0)
    
    entities = []
    # 감지된 기기 순회 (현재는 테스트를 위해 0번 기기 강제 생성)
    if not entities:
        entities.append(LGACAirConditioner(hub, 0, 0, temp_step))
        
    async_add_entities(entities)