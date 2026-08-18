from homeassistant import config_entries
import voluptuous as vol
from .const import DOMAIN, DEFAULT_PORT, CONF_IP, CONF_PORT, CONF_TEMP_STEP

class LGACEW11ConfigFlow(config_entries.ConfigFlow, domain=DOMAIN):
    """UI 설정을 위한 흐름 제어"""
    VERSION = 1

    async def async_step_user(self, user_input=None):
        if user_input is not None:
            return self.async_create_entry(title=f"LGAC EW11 ({user_input[CONF_IP]})", data=user_input)

        # vol.In을 사용하여 0.5, 1.0 선택 드롭다운 생성
        return self.async_show_form(
            step_id="user",
            data_schema=vol.Schema({
                vol.Required(CONF_IP): str,
                vol.Required(CONF_PORT, default=DEFAULT_PORT): int,
                vol.Required(CONF_TEMP_STEP, default=1.0): vol.In([0.5, 1.0]),
            })
        )