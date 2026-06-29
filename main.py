import sys
import time
import serial
import serial.tools.list_ports
from PyQt6.QtWidgets import (QApplication, QWidget, QVBoxLayout, QHBoxLayout,
                             QLabel, QComboBox, QLineEdit, QPushButton, QTextEdit,
                             QGridLayout, QGroupBox, QScrollArea)
from PyQt6.QtGui import QTextCursor
from PyQt6.QtCore import QThread, pyqtSignal

# Import our modular visibility configuration
import constants


class AutoRefreshComboBox(QComboBox):
    """Custom ComboBox that dynamically scans available COM ports upon user interaction."""

    def showPopup(self):
        self.clear()
        try:
            for port in serial.tools.list_ports.comports():
                self.addItem(port.device)
        except Exception:
            pass
        super().showPopup()


class FullSerialWorker(QThread):
    """Multi-threaded background runtime handling all raw UART communication to the HC-05 module."""
    log_signal = pyqtSignal(str, str)
    data_signal = pyqtSignal(dict)

    def __init__(self, port, mode, command_type=None, payload=None):
        super().__init__()
        self.port = port
        self.mode = mode  # 'read_all', 'write_selected', 'execute_action'
        self.command_type = command_type
        self.payload = payload

    def read_all_responses(self, ser):
        """Extracts and flushes incoming serial buffer messages securely."""
        full_response = ""
        time.sleep(0.15)
        while ser.in_waiting > 0:
            line = ser.readline().decode('utf-8', errors='ignore').strip()
            if line:
                full_response += line + " "
        return full_response.strip()

    def clean_res(self, response, prefix):
        """Polishes raw AT register buffers into clean telemetry values."""
        if prefix in response:
            response = response.replace(prefix, "")
        return response.replace("OK", "").replace("\"", "").strip()

    def run(self):
        ser = None
        try:
            # AT Mode always targets the hardware standard 38400 baud constraint
            ser = serial.Serial(self.port, baudrate=38400, timeout=0.5)
            ser.flushInput()
            ser.flushOutput()

            # ------------------ ENGINE: READ ALL PARAMETERS ------------------
            if self.mode == 'read_all':
                self.log_signal.emit("[>] Verifying connection link...", "#e0e0e0")
                ser.write(b"AT\r\n")
                if "OK" not in self.read_all_responses(ser):
                    self.log_signal.emit(
                        "[-] Connection failed. Please ensure the module is in config mode and the port is connected properly.",
                        "#ff5252")
                    return

                live_data = {}

                # Dynamic Query execution framework
                queries = [
                    ("device_name", b"AT+NAME?\r\n", "+NAME:"),
                    ("pin_code", b"AT+PSWD?\r\n", "+PSWD:"),
                    ("module_mode", b"AT+ROLE?\r\n", "+ROLE:"),
                    ("connect_mode", b"AT+CMODE?\r\n", "+CMODE:"),
                    ("firmware_ver", b"AT+VERSION?\r\n", "+VERSION:"),
                    ("module_address", b"AT+ADDR?\r\n", "+ADDR:"),
                    ("working_state", b"AT+STATE?\r\n", "+STATE:"),
                    ("device_class", b"AT+CLASS?\r\n", "+CLASS:"),
                    ("giac_code", b"AT+IAC?\r\n", "+IAC:"),
                    ("access_pattern", b"AT+IPSCAN?\r\n", "+IPSCAN:"),
                    ("fixed_address", b"AT+BIND?\r\n", "+BIND:"),
                    ("led_io", b"AT+POLAR?\r\n", "+POLAR:"),
                    ("scan_param", b"AT+IPSCAN?\r\n", "+IPSCAN:"),
                    ("shiff_param", b"AT+ENSNIFF?\r\n", "+ENSNIFF:"),
                    ("security_mode", b"AT+SENM?\r\n", "+SENM:")
                ]

                for key, cmd, prefix in queries:
                    if constants.VISIBLE_PARAMETERS.get(key, True):
                        ser.write(cmd)
                        res = self.read_all_responses(ser)
                        if key == "module_mode" and "+ROLE:" in res:
                            val = self.clean_res(res, prefix)
                            live_data[key] = "Master" if val == "1" else "Slave-Loop" if val == "2" else "Slave"
                        elif key == "connect_mode" and "+CMODE:" in res:
                            live_data[key] = "Connect to any" if "1" in res else "Fixed Address"
                        elif key == "device_class":
                            if "+CLASS:" in res:
                                live_data[key] = self.clean_res(res, "+CLASS:")
                            elif "+COD:" in res:
                                live_data[key] = self.clean_res(res, "+COD:")
                            else:
                                live_data[key] = "Unknown"
                        else:
                            live_data[key] = self.clean_res(res, prefix) if prefix in res else "Unknown"

                if constants.VISIBLE_PARAMETERS.get("serial_param", True):
                    ser.write(b"AT+UART?\r\n")
                    res = self.read_all_responses(ser)
                    live_data["serial_param"] = res.split("+UART:")[1].split(",")[
                        0].strip() if "+UART:" in res else "Unknown"

                self.log_signal.emit("[✔] Live telemetry matrix parsed successfully.", "#69f0ae")
                self.data_signal.emit(live_data)

            # ------------------ ENGINE: BATCH WRITE SETTINGS ------------------
            elif self.mode == 'write_selected':
                self.log_signal.emit("[>] Batch writing fields to HC-05 registers...", "#e0e0e0")

                commands_to_execute = [
                    ("device_name", f"AT+NAME={self.payload.get('device_name')}\r\n", "Device Name"),
                    ("pin_code", f"AT+PSWD=\"{self.payload.get('pin_code')}\"\r\n", "Pairing PIN"),
                    ("serial_param", f"AT+UART={self.payload.get('serial_param')},0,0\r\n", "Baud Rate"),
                    ("module_mode",
                     f"AT+ROLE={'1' if 'Master' in self.payload.get('module_mode', '') else '2' if 'Loop' in self.payload.get('module_mode', '') else '0'}\r\n",
                     "Module Role"),
                    ("connect_mode", f"AT+CMODE={'1' if 'any' in self.payload.get('connect_mode', '') else '0'}\r\n",
                     "Connect Strategy"),
                    ("device_class", f"AT+CLASS={self.payload.get('device_class')}\r\n", "Device Class Code"),
                    ("giac_code", f"AT+IAC={self.payload.get('giac_code')}\r\n", "GIAC Code"),
                    ("fixed_address", f"AT+BIND={self.payload.get('fixed_address')}\r\n", "Fixed Target Address"),
                    ("scan_param", f"AT+IPSCAN={self.payload.get('scan_param')}\r\n", "Scan Parameters"),
                    # ("security_mode", f"AT+SENM={self.payload.get('security_mode')}\r\n", "Security Mode")
                ]

                for key, cmd_str, label in commands_to_execute:
                    if key in self.payload:
                        self.log_signal.emit(f"[>] Sending configuration for: {label}...", "#e0e0e0")
                        ser.write(cmd_str.encode('utf-8'))
                        res = self.read_all_responses(ser)

                        if "OK" in res:
                            self.log_signal.emit(f"[✔] Success: {label} has been successfully updated.", "#69f0ae")
                        else:
                            self.log_signal.emit(
                                f"[-] Error: Module rejected {label} payload. (Response: {res if res else 'Timeout'})",
                                "#ff5252")

                if "security_mode" in self.payload:
                    self.log_signal.emit(f"[>] Sending configuration for: Security Mode...", "#e0e0e0")
                    ser.write(f"AT+SENM={self.payload['security_mode']}\r\n".encode('utf-8'))
                    res = self.read_all_responses(ser)

                    if "OK" in res or res.strip() == "" or "0" in res:
                        self.log_signal.emit(f"[✔] Success: Security Mode has been successfully updated.", "#69f0ae")
                    else:
                        self.log_signal.emit(f"[-] Error: Module rejected Security Mode payload. (Response: {res})",
                                             "#ff5252")

                self.log_signal.emit("[🎉] Batch execution finished. Triggering automatic register validation sync...",
                                     "#69f0ae")

                # CRITICAL FIX: Explicitly shut down the current hardware port reference before triggering auto sync thread
                if ser and ser.is_open:
                    ser.close()

                self.mode = 'read_all'
                self.run()
                return

            # ------------------ ENGINE: IMMEDIATE SUB-ACTIONS ------------------
            elif self.mode == 'execute_action':
                actions_map = {
                    'test': b"AT\r\n", 'reset': b"AT+RESET\r\n", 'factory': b"AT+ORGL\r\n",
                    'clear_auth': b"AT+RMAAD\r\n", 'spp_init': b"AT+INIT\r\n",
                    'inquiry': b"AT+INQ\r\n", 'cancel_inquiry': b"AT+INQC\r\n", 'energy_saving': b"AT+ENSNIFF\r\n"
                }
                if self.command_type in actions_map:
                    ser.write(actions_map[self.command_type])
                    res = self.read_all_responses(ser)
                    self.log_signal.emit(
                        f"[{self.command_type.upper()} Response]: {res if res else 'Signal Dispatched'}", "#ffd740")

        except Exception as e:
            self.log_signal.emit(f"[-] Hardware execution error: {str(e)}", "#ff5252")
        finally:
            if ser and ser.is_open:
                ser.close()


