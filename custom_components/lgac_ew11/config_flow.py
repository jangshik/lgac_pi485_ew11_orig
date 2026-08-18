from homeassistant import config_entries
import voluptuous as vol
from .const import DOMAIN, DEFAULT_PORT, CONF_IP, CONF_PORT, CONF_TEMP_STEP, CONF_SYSTEM_TYPE

class LGACEW11ConfigFlow(config_entries.ConfigFlow, domain=DOMAIN):
    VERSION = 1

    async def async_step_user(self, user_input=None):
        if user_input is not None:
            return self.async_create_entry(
                title=f"LGAC EW11 ({user_input[CONF_IP]})", 
                data=user_input
            )

        # UI에서 단배관 및 다배관 방식을 선택할 수 있는 드롭다운 추가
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
            })
        )