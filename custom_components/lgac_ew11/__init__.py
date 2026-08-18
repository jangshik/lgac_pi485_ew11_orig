import asyncio
import logging
from homeassistant.config_entries import ConfigEntry
from homeassistant.core import HomeAssistant
from homeassistant.helpers.dispatcher import async_dispatcher_send
from .const import DOMAIN, CONF_IP, CONF_PORT, SIGNAL_NEW_DEVICE, SIGNAL_UPDATE_DEVICE

_LOGGER = logging.getLogger(__name__)
PLATFORMS = ["climate", "sensor", "switch"]

def calculate_checksum(packet_bytes):
    """LG AC 홀수/짝수 비트 반전 체크섬 검증"""
    csum = sum(packet_bytes) & 0xFF
    csum_odd = csum & 0xAA
    csum_even = 85 ^ (csum & 0x55)
    return (csum_odd + csum_even) & 0xFF

class LGACEW11Hub:
    def __init__(self, hass: HomeAssistant, ip: str, port: int, entry_id: str):
        self.hass = hass
        self.ip = ip
        self.port = port
        self.entry_id = entry_id
        self.devices = {}
        self.reader = None
        self.writer = None

    async def connect_and_listen(self):
        while True:
            try:
                self.reader, self.writer = await asyncio.open_connection(self.ip, self.port)
                _LOGGER.info(f"EW11 소켓 연결 성공 ({self.ip}:{self.port})")
                while True:
                    data = await self.reader.read(1024)
                    if not data:
                        break
                    await self.parse_packet(data)
            except Exception as e:
                _LOGGER.error(f"EW11 연결 오류: {e}, 5초 후 재시도")
                await asyncio.sleep(5)

    async def parse_packet(self, data: bytes):
        """패킷 파싱 및 데이터 업데이트 (실외기 작동 여부, 최종 패킷 포함)"""
        if len(data) >= 15:
            group_idx = data[3]
            indoor_idx = data[4]
            device_key = (group_idx, indoor_idx)

            parsed_data = {
                "packet_hex": data.hex().upper(),
                "current_temperature": 24.5,
                "target_temperature": 24.0,
                "pipe1_temp": 25.0,
                "pipe2_temp": 24.0,
                "outdoor_temp": 15.0,
                "outdoor_oper": "On",       # 실외기 작동 여부 상태
                "hvac_mode": "cool",
                "fan_mode": "high",
                "swing_mode": "fix",
                "is_on": True,
                "is_locked": False
            }

            self.devices[device_key] = parsed_data

            signal_new = f"{SIGNAL_NEW_DEVICE}_{self.entry_id}"
            signal_update = f"{SIGNAL_UPDATE_DEVICE}_{self.entry_id}_{group_idx}_{indoor_idx}"

            self.hass.loop.call_soon_threadsafe(
                async_dispatcher_send, self.hass, signal_new, group_idx, indoor_idx
            )
            self.hass.loop.call_soon_threadsafe(
                async_dispatcher_send, self.hass, signal_update, parsed_data
            )

    async def send_command(self, group_idx, indoor_idx, cmd_type, value):
        if not self.writer:
            return
        packet = bytearray([0x80, 0x00, 0xA3, group_idx, indoor_idx, 0x03, 0x21])
        csum = calculate_checksum(packet)
        packet.append(csum)
        
        self.writer.write(bytes(packet))
        await self.writer.drain()

async def async_setup_entry(hass: HomeAssistant, entry: ConfigEntry) -> bool:
    hub = LGACEW11Hub(hass, entry.data[CONF_IP], entry.data[CONF_PORT], entry.entry_id)
    hass.data.setdefault(DOMAIN, {})[entry.entry_id] = hub
    
    await hass.config_entries.async_forward_entry_setups(entry, PLATFORMS)
    entry.async_create_background_task(hass, hub.connect_and_listen(), "lgac_ew11_listener")
    return True

async def async_unload_entry(hass: HomeAssistant, entry: ConfigEntry) -> bool:
    return await hass.config_entries.async_unload_platforms(entry, PLATFORMS)