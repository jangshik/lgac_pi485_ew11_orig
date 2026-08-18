from homeassistant.components.sensor import SensorEntity, SensorDeviceClass
from homeassistant.helpers.entity import DeviceInfo
from .const import DOMAIN

class LGACSubSensor(SensorEntity):
    """실내기 기기 내부에 포함될 세부 센서 (예: 배관 온도)"""
    
    def __init__(self, group_idx, indoor_idx, sensor_type):
        self._group = group_idx
        self._indoor = indoor_idx
        self.sensor_type = sensor_type 
        
        display_idx = indoor_idx + 1
        self.entity_id = f"sensor.lgac_{display_idx:02d}_{sensor_type}"
        self._attr_unique_id = f"lgac_{group_idx:02x}_{indoor_idx:02x}_{sensor_type}"
        
        self._attr_device_class = SensorDeviceClass.TEMPERATURE
        self._attr_native_unit_of_measurement = "°C"
        
        # [핵심] 센서 데이터를 UI에 표시할 때 무조건 소수점 2자리로 강제 고정
        self._attr_suggested_display_precision = 2

    @property
    def device_info(self) -> DeviceInfo:
        return DeviceInfo(
            identifiers={(DOMAIN, f"lgac_device_{self._group:02x}_{self._indoor:02x}")}
        )

    @property
    def native_value(self):
        # 내부 로직 연산결과 (예: 29.734) 
        # _attr_suggested_display_precision 설정으로 인해 대시보드에는 "29.73 °C"로 노출됨
        return 29.734