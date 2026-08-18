import asyncio
import logging
from homeassistant.config_entries import ConfigEntry
from homeassistant.core import HomeAssistant
from homeassistant.helpers.dispatcher import async_dispatcher_send
from .const import DOMAIN, CONF_IP, CONF_PORT, CONF_SYSTEM_TYPE, SIGNAL_NEW_DEVICE, SIGNAL_UPDATE_DEVICE

_LOGGER = logging.getLogger(__name__)
PLATFORMS = ["climate", "sensor", "switch"]

def parse_temperature(raw_val, system_type):
    """단배관과 다배관의 온도 패킷 값 차이에 따른 스케일 보정 함수"""
    if raw_val is None:
        return 24.0
    # 다배관(PI485)과 단배관의 패킷 표현 방식에 맞춰 소수점 및 배율 조정
    if system_type == "multi_pipe":
        # 다배관 패킷이 10배수로 들어오는 경우 대응 (예: 240 -> 24.0)
        if raw_val > 100:
            return float(raw_val) / 10.0
    return float(raw_val)

def verify_and_parse_packet(packet_bytes, system_type):
    """체크섬 검증 및 설정된 시스템 타입에 따른 정밀 패킷 파싱"""
    if len(packet_bytes) < 16:
        return None

    # 체크섬 검증 (홀수/짝수 비트 반전 연산)
    sum_val = sum(packet_bytes[:15]) & 0xFF
    csum_odd = sum_val & 0xAA
    csum_even = 85 - (sum_val & 0x55)
    expected_checksum = (csum_odd + csum_even) & 0xFF
    
    if expected_checksum != packet_bytes[15]:
        return None

    group_idx = packet_bytes[3]
    indoor_idx = packet_bytes[4]

    # 온도 및 상태 데이터 추출 후 시스템 타입별 보정 적용
    current_temp = parse_temperature(packet_bytes[6] if len(packet_bytes) > 6 else 24, system_type)
    target_temp = parse_temperature(packet_bytes[7] if len(packet_bytes) > 7 else 24, system_type)
    
    pipe1 = parse_temperature(packet_bytes[8] if len(packet_bytes) > 8 else 25, system_type)
    pipe2 = parse_temperature(packet_bytes[9] if len(packet_bytes) > 9 else 24, system_type)
    outdoor_temp = parse_temperature(packet_bytes[10] if len(packet_bytes) > 10 else 15, system_type)

    is_operating = packet_bytes[5] > 0
    outdoor_oper = "On" if is_operating else "Off"
    is_locked = (packet_bytes[11] & 0x04) > 0 if len(packet_bytes) > 11 else False

    return {
        "group_idx": group_idx,
        "indoor_idx": indoor_idx,
        "packet_hex": packet_bytes.hex().upper(),
        "current_temperature": current_temp,
        "target_temperature": target_temp,
        "pipe1_temp": pipe1,
        "pipe2_temp": pipe2,
        "outdoor_temp": outdoor_temp,
        "outdoor_oper": outdoor_oper,
        "is_on": is_operating,
        "is_locked": is_locked
    }

class LGACEW11Hub:
    def __init__(self, hass: HomeAssistant, ip: str, port: int, system_type: str, entry_id: str):
        self.hass = hass
        self.ip = ip
        self.port = port
        self.system_type = system_type
        self.entry_id = entry_id
        self.devices = {}
        self.reader = None
        self.writer = None

    async def connect_and_listen(self):
        while True:
            try:
                self.reader, self.writer = await asyncio.open_connection(self.ip, self.port)
                _LOGGER.info(f"EW11 소켓 연결 성공 ({self.ip}:{self.port})")
                buffer = bytearray()
                while True:
                    data = await self.reader.read(1024)
                    if not data:
                        break
                    buffer.extend(data)
                    while len(buffer) >= 16:
                        packet = bytes(buffer[:16])
                        del buffer[:16]
                        await self.process_raw_packet(packet)
            except Exception as e:
                _LOGGER.error(f"EW11 연결 오류: {e}, 5초 후 재시도")
                await asyncio.sleep(5)

    async def process_raw_packet(self, packet: bytes):
        parsed = verify_and_parse_packet(packet, self.system_type)
        if not parsed:
            return

        group_idx = parsed["group_idx"]
        indoor_idx = parsed["indoor_idx"]
        device_key = (group_idx, indoor_idx)

        self.devices[device_key] = parsed

        signal_new = f"{SIGNAL_NEW_DEVICE}_{self.entry_id}"
        signal_update = f"{SIGNAL_UPDATE_DEVICE}_{self.entry_id}_{group_idx}_{indoor_idx}"

        self.hass.loop.call_soon_threadsafe(
            async_dispatcher_send, self.hass, signal_new, group_idx, indoor_idx
        )
        self.hass.loop.call_soon_threadsafe(
            async_dispatcher_send, self.hass, signal_update, parsed
        )

    async def send_command(self, group_idx, indoor_idx, cmd_type, value):
        if not self.writer:
            return
        
        packet = bytearray([0x80, 0x00, 0xA3, group_idx, indoor_idx, 0x03, int(value)])
        csum = sum(packet) & 0xFF
        csum_odd = csum & 0xAA
        csum_even = 85 - (csum & 0x55)
        packet.append((csum_odd + csum_even) & 0xFF)
        
        self.writer.write(bytes(packet))
        await self.writer.drain()

async def async_setup_entry(hass: HomeAssistant, entry: ConfigEntry) -> bool:
    system_type = entry.data.get(CONF_SYSTEM_TYPE, "single_pipe")
    hub = LGACEW11Hub(hass, entry.data[CONF_IP], entry.data[CONF_PORT], system_type, entry.entry_id)
    hass.data.setdefault(DOMAIN, {})[entry.entry_id] = hub
    
    await hass.config_entries.async_forward_entry_setups(entry, PLATFORMS)
    entry.async_create_background_task(hass, hub.connect_and_listen(), "lgac_ew11_listener")
    return True

async def async_unload_entry(hass: HomeAssistant, entry: ConfigEntry) -> bool:
    return await hass.config_entries.async_unload_platforms(entry, PLATFORMS)