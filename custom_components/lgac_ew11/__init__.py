import asyncio
import logging
from homeassistant.config_entries import ConfigEntry
from homeassistant.core import HomeAssistant
from homeassistant.helpers.dispatcher import async_dispatcher_send
from .const import DOMAIN, CONF_IP, CONF_PORT, SIGNAL_NEW_DEVICE, SIGNAL_UPDATE_DEVICE

_LOGGER = logging.getLogger(__name__)
PLATFORMS = ["climate", "sensor", "switch"]

def verify_and_parse_packet(packet_bytes):
    """
    saranl님의 원본 코드에 기반한 LG PI485 패킷 체크섬 검증 및 데이터 추출
    """
    if len(packet_bytes) < 16:
        return None

    # 1. 체크섬 검증 (홀수/짝수 비트 반전 연산)
    sum_val = sum(packet_bytes[:15]) & 0xFF
    csum_odd = sum_val & 0xAA
    csum_even = 85 - (sum_val & 0x55)
    expected_checksum = (csum_odd + csum_even) & 0xFF
    
    # 마지막 바이트가 체크섬
    actual_checksum = packet_bytes[15]
    if expected_checksum != actual_checksum:
        # 체크섬 불일치 시 패킷 폐기 (로그 디버깅용으로 남김)
        return None

    group_idx = packet_bytes[3]
    indoor_idx = packet_bytes[4]

    # 2. 실제 패킷 바이트 매핑 (LG PI485 규격 기준)
    # 온도 값들은 일반적으로 바이트 데이터를 특정 스케일(예: /10 또는 정수 변환)로 처리
    current_temp = packet_bytes[6] if len(packet_bytes) > 6 else 24.0
    target_temp = packet_bytes[7] if len(packet_bytes) > 7 else 24.0
    
    # 배관 온도 및 실외기 온도 바이트 매핑
    pipe1 = packet_bytes[8] if len(packet_bytes) > 8 else 25.0
    pipe2 = packet_bytes[9] if len(packet_bytes) > 9 else 24.0
    outdoor_temp = packet_bytes[10] if len(packet_bytes) > 10 else 15.0

    # 실외기 작동 여부 및 운전 상태 바이트 판별 (값이 0보다 크면 On)
    is_operating = packet_bytes[5] > 0
    outdoor_oper = "On" if is_operating else "Off"

    # 리모컨 잠금 상태 판별 (특정 비트 여부)
    is_locked = (packet_bytes[11] & 0x04) > 0 if len(packet_bytes) > 11 else False

    return {
        "group_idx": group_idx,
        "indoor_idx": indoor_idx,
        "packet_hex": packet_bytes.hex().upper(),
        "current_temperature": float(current_temp),
        "target_temperature": float(target_temp),
        "pipe1_temp": float(pipe1),
        "pipe2_temp": float(pipe2),
        "outdoor_temp": float(outdoor_temp),
        "outdoor_oper": outdoor_oper,
        "is_on": is_operating,
        "is_locked": is_locked
    }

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
                buffer = bytearray()
                while True:
                    data = await self.reader.read(1024)
                    if not data:
                        break
                    buffer.extend(data)
                    # 패킷 단위(16바이트)로 끊어서 처리
                    while len(buffer) >= 16:
                        packet = bytes(buffer[:16])
                        del buffer[:16]
                        await self.process_raw_packet(packet)
            except Exception as e:
                _LOGGER.error(f"EW11 연결 오류: {e}, 5초 후 재시도")
                await asyncio.sleep(5)

    async def process_raw_packet(self, packet: bytes):
        parsed = verify_and_parse_packet(packet)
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
        
        # 제어 명령 패킷 구성 (saranl님의 공유 시트 방식 적용)
        packet = bytearray([0x80, 0x00, 0xA3, group_idx, indoor_idx, 0x03, int(value)])
        csum = sum(packet) & 0xFF
        csum_odd = csum & 0xAA
        csum_even = 85 - (csum & 0x55)
        packet.append((csum_odd + csum_even) & 0xFF)
        
        self.writer.write(bytes(packet))
        await self.writer.drain()
        _LOGGER.info(f"실시간 제어 패킷 전송: 그룹 {group_idx:02X}, 실내기 {indoor_idx:02X}, 값 {value}")

async def async_setup_entry(hass: HomeAssistant, entry: ConfigEntry) -> bool:
    hub = LGACEW11Hub(hass, entry.data[CONF_IP], entry.data[CONF_PORT], entry.entry_id)
    hass.data.setdefault(DOMAIN, {})[entry.entry_id] = hub
    
    await hass.config_entries.async_forward_entry_setups(entry, PLATFORMS)
    entry.async_create_background_task(hass, hub.connect_and_listen(), "lgac_ew11_listener")
    return True

async def async_unload_entry(hass: HomeAssistant, entry: ConfigEntry) -> bool:
    return await hass.config_entries.async_unload_platforms(entry, PLATFORMS)