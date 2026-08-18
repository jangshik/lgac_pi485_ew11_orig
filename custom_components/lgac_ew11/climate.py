from homeassistant.components.climate import ClimateEntity
from homeassistant.components.climate.const import (
    ClimateEntityFeature, HVACMode
)
from homeassistant.const import PRECISION_TENTHS
from homeassistant.helpers.entity import DeviceInfo
from .const import DOMAIN

class LGACAirConditioner(ClimateEntity):
    """에어컨 실내기 독립 기기 엔티티"""

    def __init__(self, hub, group_idx, indoor_idx, temp_step):
        self.hub = hub
        self._group = group_idx
        self._indoor = indoor_idx
        
        # [핵심] 사용자가 설정한 온도 조절 단위 (0.5 또는 1.0)를 속성으로 저장
        self._temp_step = temp_step
        
        display_idx = indoor_idx + 1
        self.entity_id = f"climate.lgac_{display_idx:02d}_cm"
        self._attr_unique_id = f"lgac_{group_idx:02x}_{indoor_idx:02x}_cm"
        self._attr_name = f"에어컨 {display_idx:02d}"

        # [핵심] Climate 엔티티의 UI 표시를 소수점 1자리로 강제 (예: 25.0)
        self._attr_precision = PRECISION_TENTHS

    @property
    def target_temperature_step(self):
        """[핵심] 사용자가 초기 구성에서 선택한 0.5도 또는 1.0도 단위 적용"""
        return self._temp_step

    @property
    def device_info(self) -> DeviceInfo:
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