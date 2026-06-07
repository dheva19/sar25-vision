import serial
import json
import time
import threading
import random
import paho.mqtt.client as mqtt
import config

class MqttSensorHandler:
    def __init__(self):
        self.robot_state = {
            "ultrasonic": [0.0] * 7, 
            "tof": [0.0] * 6,            
            "yaw": 0.0, "pitch": 0.0, "roll": 0.0
        }
        
        self.mqtt_client = mqtt.Client(mqtt.CallbackAPIVersion.VERSION2) if hasattr(mqtt, 'CallbackAPIVersion') else mqtt.Client()
        self.mqtt_client.on_message = self.on_message

    def on_message(self, client, userdata, msg):
        if msg.topic == config.MQTT_TOPIC_CMD:
            try:
                payload = json.loads(msg.payload.decode('utf-8'))
                print(f"[MQTT] Perintah Gerak -> X: {payload.get('x')}, Y: {payload.get('y')}, Omega: {payload.get('omega')}")
            except Exception as e:
                print(f"[ERROR] Parsing MQTT JSON: {e}")

    def start(self):
        try:
            self.mqtt_client.connect(config.MQTT_BROKER, config.MQTT_PORT, 60)
            self.mqtt_client.subscribe(config.MQTT_TOPIC_CMD)
            self.mqtt_client.loop_start() 
            print(f"[INFO] Terhubung ke MQTT Broker di {config.MQTT_BROKER}")
            
            thread = threading.Thread(target=self.sensor_reader_loop, daemon=True)
            thread.start()
        except Exception as e:
            print(f"[ERROR] Gagal koneksi MQTT: {e}")

    def sensor_reader_loop(self):
        if config.USE_REAL_SENSOR:
            self._read_real_sensor()
        else:
            self._generate_dummy_sensor()

    def _read_real_sensor(self):
        try:
            ser = serial.Serial(config.SENSOR_USB_PORT, config.SENSOR_USB_BAUDRATE, timeout=0.05)
            ser.reset_input_buffer() 
            print("[INFO] Sensor USB Serial terhubung.")
        except Exception as e:
            print(f"[ERROR] Gagal membuka USB Serial Sensor: {e}")
            return

        while True:
            try:
                if ser.in_waiting > 500: 
                    ser.reset_input_buffer()
                    ser.readline() 
                    continue

                line = ser.readline().decode('utf-8', errors='ignore').strip()
                if line:
                    data_list = line.split(',')
                    if len(data_list) == 16 and all(x.strip() != '' for x in data_list):
                        try:
                            self.robot_state["ultrasonic"] = [float(x) for x in data_list[0:7]]
                            self.robot_state["tof"] = [float(x) for x in data_list[7:13]]
                            self.robot_state["yaw"] = float(data_list[13])
                            self.robot_state["pitch"] = float(data_list[14])
                            self.robot_state["roll"] = float(data_list[15])

                            self._publish_data()
                        except ValueError:
                            pass
                time.sleep(0.001) 
            except Exception as e:
                print(f"[ERROR] Loop serial sensor: {e}")
                time.sleep(1)

    def _generate_dummy_sensor(self):
        print("[INFO] Mode Simulasi (Dummy Sensor) aktif. Menghasilkan data random...")
        while True:
            try:
                self.robot_state["ultrasonic"] = [round(random.uniform(5.0, 200.0), 1) for _ in range(7)]
                
                self.robot_state["tof"] = [round(random.uniform(10.0, 1000.0), 1) for _ in range(6)]
                
                self.robot_state["yaw"] = round((self.robot_state["yaw"] + random.uniform(-2.0, 2.0)) % 360, 2)
                self.robot_state["pitch"] = round(random.uniform(-10.0, 10.0), 2)
                self.robot_state["roll"] = round(random.uniform(-10.0, 10.0), 2)

                self._publish_data()
                
                time.sleep(0.1) 
            except Exception as e:
                print(f"[ERROR] Dummy sensor loop: {e}")
                time.sleep(1)

    def _publish_data(self):
        data = {
            "ultrasonic": {f"sensor_{i+1}": v for i, v in enumerate(self.robot_state["ultrasonic"])},
            "tof": {f"sensor_{i+1}": v for i, v in enumerate(self.robot_state["tof"])},
            "imu": {"yaw": self.robot_state["yaw"], "pitch": self.robot_state["pitch"], "roll": self.robot_state["roll"]},
            "timestamp": time.time()
        }
        self.mqtt_client.publish(config.MQTT_TOPIC_SENSOR, json.dumps(data))

    def stop(self):
        self.mqtt_client.loop_stop()
        print("[INFO] MQTT dihentikan.")