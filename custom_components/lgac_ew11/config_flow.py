from homeassistant import config_entries
import voluptuous as vol
from .const import DOMAIN, DEFAULT_PORT, CONF_IP, CONF_PORT, CONF_TEMP_STEP, CONF_SYSTEM_TYPE, CONF_TEMP_MODE

class LGACEW11ConfigFlow(config_entries.ConfigFlow, domain=DOMAIN):
    VERSION = 1

    async def async_step_user(self, user_input=None):
        if user_input is not None:
            return self.async_create_entry(
                title=f"LGAC EW11 ({user_input[CONF_IP]})", 
                data=user_input
            )

        return self.async_show_form(
            step_id="user",
            data_schema=vol.Schema({
                vol.Required(CONF_IP): str,
                vol.Required(CONF_PORT, default=DEFAULT_PORT): int,
                vol.Required(CONF_TEMP_STEP, default=1.0): vol.In([0.5, 1.0]),
                vol.Required(CONF_SYSTEM_TYPE, default="single_pipe"): vol.In({
                    "single_pipe": "단배관 (CEN 포트 직접 연결)",
                    "multi_pipe": "다배관 (PI485 Gateway 연동)"
                }),
                vol.Required(CONF_TEMP_MODE, default="standard"): vol.In({
                    "standard": "기본 스케일 (1:1 정수)",
                    "hex_decode": "16진수/BCD 변환 (예: 0x24 -> 24)",
                    "divide_ten": "10배수 축소 (예: 240 -> 24.0)",
                    "offset_shift": "오프셋 보정 모드"
                }),
            })
        )