# ==============================================================================
# REMOTELY CONTROL UI VISIBILITY (TOGGLE TRUE/FALSE TO SHOW/HIDE IN THE GRID)
# ==============================================================================

VISIBLE_PARAMETERS = {
    # 1. Device Core Identifiers
    "device_name": True,
    "pin_code": True,
    "serial_param": True,
    "module_mode": True,
    "connect_mode": True,

    # 2. System Queries (Read Only)
    "firmware_ver": True,
    "module_address": True,
    "working_state": True,

    # 3. Advanced Networking & Parameters
    "device_class": False,
    "giac_code": False,
    "access_pattern": True,
    "fixed_address": True,
    "scan_param": True,
    "shiff_param": True,
    "security_mode": True,

    # 4. LED & Hardware Pins
    "led_io": True,
    "pio_output": True,

    # 5. Device Scanning & SPP Actions
    "spp_init": True,
    "inquiry_device": True,
    "energy_saving": True
}

# Pre-defined options for ComboBox structures
BAUD_RATE_OPTIONS = ["9600", "19200", "38400", "57600", "115200", "230400"]
ROLE_OPTIONS = ["Slave (0)", "Master (1)", "Slave-Loop (2)"]
CONNECT_MODE_OPTIONS = ["Connect to any (1)", "Connect to fixed address (0)"]
SCAN_MODE_OPTIONS = ["Standard (0)", "RSSI (1)"]