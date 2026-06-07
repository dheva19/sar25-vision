import cv2
import time
import threading
from ultralytics import YOLO

import config
from serial_comm import SerialCommunicator
import web_stream
from mqtt_sensor import MqttSensorHandler

if config.USE_PICAMERA:
    from picamera2 import Picamera2

def main():
    print("[INFO] Memulai Sistem Robot...")

    mqtt_handler = None
    if config.ENABLE_MQTT_SENSOR:
        mqtt_handler = MqttSensorHandler()
        mqtt_handler.start()

    if config.ENABLE_FLASK_STREAM:
        web_stream.start_server()

    stm32_serial = None
    if config.ENABLE_STM32_SERIAL:
        stm32_serial = SerialCommunicator(port=config.STM32_PORT, baudrate=config.STM32_BAUDRATE)

    print("[INFO] Memuat model YOLO...")
    model = YOLO(config.MODEL_PATH)

    picam2 = None
    cap = None

    if config.USE_PICAMERA:
        print("[INFO] Menggunakan modul Picamera2 (CSI/Arducam).")
        picam2 = Picamera2()
        cam_config = picam2.create_video_configuration(main={"size": (config.CAMERA_WIDTH, config.CAMERA_HEIGHT), "format": "RGB888"})
        picam2.configure(cam_config)
        picam2.start()
        picam2.set_controls({"AfMode": 2})
    else:
        print("[INFO] Menggunakan standard USB Webcam / cv2.VideoCapture.")
        cap = cv2.VideoCapture(0)
        cap.set(cv2.CAP_PROP_FRAME_WIDTH, config.CAMERA_WIDTH)
        cap.set(cv2.CAP_PROP_FRAME_HEIGHT, config.CAMERA_HEIGHT)
        if not cap.isOpened():
            print("[ERROR] Kamera USB tidak dapat diakses")
            return

    print("[INFO] Program Utama berjalan.")
    if config.ENABLE_LOCAL_DISPLAY:
        print("Tekan 'q' pada window kamera untuk keluar.")
    else:
        print("Mode Headless aktif. Tekan 'Ctrl+C' di terminal untuk keluar.")

    try:
        while True:
            start_time = time.time()
            
            if config.USE_PICAMERA:
                try:
                    frame_rgb = picam2.capture_array()
                    frame = cv2.cvtColor(frame_rgb, cv2.COLOR_RGB2BGR)
                    success = True
                except Exception as e:
                    print(f"[ERROR] Gagal mengambil frame dari Picamera2: {e}")
                    success = False
            else:
                success, frame = cap.read()

            if not success:
                break
            
            results = model(frame, conf=config.CONFIDENCE_THRESHOLD, verbose=False)
            annotated_frame = results[0].plot()

            jumlah_korban = 0
            jumlah_dummy = 0
            xk, yk = 1, 1
            xd, yd = 1, 1

            for box in results[0].boxes:
                class_id = int(box.cls[0])
                label_name = model.names[class_id].lower()

                if label_name in ["korban", "dummy"]:
                    x_center, y_center, w, h = box.xywh[0]
                    x = int(x_center.item())
                    y = int(y_center.item())

                    if label_name == "korban":
                        jumlah_korban += 1
                        if jumlah_korban == 1:
                            xk, yk = x, y
                    elif label_name == "dummy":
                        jumlah_dummy += 1
                        if jumlah_dummy == 1:
                            xd, yd = x, y

                    cv2.circle(annotated_frame, (x, y), 5, (0, 0, 255), -1)
                    cv2.putText(annotated_frame, f"X:{x}, Y:{y}", (x + 10, y - 10), 
                                cv2.FONT_HERSHEY_SIMPLEX, 0.4, (255, 255, 255), 1, cv2.LINE_AA)

            fps = 1.0 / (time.time() - start_time) if (time.time() - start_time) > 0 else 0
            cv2.putText(annotated_frame, f"FPS: {round(fps, 1)}", (10, 30), cv2.FONT_HERSHEY_SIMPLEX, 0.7, (0, 255, 0), 2)

            if config.ENABLE_STM32_SERIAL and stm32_serial is not None:
                stm32_serial.send_coordinate(xk, yk, xd, yd)

            if config.ENABLE_FLASK_STREAM:
                with web_stream.lock:
                    web_stream.latest_frame = annotated_frame.copy()

            if config.ENABLE_LOCAL_DISPLAY:
                cv2.imshow("YOLO Engine", annotated_frame)
                if cv2.waitKey(1) & 0xFF == ord('q'):
                    break

    except KeyboardInterrupt:
        print("\n[INFO] Proses dihentikan paksa melalui terminal (Ctrl+C).")
        
    finally:
        print("[INFO] Membersihkan resource...")
        
        if config.USE_PICAMERA and picam2 is not None:
            picam2.stop()
        elif cap is not None:
            cap.release()
            
        if config.ENABLE_LOCAL_DISPLAY:
            cv2.destroyAllWindows()
            
        if config.ENABLE_STM32_SERIAL and stm32_serial is not None:
            stm32_serial.close()
            
        if config.ENABLE_MQTT_SENSOR and mqtt_handler is not None:
            mqtt_handler.stop()
            
        print("[INFO] Sistem berhasil ditutup.")

if __name__ == "__main__":
    main()