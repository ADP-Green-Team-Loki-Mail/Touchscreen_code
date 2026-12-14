from fastapi import FastAPI, WebSocket, WebSocketDisconnect, HTTPException
from hardware import hardware
from pydantic import BaseModel
import mqtt_interface
import asyncio
from queue import Queue, Empty
from contextlib import asynccontextmanager
from fastapi.staticfiles import StaticFiles
from pathlib import Path

@asynccontextmanager
async def lifespan(app: FastAPI):

    print("Starting LOKI backend")

    mqtt_interface.set_message_handler(receive_mqtt_message)
    mqtt_interface.start_mqtt()

    monitor_task = asyncio.create_task(monitor_robot())

    try:
        yield

    finally:
        monitor_task.cancel()

        try:
            await monitor_task
        except asyncio.CancelledError:
            pass

        mqtt_interface.stop_mqtt()

        print("LOKI backend stopped")


app = FastAPI(
    title="LOKI Backend",
    lifespan=lifespan
)

state = {
    "mode":"idle",
    "destination_room":None,
    "battery": None,
    "connected": False,
    "pin_locked": False,
    "active_locker":None,
    "deposit_declared": False,
    "deposit_recorded": None
}

lockers = {
    1: {"room": None, "pin": None, "status":"unknown"},
    2: {"room": None, "pin": None, "status":"unknown"},
    3: {"room": None, "pin": None, "status":"unknown"},
    4: {"room": None, "pin": None, "status":"unknown"}

}
clients = set()
failed_attempts = 0
MAX_ATTEMPTS = 3
door_opened = False
mqtt_messages = Queue()

def update_locker(locker_id, room, pin, status):

    if locker_id not in lockers:
        raise ValueError("Invalid locker number")

    lockers[locker_id]["room"] = room
    lockers[locker_id]["pin"] = pin
    lockers[locker_id]["status"] = status


def lockers_view():
    public_lockers = []

    for locker_id, locker in lockers.items():
        public_lockers.append({
            "id": locker_id,
            "room": locker["room"],
            "status": locker["status"]
        })
    return public_lockers

def public_state():
    return{
        **state,
        "lockers": lockers_view(),
        "debug": False
    }

async def push():
    for client in list(clients):
        try:
            await client.send_json(public_state())

        except Exception:
            clients.discard(client)



@app.websocket("/ws")
async def ws_endpoint(ws: WebSocket):
    await ws.accept()
    clients.add(ws)

    try:
        await ws.send_json(public_state())

        while True:
            await ws.receive_text()

    except WebSocketDisconnect:
        pass

    finally:
        clients.discard(ws)

def find_delivery(pin):
    for locker_id, locker in lockers.items():

        if(
            locker["pin"] == pin
            and locker["room"] == state["destination_room"]
            and locker["status"] == "full"
        ):
          return locker_id
    return None

def find_destination_locker():

    matching_lockers = []

    for locker_id, locker in lockers.items():

        if (
            state["destination_room"] is not None
            and locker["room"] == state["destination_room"]
            and locker["status"] == "full"
        ):
            matching_lockers.append(locker_id)

    if len(matching_lockers) == 1:
        return matching_lockers[0]

    return None

def incorrect_pin():
    global failed_attempts

    failed_attempts += 1

    if failed_attempts >= MAX_ATTEMPTS:
        state["pin_locked"] = True

def reset_pin_attempts():
    global failed_attempts

    failed_attempts = 0
    state["pin_locked"] = False

def notify_delivery_status(locker_id, status):
    try:
        mqtt_interface.publish_delivery_status(locker_id, status)
    except Exception as exc:
        print(f"MQTT notification failed: {exc}")

async def close_locker():
    global door_opened

    locker_id = state["active_locker"]

    if locker_id is None:
        return

    if state["mode"] != "unlocked":
        return

    if state["deposit_declared"]:
        update_locker(locker_id, None, None, "outgoing")

    else:
        update_locker(locker_id, None, None, "empty")

    state["deposit_recorded"] = state["deposit_declared"]
    state["deposit_declared"] = False
    state["active_locker"] = None
    state["mode"] = "locker_closed"
    door_opened = False

    await push()

