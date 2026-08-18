DOMAIN = "lgac_ew11"
DEFAULT_PORT = 8899
CONF_IP = "ip"
CONF_PORT = "port"
CONF_TEMP_STEP = "temp_step"  # 온도 조절 단위 상수 추가
# 새로운 기기가 감지되었을 때 보낼 신호 이름
SIGNAL_NEW_DEVICE = f"{DOMAIN}_new_device"
SIGNAL_UPDATE_DEVICE = f"{DOMAIN}_update_device"