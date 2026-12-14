class RealHardware:
    def __init__(self):
        self.locker_data = {}
        self.battery_data = {}
        self.connected = False

    def request_locker_data(self):
        package = {
            "package": "request",
            "request_type": "locker_data"
        }    
        return package

    def request_battery_data(self):
        package = {
            "package": "request",
            "request_type": "battery_data"
        }
        return package

    def test_connection(self):
        package = {
            "package": "connection_test"
        }
        return package

    def unlock_locker(self, locker_id):
        if locker_id not in [1, 2, 3, 4,]:
            raise ValueError("Invalid locker number")

        package = {
            "package": "unlock_locker",
            "locker_id": locker_id
        }
        return package

    def process_package(self, package):
        if package["package"] == "locker_data":
            self.locker_data = package["data"]
        
        elif package["package"] == "battery_data":
            self.battery_data = package["data"]
            
        elif package["package"] == "connection_test":
            self.connected = package["data"]["connection"]

    def is_door_closed(self, locker_id):
        locker = f"locker{locker_id}"

        if locker not in self.locker_data:
            return None
        
        return not self.locker_data[locker]["is_open"]
    
    def get_battery_voltage(self):

        if "battery" not in self.battery_data:
            return None

        return self.battery_data["battery"]["voltage"]

hardware = RealHardware()