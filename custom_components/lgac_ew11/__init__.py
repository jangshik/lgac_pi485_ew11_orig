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
        # LG 패킷은 일반적으로 80 00 A3 또는 18 02 A3 등으로 시작
        # 패킷 길이(최소 10바이트 이상)를 검증하고 그룹/실내기 번호를 추출합니다.
        if len(data) >= 10:
            # 바이트 배열에서 4번째, 5번째 값이 그룹과 실내기 번호
            group_idx = data[3]
            indoor_idx = data[4]
            
            device_key = (group_idx, indoor_idx)
            
            # 처음 보는 실내기 번호라면?
            if device_key not in self.devices:
                _LOGGER.info(f"새로운 에어컨 감지됨: 그룹 {group_idx:02X}, 실내기 {indoor_idx:02X}")
                self.devices[device_key] = True
                
                # climate, sensor, switch 파일에 기기를 생성하라고 신호를 보냄
                signal = f"{SIGNAL_NEW_DEVICE}_{self.entry_id}"
                async_dispatcher_send(self.hass, signal, group_idx, indoor_idx)

            # TODO: 이후 온도, 모드 등 상세 상태 업데이트 로직 추가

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