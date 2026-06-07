import serial
import struct

class SerialCommunicator:
    def __init__(self, port='/dev/ttyAMA0', baudrate=9600, timeout=1):
        try:
            self.ser = serial.Serial(port, baudrate, timeout=timeout)
            print(f"[INFO] Serial berhasil dibuka: {port} @ {baudrate} baud")
        except serial.SerialException as e:
            print(f"[ERROR] Serial gagal dibuka: {e}")
            self.ser = None

    def send_coordinate(self, xk, yk, xd, yd):
        if self.ser is None or not self.ser.is_open:
            return
            
        try:
            payload = struct.pack('>HHHH', int(xk), int(yk), int(xd), int(yd))
            self.ser.write(payload)
        except Exception as e:
            print(f"[ERROR] Gagal mengirim data serial: {e}")

    def close(self):
        if self.ser and self.ser.is_open:
            self.ser.close()
            print("[INFO] Koneksi Serial ditutup.")