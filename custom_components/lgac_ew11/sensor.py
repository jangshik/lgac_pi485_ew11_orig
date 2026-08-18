from homeassistant.components.sensor import SensorEntity, SensorDeviceClass
from homeassistant.helpers.entity import DeviceInfo
from homeassistant.config_entries import ConfigEntry
from homeassistant.core import HomeAssistant, callback
from homeassistant.helpers.entity_platform import AddEntitiesCallback
from homeassistant.helpers.dispatcher import async_dispatcher_connect
from .const import DOMAIN, SIGNAL_NEW_DEVICE, SIGNAL_UPDATE_DEVICE

class LGACSubSensor(SensorEntity):
    def __init__(self, group_idx, indoor_idx, sensor_type):
        self._group = group_idx
        self._indoor = indoor_idx
        self.sensor_type = sensor_type 
        
        display_idx = indoor_idx + 1
        self.entity_id = f"sensor.lgac_{display_idx:02d}_{sensor_type}"
        self._attr_unique_id = f"lgac_{group_idx:02x}_{indoor_idx:02x}_{sensor_type}"
        
        # 센서 유형별 속성 분기
        if sensor_type in ["pipe1_temperature", "pipe2_temperature", "outdoor_temperature"]:
            self._attr_device_class = SensorDeviceClass.TEMPERATURE
            self._attr_native_unit_of_measurement = "°C"
            self._attr_suggested_display_precision = 2
            self._attr_native_value = 25.0
        else:
            # 실외기 작동 여부 및 최종 패킷 상태 센서
            self._attr_native_value = "Off" if sensor_type == "outdoor_oper" else "No Packet"

        if sensor_type == "pipe1_temperature":
            self._attr_name = f"에어컨 {display_idx:02d} 배관1 온도"
        elif sensor_type == "pipe2_temperature":
            self._attr_name = f"에어컨 {display_idx:02d} 배관2 온도"
        elif sensor_type == "outdoor_temperature":
            self._attr_name = f"에어컨 {display_idx:02d} 실외기 온도"
        elif sensor_type == "outdoor_oper":
            self._attr_name = f"에어컨 {display_idx:02d} 실외기 작동"
        elif sensor_type == "packet_state":
            self._attr_name = f"에어컨 {display_idx:02d} 패킷"

    @property
    def device_info(self) -> DeviceInfo:
        return DeviceInfo(
            identifiers={(DOMAIN, f"lgac_device_{self._group:02x}_{self._indoor:02x}")}
        )

    @callback
    def _handle_update(self, data):
        if self.sensor_type == "pipe1_temperature":
            self._attr_native_value = data.get("pipe1_temp", 25.0)
        elif self.sensor_type == "pipe2_temperature":
            self._attr_native_value = data.get("pipe2_temp", 25.0)
        elif self.sensor_type == "outdoor_temperature":
            self._attr_native_value = data.get("outdoor_temp", 15.0)
        elif self.sensor_type == "outdoor_oper":
            self._attr_native_value = data.get("outdoor_oper", "Off")
        elif self.sensor_type == "packet_state":
            self._attr_native_value = data.get("packet_hex", "No Packet")
        self.async_write_ha_state()

    async def async_added_to_hass(self):
        signal = f"{SIGNAL_UPDATE_DEVICE}_{self.platform.config_entry.entry_id}_{self._group}_{self._indoor}"
        self.async_on_remove(async_dispatcher_connect(self.hass, signal, self._handle_update))


async def async_setup_entry(hass: HomeAssistant, config_entry: ConfigEntry, async_add_entities: AddEntitiesCallback) -> None:
    hub = hass.data[DOMAIN][config_entry.entry_id]
    
    @callback
    def async_add_new_sensors(group_idx, indoor_idx):
        async_add_entities([
            LGACSubSensor(group_idx, indoor_idx, "pipe1_temperature"),
            LGACSubSensor(group_idx, indoor_idx, "pipe2_temperature"),
            LGACSubSensor(group_idx, indoor_idx, "outdoor_temperature"),
            LGACSubSensor(group_idx, indoor_idx, "outdoor_oper"),
            LGACSubSensor(group_idx, indoor_idx, "packet_state") # 최종 패킷 센서 추가
        ])

    config_entry.async_on_unload(
        async_dispatcher_connect(hass, f"{SIGNAL_NEW_DEVICE}_{config_entry.entry_id}", async_add_new_sensors)
    )

    for group_idx, indoor_idx in hub.devices.keys():
        async_add_new_sensors(group_idx, indoor_idx)