import asyncio
import logging
from homeassistant.config_entries import ConfigEntry
from homeassistant.core import HomeAssistant
from homeassistant.helpers.dispatcher import async_dispatcher_send
from .const import DOMAIN, CONF_IP, CONF_PORT, SIGNAL_NEW_DEVICE

_LOGGER = logging.getLogger(__name__)
PLATFORMS = ["climate", "sensor", "switch"]

class LGACEW11Hub:
    def __init__(self, hass: HomeAssistant, ip: str, port: int, entry_id: str):
        self.hass = hass
        self.ip = ip
        self.port = port
        self.entry_id = entry_id
        self.devices = {} # { (group_idx, indoor_idx): True }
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
        """패킷을 파싱하여 새로운 실내기를 동적으로 등록"""
        if len(data) >= 10:
            group_idx = data[3]
            indoor_idx = data[4]
            
            device_key = (group_idx, indoor_idx)
            
            if device_key not in self.devices:
                _LOGGER.info(f"새로운 에어컨 감지됨: 그룹 {group_idx:02X}, 실내기 {indoor_idx:02X}")
                self.devices[device_key] = True
                
                signal = f"{SIGNAL_NEW_DEVICE}_{self.entry_id}"
                
                # [수정됨] 메인 이벤트 루프 스레드에서 안전하게 디스패처 호출
                self.hass.loop.call_soon_threadsafe(
                    async_dispatcher_send, self.hass, signal, group_idx, indoor_idx
                )

    async def send_packet(self, command_bytes: bytes):
        if self.writer:
            self.writer.write(command_bytes)
            await self.writer.drain()

async def async_setup_entry(hass: HomeAssistant, entry: ConfigEntry) -> bool:
    hub = LGACEW11Hub(hass, entry.data[CONF_IP], entry.data[CONF_PORT], entry.entry_id)
    hass.data.setdefault(DOMAIN, {})[entry.entry_id] = hub
    
    # 먼저 플랫폼들을 셋업 (리스너 등록을 위해)
    await hass.config_entries.async_forward_entry_setups(entry, PLATFORMS)
    
    # 그 다음 백그라운드 소켓 리스닝 시작
    entry.async_create_background_task(hass, hub.connect_and_listen(), "lgac_ew11_listener")
    
    return True

async def async_unload_entry(hass: HomeAssistant, entry: ConfigEntry) -> bool:
    unload_ok = await hass.config_entries.async_unload_platforms(entry, PLATFORMS)
    if unload_ok:
        hass.data[DOMAIN].pop(entry.entry_id)
    return unload_ok