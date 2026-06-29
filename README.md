# HC-05 Universal Bluetooth Configurator & Hardware Board

An advanced, multi-threaded GUI application built with **PyQt6** and **pySerial** designed to easily configure HC-05 Bluetooth modules using standard AT commands. This repository also includes full Altium Designer hardware project files for a custom programmer board.

![Software Preview](preview.png)

## ⚡ Critical Hardware Note (Experience-Based)
> ⚠️ **IMPORTANT:** Based on rigorous testing, the **ENABLE (EN/KEY)** pin of the HC-05 module **MUST be tied to 5V simultaneously** while powering up and flashing configurations. If this pin is left floating or tied to 3.3V, the module will reject or ignore several advanced AT commands.

---
## 🏢 Enterprise Customization & Whitelabeling
This software is architected with a strict modular approach, making it production-ready for corporate deployment and organizational whitelabeling:

- **UI Parameter Filtering**: By toggling individual parameters between `True` and `False` inside `constants.py`, organizations can completely strip down or restrict the interface. This prevents field operators from accidentally accessing or modifying sensitive registers.
- **Fixed Baud Rate Constraint**: The application can be easily locked into a singular, unchangeable corporate standard Baud Rate. This optimizes workflow consistency and eliminates communication mismatch errors during bulk hardware provisioning.
## 🛠️ Hardware Features & PCB
Inside the `/Hardware` directory, you will find the complete **Altium Designer** project:
- Optimized schematic for stable UART communication.
- Hardware-level 5V triggering for the Enable pin.
- Compact PCB layout ready for manufacturing.

| PCB 2D               | PCB 3D              |
|----------------------|---------------------|
| ![Front](pcb_2D.png) | ![Back](pcb_3D.png) |

---

## 💻 Software Features
- **Dynamic UI Generation**: Toggle parameters easily via `constants.py`.
- **Input Validation & Masks**: Strict hardware-level constraints (Hex, MAC syntax, Security layout) to prevent invalid commands.
- **Real-Time Synchronized Logs**: Step-by-step reporting with an automatic validation sync after batch writing.
- **Multi-Threaded Architecture**: Non-blocking serial communications using PyQ6 `QThread`.

## How to Run the Software

1. Clone the repository:
   ```bash
   git clone https://github.com/sisi-cpp/HC05-Universal-Configurator.git
   
2. Install dependencies:
   ```bash
   pip install -r requirements.txt

3. Connect your custom board, ensure the EN pin is at 5V, and power it up into AT mode (slow blinking LED).

4. Run the application:
    ```bash
   python main.py