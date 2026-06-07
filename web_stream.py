from flask import Flask, Response
from flask_cors import CORS
import cv2
import threading
import config

app = Flask(__name__)
CORS(app)

latest_frame = None
lock = threading.Lock()

def generate():
    global latest_frame
    while True:
        with lock:
            if latest_frame is None:
                continue
            ret, jpeg = cv2.imencode('.jpg', latest_frame)
            
        if not ret:
            continue
            
        yield (b'--frame\r\n'
               b'Content-Type: image/jpeg\r\n\r\n' + jpeg.tobytes() + b'\r\n')

@app.route('/')
def index():
    return "<h1>Robot Vision Streaming Active</h1><p>Akses <a href='/video_feed'>/video_feed</a> untuk melihat stream.</p>"

@app.route('/video_feed')
def video_feed():
    return Response(generate(), mimetype='multipart/x-mixed-replace; boundary=frame')

def run_flask():
    app.run(host='0.0.0.0', port=5000, debug=False, use_reloader=False)

def start_server():
    server_thread = threading.Thread(target=run_flask, daemon=True)
    server_thread.start()
    print("[INFO] Web Stream Server berjalan di http://<IP_RASPBERRY>:5000")