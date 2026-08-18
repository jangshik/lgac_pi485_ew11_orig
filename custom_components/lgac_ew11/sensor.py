from homeassistant.components.sensor import SensorEntity, SensorDeviceClass
from homeassistant.helpers.entity import DeviceInfo
from homeassistant.config_entries import ConfigEntry
from homeassistant.core import HomeAssistant
from homeassistant.helpers.entity_platform import AddEntitiesCallback
from homeassistant.helpers.dispatcher import async_dispatcher_connect
from .const import DOMAIN, SIGNAL_NEW_DEVICE
from homeassistant.core import callback # 추가

class LGACSubSensor(SensorEntity):
    def __init__(self, group_idx, indoor_idx, sensor_type):
        self._group = group_idx
        self._indoor = indoor_idx
        self.sensor_type = sensor_type 
        
        display_idx = indoor_idx + 1
        self.entity_id = f"sensor.lgac_{display_idx:02d}_{sensor_type}"
        self._attr_unique_id = f"lgac_{group_idx:02x}_{indoor_idx:02x}_{sensor_type}"
        self._attr_device_class = SensorDeviceClass.TEMPERATURE
        self._attr_native_unit_of_measurement = "°C"
        self._attr_suggested_display_precision = 2

    @property
    def device_info(self) -> DeviceInfo:
        return DeviceInfo(
            identifiers={(DOMAIN, f"lgac_device_{self._group:02x}_{self._indoor:02x}")}
        )

    @property
    def native_value(self):
        return 29.734

async def async_setup_entry(hass: HomeAssistant, config_entry: ConfigEntry, async_add_entities: AddEntitiesCallback) -> None:
    hub = hass.data[DOMAIN][config_entry.entry_id]
    
    @callback
    def async_add_new_sensors(group_idx, indoor_idx):
        """메인 이벤트 루프에서 안전하게 엔티티 추가"""
        async_add_entities([
            LGACSubSensor(group_idx, indoor_idx, "pipe1_temperature"),
            LGACSubSensor(group_idx, indoor_idx, "outdoor_temperature")
        ])

    config_entry.async_on_unload(
        async_dispatcher_connect(
            hass,
            f"{SIGNAL_NEW_DEVICE}_{config_entry.entry_id}",
            async_add_new_sensors
        )
    )

    for group_idx, indoor_idx in hub.devices.keys():
        async_add_new_sensors(group_idx, indoor_idx)