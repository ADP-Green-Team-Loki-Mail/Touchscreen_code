import paho.mqtt.client as mqtt


BROKER_IP = "127.0.0.1"
PORT = 1883

DELIVERY_TOPIC = "robot/locker/delivery"
SUBSCRIBE_TOPIC = "robot/#"

connected = False
message_handler = None


client = mqtt.Client(
    callback_api_version=mqtt.CallbackAPIVersion.VERSION2,
    client_id="loki_backend"
)


def on_connect(client, userdata, flags, reason_code, properties):
    global connected

    if reason_code == 0:
        connected = True

        print("Connected to MQTT broker")

        client.subscribe(SUBSCRIBE_TOPIC, qos=1)

    else:
        connected = False

        print(f"MQTT connection failed: {reason_code}")


def on_disconnect(client, userdata, flags, reason_code, properties):
    global connected

    connected = False

    print("Disconnected from MQTT broker")


def on_message(client, userdata, msg):

    topic = msg.topic
    payload = msg.payload.decode("utf-8")

    print(f"Received: {topic} - {payload}")

    if message_handler is not None:
        message_handler(topic, payload)


def set_message_handler(handler):
    global message_handler

    message_handler = handler


def publish_delivery_status(locker_id, status):

    if locker_id not in [1, 2, 3, 4]:
        raise ValueError("Invalid locker number")

    if status not in [1, 2, 3]:
        raise ValueError("Invalid delivery status")

    if not connected:
        raise ConnectionError("MQTT broker not connected")

    payload = f"{locker_id}_{status}"

    result = client.publish(
        DELIVERY_TOPIC,
        payload,
        qos=1
    )

    if result.rc != mqtt.MQTT_ERR_SUCCESS:
        raise ConnectionError("MQTT publish failed")

    return result


def start_mqtt():

    client.on_connect = on_connect
    client.on_disconnect = on_disconnect
    client.on_message = on_message

    client.connect_async(BROKER_IP, PORT, keepalive=60)

    client.loop_start()


def stop_mqtt():

    client.disconnect()
    client.loop_stop()

def is_connected():
    return connected