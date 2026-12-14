# Touchscreen_code

Application layer for the LOKI autonomous mail delivery robot.

## File Descriptions

| File | Description |
|---|---|
| `main.py` | FastAPI backend containing application logic and robot state management. |
| `hardware.py` | UART package generation and incoming hardware data processing. |
| `hardware1.py` | Alternative hardware interface designed to call functions directly from an external UART module, awaiting integration. |
| `mqtt_interface.py` | MQTT connection, publishing and subscription functions. |
| `requirements.txt` | Required Python libraries. |
| `index.html` | Touchscreen interface structure. |
| `style.css` | Touchscreen interface styling. |
| `script.js` | Dynamic interface updates and user interactions. |

## Running the Application

Open a terminal within the backend folder and install the required libraries:

```bash
python -m pip install -r requirements.txt
```

Start the backend:

```bash
python -m uvicorn main:app --reload
```

Open `http://localhost:8000` in a web browser.

## Communication Interfaces

- **UART:** Locker control, door status, battery readings and hardware connection status.
- **MQTT:** Communication with navigation and the post room application.
- **WebSocket:** Communication between the backend and touchscreen interface.

## Hardware Interface Versions

Two versions of the hardware interface have been included to accommodate different UART integration approaches.

- `hardware.py` generates and returns packages using the agreed UART package formats.
- `hardware1.py` directly calls functions from an external UART module. These functions are awaiting implementation by the hardware subsystem team.

Both versions process incoming hardware packages and store hardware readings.

The backend currently uses `hardware.py`.

Incoming hardware packages should be passed to `process_hardware_package(package)` in `main.py` using the backend's asynchronous event loop.

## Outstanding Integration

- [ ] UART transmission and reception.
- [ ] Navigation communication.
- [ ] Post room communication.
- [ ] Full system integration and testing.
