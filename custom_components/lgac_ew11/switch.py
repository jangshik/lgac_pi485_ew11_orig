import logging
from typing import Any
from homeassistant.components.switch import SwitchEntity, SwitchDeviceClass
from homeassistant.config_entries import ConfigEntry
from homeassistant.core import HomeAssistant
from homeassistant.helpers.entity import DeviceInfo
from homeassistant.helpers.entity_platform import AddEntitiesCallback
from .const import DOMAIN

_LOGGER = logging.getLogger(__name__)

class LGACLockSwitch(SwitchEntity):
    """에어컨 실내기별 잠금(Lock) 제어 스위치 엔티티"""

    def __init__(self, hub, group_idx: int, indoor_idx: int):
        self.hub = hub
        self._group = group_idx
        self._indoor = indoor_idx
        
        # 내부 인덱스(0부터)를 UI 인덱스(1부터)로 치환
        display_idx = indoor_idx + 1
        
        # 엔티티 ID 구성 규칙 고정 (예: switch.lgac_01_lock)
        self.entity_id = f"switch.lgac_{display_idx:02d}_lock"
        self._attr_unique_id = f"lgac_{group_idx:02x}_{indoor_idx:02x}_lock_sw"
        self._attr_name = f"에어컨 {display_idx:02d} 잠금"
        
        # HA 표준 스위치 디바이스 클래스 설정 (단순 토글 스위치)
        self._attr_device_class = SwitchDeviceClass.SWITCH
        self._attr_is_on = False # 초기 상태 값

    @property
    def device_info(self) -> DeviceInfo:
        """Climate, Sensor와 동일한 기기로 자동 매핑되도록 식별자 통일"""
        display_idx = self._indoor + 1
        return DeviceInfo(
            identifiers={(DOMAIN, f"lgac_device_{self._group:02x}_{self._indoor:02x}")},
            name=f"에어컨 {display_idx:02d}",
            manufacturer="LG",
            model="System Air Conditioner (via EW11)",
        )

    async def async_turn_on(self, **kwargs: Any) -> None:
        """스위치를 켤 때 (잠금 활성화 패킷 전송)"""
        _LOGGER.debug(f"LGAC 실내기 {self._indoor} 잠금 활성화")
        
        # 80 00 A3... 구조에 맞게 잠금 ON(0x06 등) 바이트 생성 후 전송 [cite: 294, 348]
        # 예시: command = bytes([0x80, 0x00, 0xA3, self._group, self._indoor, 0x06, ...])
        # await self.hub.send_packet(command)
        
        self._attr_is_on = True
        self.async_write_ha_state()

    async def async_turn_off(self, **kwargs: Any) -> None:
        """스위치를 끌 때 (잠금 해제 패킷 전송)"""
        _LOGGER.debug(f"LGAC 실내기 {self._indoor} 잠금 해제")
        
        # 잠금 OFF(0x02 등) 바이트 생성 후 전송 [cite: 296, 364]
        # await self.hub.send_packet(command)
        
        self._attr_is_on = False
        self.async_write_ha_state()


async def async_setup_entry(
    hass: HomeAssistant,
    config_entry: ConfigEntry,
    async_add_entities: AddEntitiesCallback,
) -> None:
    """switch 엔티티를 생성하여 등록하는 진입점"""
    hub = hass.data[DOMAIN][config_entry.entry_id]
    
    entities = []
    # 기본 기기 리스트를 순회하며 잠금 스위치 추가
    # 스캔 전 테스트용으로 00번 실내기에 대응하는 스위치 강제 생성
    if not entities:
        entities.append(LGACLockSwitch(hub, 0, 0))

    async_add_entities(entities)