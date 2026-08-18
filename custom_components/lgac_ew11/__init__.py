import asyncio
import logging
from homeassistant.config_entries import ConfigEntry
from homeassistant.core import HomeAssistant
from homeassistant.helpers.dispatcher import async_dispatcher_send
from .const import DOMAIN, CONF_IP, CONF_PORT, CONF_SYSTEM_TYPE, SIGNAL_NEW_DEVICE, SIGNAL_UPDATE_DEVICE

_LOGGER = logging.getLogger(__name__)
PLATFORMS = ["climate", "sensor", "switch"]

def calculate_checksum(packet_bytes):
    """LG AC 홀수/짝수 비트 반전 체크섬 검증"""
    csum = sum(packet_bytes[:15]) & 0xFF
    csum_odd = csum & 0xAA
    csum_even = 85 - (sum_val := (sum(packet_bytes[:15]) & 0xFF)) & 0x55 # 안전한 비트 연산
    # 원본 saranl 방식의 체크섬 계산
    return ((sum(packet_bytes[:15]) & 0xFF) & 0xAA) + (85 - ((sum(packet_bytes[:15]) & 0xFF) & 0x55)) & 0xFF

def parse_temperature_standard(packet_bytes):
    """
    기존 원본 코드가 사용하던 표준 바이트 슬라이싱 및 십진수 변환 방식
    패킷 구조: [상태, 그룹, 실내기, 동작, 현재온도, 설정온도, 배관1, 배관2, 실외기온도...]
    """
    if len(packet_bytes) < 16:
        return 24.0, 24.0, 25.0, 24.0, 15.0

    # 원본 방식대로 패킷의 해당 바이트 위치에서 정수값을 그대로 추출
    raw_curr = packet_bytes[6]
    raw_target = packet_bytes[7]
    raw_pipe1 = packet_bytes[8]
    raw_pipe2 = packet_bytes[9]
    raw_out = packet_bytes[10]

    # 표준 변환 (기존 원본 코드와 동일하게 바이트 정수값을 온도로 매핑)
    current_temp = float(raw_curr) if 10 <= raw_curr <= 40 else float(raw_curr) # 혹은 필요시 스케일 적용
    target_temp = float(raw_target) if 10 <= raw_target <= 30 else 24.0

    return (
        round(float(raw_curr), 1),
        round(float(raw_target), 1),
        round(float(raw_pipe1), 1),
        round(float(raw_pipe2), 1),
        round(float(raw_out), 1)
    )

def verify_and_parse_packet(packet_bytes, system_type):
    if len(packet_bytes) < 16:
        return None

    # 홀수/짝수 비트 반전 체크섬 검증
    sum_val = sum(packet_bytes[:15]) & 0xFF
    csum_odd = sum_val & 0xAA
    csum_even = 85 - (sum_val & 0x55)
    expected_checksum = (csum_odd + csum_even) & 0xFF
    
    if expected_checksum != packet_bytes[15]:
        return None

    group_idx = packet_bytes[3]
    indoor_idx = packet_bytes[4]

    curr, target, p1, p2, out = parse_temperature_standard(packet_bytes)

    is_operating = packet_bytes[5] > 0
    outdoor_oper = "On" if is_operating else "Off"
    is_locked = (packet_bytes[11] & 0x04) > 0 if len(packet_bytes) > 11 else False

    return {
        "group_idx": group_idx,
        "indoor_idx": indoor_idx,
        "packet_hex": packet_bytes.hex().upper(),
        "current_temperature": curr,
        "target_temperature": target,
        "pipe1_temp": p1,
        "pipe2_temp": p2,
        "outdoor_temp": out,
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