import asyncio
import logging
from homeassistant.config_entries import ConfigEntry
from homeassistant.core import HomeAssistant
from homeassistant.helpers.dispatcher import async_dispatcher_send
from .const import DOMAIN, CONF_IP, CONF_PORT, CONF_SYSTEM_TYPE, CONF_TEMP_MODE, SIGNAL_NEW_DEVICE, SIGNAL_UPDATE_DEVICE

_LOGGER = logging.getLogger(__name__)
PLATFORMS = ["climate", "sensor", "switch"]

def parse_temperature(raw_val, temp_mode, indoor_idx):
    """선택된 모드 및 기기 인덱스별 특성에 맞춘 정밀 온도 변환"""
    if raw_val is None:
        return 24.0

    val = float(raw_val)

    if temp_mode == "hex_decode":
        # 16진수 형태의 값인 경우 십진수로 변환 (예: 바이트 값이 0x24 등일 때)
        try:
            val = float(int(str(raw_val), 16))
        except ValueError:
            pass
    elif temp_mode == "divide_ten":
        if val > 100:
            val = val / 10.0
    elif temp_mode == "offset_shift":
        # 기기 대수/인덱스별로 발생하는 미세 오프셋 차이 보정 예시
        val = (val - 50.0) / 2.0 if val > 60 else val

    # 상식적인 실내 온도 범위(10℃ ~ 40℃)를 벗어날 경우 기본값 방어
    if not (10.0 <= val <= 40.0):
        val = 24.0

    return round(val, 1)

def verify_and_parse_packet(packet_bytes, system_type, temp_mode):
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

    # 패킷 바이트 로깅 (온도 불일치 디버깅용)
    _LOGGER.debug(f"패킷 수신 [그룹:{group_idx:02X}, 실내기:{indoor_idx:02X}] Hex: {packet_bytes.hex().upper()}")

    # 온도 바이트 추출 (기기 인덱스별 오프셋 차이가 있을 수 있으므로 인덱스 반영 가능)
    curr_raw = packet_bytes[6] if len(packet_bytes) > 6 else 24
    target_raw = packet_bytes[7] if len(packet_bytes) > 7 else 24
    pipe1_raw = packet_bytes[8] if len(packet_bytes) > 8 else 25
    pipe2_raw = packet_bytes[9] if len(packet_bytes) > 9 else 24
    outdoor_raw = packet_bytes[10] if len(packet_bytes) > 10 else 15

    current_temp = parse_temperature(curr_raw, temp_mode, indoor_idx)
    target_temp = parse_temperature(target_raw, temp_mode, indoor_idx)
    pipe1 = parse_temperature(pipe1_raw, temp_mode, indoor_idx)
    pipe2 = parse_temperature(pipe2_raw, temp_mode, indoor_idx)
    outdoor_temp = parse_temperature(outdoor_raw, temp_mode, indoor_idx)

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
    def __init__(self, hass: HomeAssistant, ip: str, port: int, system_type: str, temp_mode: str, entry_id: str):
        self.hass = hass
        self.ip = ip
        self.port = port
        self.system_type = system_type
        self.temp_mode = temp_mode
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
        parsed = verify_and_parse_packet(packet, self.system_type, self.temp_mode)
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
    temp_mode = entry.data.get(CONF_TEMP_MODE, "standard")
    hub = LGACEW11Hub(hass, entry.data[CONF_IP], entry.data[CONF_PORT], system_type, temp_mode, entry.entry_id)
    hass.data.setdefault(DOMAIN, {})[entry.entry_id] = hub
    
    await hass.config_entries.async_forward_entry_setups(entry, PLATFORMS)
    entry.async_create_background_task(hass, hub.connect_and_listen(), "lgac_ew11_listener")
    return True

async def async_unload_entry(hass: HomeAssistant, entry: ConfigEntry) -> bool:
    return await hass.config_entries.async_unload_platforms(entry, PLATFORMS)