class UniversalConfiguratorApp(QWidget):
    """Main Graphic interface handling client telemetry rendering and interaction constraints."""

    def __init__(self):
        super().__init__()
        self.fields = {}
        self.initUI()

    def initUI(self):
        self.setWindowTitle('Universal Advanced HC-05 Engine Terminal')
        self.setGeometry(150, 50, 750, 800)

        main_layout = QVBoxLayout()

        top_layout = QHBoxLayout()
        top_layout.addWidget(QLabel('Interface Port:'))
        self.port_combo = AutoRefreshComboBox()
        top_layout.addWidget(self.port_combo)

        self.read_matrix_btn = QPushButton('Read Telemetry Matrix')
        self.read_matrix_btn.setStyleSheet("background-color: #b3e5fc; font-weight: bold; color: black;")
        self.read_matrix_btn.clicked.connect(self.read_hardware_matrix)
        top_layout.addWidget(self.read_matrix_btn)
        main_layout.addLayout(top_layout)

        scroll = QScrollArea()
        scroll.setWidgetResizable(True)
        container = QWidget()
        self.grid = QGridLayout(container)

        self.grid.addWidget(QLabel("<b>Parameter Token</b>"), 0, 0)
        self.grid.addWidget(QLabel("<b>Live Register (Read-Only)</b>"), 0, 1)
        self.grid.addWidget(QLabel("<b>Mutation Entry (To Set)</b>"), 0, 2)

        self.populate_complete_grid()

        scroll.setWidget(container)
        main_layout.addWidget(scroll)

        btn_layout = QHBoxLayout()
        self.write_btn = QPushButton('Apply Mutation Entries')
        self.write_btn.setStyleSheet("background-color: #c8e6c9; font-weight: bold; color: black;")
        self.write_btn.clicked.connect(self.write_hardware_matrix)
        btn_layout.addWidget(self.write_btn)
        main_layout.addLayout(btn_layout)

        self.extra_box = QGroupBox("Immediate Action Core")
        self.extra_layout = QGridLayout()
        self.setup_action_buttons()
        self.extra_box.setLayout(self.extra_layout)
        main_layout.addWidget(self.extra_box)

        main_layout.addWidget(QLabel('Internal Pipeline Logs:'))
        self.log_box = QTextEdit()
        self.log_box.setReadOnly(True)
        self.log_box.setStyleSheet("background-color: #121212; color: #ffffff; font-family: Consolas, monospace;")
        main_layout.addWidget(self.log_box)

        self.setLayout(main_layout)

    def populate_complete_grid(self):
        """Constructs and flags parameters based on visibility and input masks."""
        all_mutable_parameters = [
            ("Device Name:", "device_name", QLineEdit, None),
            ("Pairing Security PIN:", "pin_code", QLineEdit, None),
            ("Baud Rate Param:", "serial_param", QComboBox, constants.BAUD_RATE_OPTIONS),
            ("Module Mode / Role:", "module_mode", QComboBox, constants.ROLE_OPTIONS),
            ("Connect Strategy Mode:", "connect_mode", QComboBox, constants.CONNECT_MODE_OPTIONS),
            ("Device Class Code:", "device_class", QLineEdit, "HEX6"),
            ("GIAC Access Code:", "giac_code", QLineEdit, "HEX6"),
            ("Access Pattern / Scan:", "access_pattern", QLineEdit, "PATTERN"),
            ("Fixed Target Address:", "fixed_address", QLineEdit, "MAC"),
            ("Scan Parameters:", "scan_param", QLineEdit, "PATTERN"),
            ("Security Mode Token:", "security_mode", QLineEdit, "SECURITY")
        ]

        row = 1
        for label, key, widget_type, options in all_mutable_parameters:
            lbl = QLabel(label)
            curr = QLineEdit()
            curr.setReadOnly(True)
            curr.setPlaceholderText("No live telemetry")

            if widget_type == QLineEdit:
                tgt = QLineEdit()
                if options == "HEX6":
                    tgt.setInputMask(">HHHHHH;_")
                    tgt.setPlaceholderText("e.g. 001F00")
                elif options == "MAC":
                    tgt.setInputMask(">HHHH,HH,HHHHHH;_")
                    tgt.setPlaceholderText("1234,56,ABCDEF")
                elif options == "SECURITY":
                    tgt.setInputMask("9,9;_")  # FIX: Accept two distinct parameters separated by a comma
                    tgt.setPlaceholderText("e.g. 3,1")
                elif options == "PATTERN":
                    tgt.setPlaceholderText("e.g. 1024,512,1024,512")
            else:
                tgt = QComboBox()
                tgt.addItems(options)

            self.grid.addWidget(lbl, row, 0)
            self.grid.addWidget(curr, row, 1)
            self.grid.addWidget(tgt, row, 2)
            self.fields[key] = {"read": curr, "write": tgt, "label_widget": lbl}

            visible = constants.VISIBLE_PARAMETERS.get(key, True)
            lbl.setVisible(visible)
            curr.setVisible(visible)
            tgt.setVisible(visible)
            row += 1

        read_only_parameters = [
            ("firmware_ver", "Firmware ROM Version:"),
            ("module_address", "Hardware MAC Address:"),
            ("working_state", "Active Execution State:"),
            ("led_io", "LED Polarity Pin Status:"),
            ("pio_output", "PIO Dynamic Pin Output:"),
            ("shiff_param", "SHIFF Param Status:")
        ]
        for key, label in read_only_parameters:
            lbl = QLabel(label)
            curr = QLineEdit()
            curr.setReadOnly(True)
            curr.setPlaceholderText("No live telemetry")
            tgt = QLineEdit("[System Param]")
            tgt.setDisabled(True)

            self.grid.addWidget(lbl, row, 0)
            self.grid.addWidget(curr, row, 1)
            self.grid.addWidget(tgt, row, 2)
            self.fields[key] = {"read": curr, "write": None, "label_widget": lbl}

            visible = constants.VISIBLE_PARAMETERS.get(key, True)
            lbl.setVisible(visible)
            curr.setVisible(visible)
            tgt.setVisible(visible)
            row += 1

    def setup_action_buttons(self):
        """Constructs immediate action triggers based on visibility configurations."""
        actions = [
            ("Ping Link (AT)", "test", "test_cmd"),
            ("Soft Reset", "reset", "reset_cmd"),
            ("Factory Restore", "factory", "factory_default"),
            ("Wipe Pair Memory", "clear_auth", "auth_device_mgmt"),
            ("Initialize SPP Lib", "spp_init", "spp_init"),
            ("Inquiry Bluetooth", "inquiry", "inquiry_device"),
            ("Cancel Inquiry", "cancel_inquiry", "inquiry_device"),
            ("Energy Saving mode", "energy_saving", "energy_saving")
        ]
        col = 0
        for label, token, config_key in actions:
            btn = QPushButton(label)
            btn.clicked.connect(lambda checked, t=token: self.trigger_action(t))
            self.extra_layout.addWidget(btn, 0, col)
            btn.setVisible(constants.VISIBLE_PARAMETERS.get(config_key, True))
            col += 1

    def append_log(self, text, color):
        self.log_box.append(f"<span style='color: {color};'>{text}</span>")
        self.log_box.moveCursor(QTextCursor.MoveOperation.End)

    def process_live_telemetry(self, data):
        """Populates read column cells dynamically with parsed runtime data."""
        for key, value in data.items():
            if key in self.fields:
                self.fields[key]["read"].setText(value)

    def read_hardware_matrix(self):
        self.log_box.clear()
        port = self.port_combo.currentText()
        if not port:
            self.append_log("[-] Aborted: Select valid active serial COM channel.", "#ff5252")
            return
        self.worker = FullSerialWorker(port, 'read_all')
        self.worker.log_signal.connect(self.append_log)
        self.worker.data_signal.connect(self.process_live_telemetry)
        self.worker.start()

    def write_hardware_matrix(self):
        port = self.port_combo.currentText()
        if not port:
            self.append_log("[-] Aborted: Select valid active serial COM channel.", "#ff5252")
            return

        payload = {}
        for key, widgets in self.fields.items():
            if widgets["write"] is not None and widgets["label_widget"].isVisible():
                if isinstance(widgets["write"], QLineEdit):
                    val = widgets["write"].text().strip()
                    # Skip empty layouts, unpopulated masks, or placeholder flags
                    if val and val != "," and val != ",," and val != "0 to 4":
                        payload[key] = val
                elif isinstance(widgets["write"], QComboBox):
                    payload[key] = widgets["write"].currentText()

        if not payload:
            self.append_log("[!] Notice: No new modification entries were detected to be written.", "#ffd740")
            return

        self.worker = FullSerialWorker(port, 'write_selected', payload=payload)
        self.worker.log_signal.connect(self.append_log)
        self.worker.data_signal.connect(self.process_live_telemetry)
        self.worker.start()

    def trigger_action(self, token):
        port = self.port_combo.currentText()
        if not port:
            self.append_log("[-] Aborted: Select valid active serial COM channel.", "#ff5252")
            return
        self.worker = FullSerialWorker(port, 'execute_action', command_type=token)
        self.worker.log_signal.connect(self.append_log)
        self.worker.start()


if __name__ == '__main__':
    app = QApplication(sys.argv)
    ex = UniversalConfiguratorApp()
    ex.show()
    sys.exit(app.exec())