async def check_locker():
    global door_opened

    locker_id = state["active_locker"]

    if locker_id is None:
        return

    closed = hardware.is_door_closed(locker_id)

    if closed is None:
        return

    if closed is False:
        door_opened = True
        state["mode"] = "unlocked"
        await push()

    elif closed is True and door_opened:
        await close_locker()

class PinIn(BaseModel):
    pin: str


@app.post("/api/pin")
async def submit_pin(body: PinIn):
    global door_opened

    if state["mode"] != "awaiting_pin":
        return {"ok": False, "message": "Not awaiting PIN"}

    if state["pin_locked"]:
        return {
            "ok": False,
            "locked": True,
            "attempts_left": 0
        }

    locker_id = find_delivery(body.pin)

    if locker_id is not None:
        try:
            hardware.unlock_locker(locker_id)

        except Exception:
            return {
                "ok": False,
                "message": "Could not request unlock"
            }
        reset_pin_attempts()

        state["active_locker"] = locker_id
        state["mode"] = "unlock_pending"
        state["deposit_declared"] = False
        door_opened = False
        notify_delivery_status(locker_id, 1)
        await push()
        
        return {
            "ok": True,
            "locker_id": locker_id
        }
        incorrect_pin()

    if state["pin_locked"]:

        intended_locker = find_destination_locker()

        if intended_locker is not None:
            notify_delivery_status(intended_locker, 2)

    await push()

    return {
        "ok": False,
        "locked": state["pin_locked"],
        "attempts_left": MAX_ATTEMPTS - failed_attempts
    }
        
class DepositIn(BaseModel):
    declared: bool


@app.post("/api/locker/{locker_id}/declare-deposit")
async def declare_deposit(locker_id: int, body: DepositIn):

    if (
        state["mode"] != "unlocked"
        or state["active_locker"] != locker_id
    ):
        raise HTTPException(409, "That locker is not open")

    state["deposit_declared"] = body.declared

    return {"ok": True}

@app.post("/api/lift-help")
async def lift_help():

    if state["mode"] != "lift_assistance":
        raise HTTPException(409, "LOKI is not requesting lift help")

    state["lift_help_received"] = True

    # TODO: Notify navigation system

    await push()

    return {"ok": True}

#MQTT
def receive_mqtt_message(topic, payload):
    mqtt_messages.put((topic, payload))


async def process_mqtt_message(topic, payload):

    if topic == "robot/battery/soc":

        battery = float(payload)

        if 0 <= battery <= 100:
            state["battery"] = battery

    elif topic == "robot/motion/speed":
        state["speed"] = float(payload)

    elif topic == "robot/location/current":
        state["current_location"] = payload

    elif topic == "robot/location/next":
        state["next_location"] = payload

    elif topic == "robot/locker/locked":
        state["locker_locked_status"] = payload

    else:
        return

    await push()

#UART
async def process_hardware_package(package):

    hardware.process_package(package)

    if package["package"] == "locker_data":

        await check_locker()

    elif package["package"] == "battery_data":

        state["battery_voltage"] = hardware.get_battery_voltage()

    elif package["package"] == "connection_test":

        state["connected"] = hardware.connected

    await push()

 #missed delivery
async def missed_delivery():

    if state["mode"] != "awaiting_pin":
        return False

    if state["pin_locked"]:
        return False

    locker_id = find_destination_locker()

    if locker_id is None:
        print("Unable to identify missed delivery locker")
        return False

    notify_delivery_status(locker_id, 3)

    state["mode"] = "delivery_missed"

    await push()

    return True


async def monitor_robot():

    while True:

        for _ in range(100):

            try:
                topic, payload = mqtt_messages.get_nowait()

            except Empty:
                break

            try:
                await process_mqtt_message(topic, payload)

            except Exception as exc:
                print(f"MQTT processing error: {exc}")

        await asyncio.sleep(0.1)

# Frontend


BASE = Path(__file__).resolve().parent
FRONTEND = BASE.parent / "frontend"

app.mount(
    "/",
    StaticFiles(directory=FRONTEND, html=True),
    name="frontend"
)