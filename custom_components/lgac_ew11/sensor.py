from homeassistant.components.sensor import SensorEntity, SensorDeviceClass
from homeassistant.helpers.entity import DeviceInfo
from homeassistant.config_entries import ConfigEntry
from homeassistant.core import HomeAssistant
from homeassistant.helpers.entity_platform import AddEntitiesCallback
from .const import DOMAIN

class LGACSubSensor(SensorEntity):
    """실내기 기기 내부에 포함될 보조 센서"""
    
    def __init__(self, group_idx, indoor_idx, sensor_type):
        self._group = group_idx
        self._indoor = indoor_idx
        self.sensor_type = sensor_type 
        
        display_idx = indoor_idx + 1
        
        # 엔티티 ID 지정 (예: sensor.lgac_01_pipe1_temperature)
        self.entity_id = f"sensor.lgac_{display_idx:02d}_{sensor_type}"
        self._attr_unique_id = f"lgac_{group_idx:02x}_{indoor_idx:02x}_{sensor_type}"
        
        self._attr_device_class = SensorDeviceClass.TEMPERATURE
        self._attr_native_unit_of_measurement = "°C"
        
        # 소수점 2자리 표시 강제
        self._attr_suggested_display_precision = 2

    @property
    def device_info(self) -> DeviceInfo:
        """Climate와 동일한 식별자를 넣어 같은 기기 카드로 종속시킴"""
        return DeviceInfo(
            identifiers={(DOMAIN, f"lgac_device_{self._group:02x}_{self._indoor:02x}")}
        )

    @property
    def native_value(self):
        # 내부 파싱된 원본 값을 리턴하면, 위 설정에 의해 소수점 2자리로 렌더링됨
        return 29.734


async def async_setup_entry(
    hass: HomeAssistant,
    config_entry: ConfigEntry,
    async_add_entities: AddEntitiesCallback,
) -> None:
    """sensor 엔티티 생성 진입점"""
    hub = hass.data[DOMAIN][config_entry.entry_id]
    
    entities = []
    # 테스트 강제 생성
    if not entities:
        entities.append(LGACSubSensor(0, 0, "pipe1_temperature"))
        entities.append(LGACSubSensor(0, 0, "outdoor_temperature"))

    async_add_entities(entities)