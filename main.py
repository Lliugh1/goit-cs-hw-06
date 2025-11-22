import os
import socket
import multiprocessing as mp
from http.server import BaseHTTPRequestHandler, HTTPServer
from urllib.parse import urlparse, parse_qs
from datetime import datetime
from pymongo import MongoClient

# ------------------------- Конфігурація -------------------------

# HTTP параметри
HTTP_HOST = os.environ.get("HTTP_HOST", "0.0.0.0")
HTTP_PORT = int(os.environ.get("HTTP_PORT", "3000"))

# Socket параметри
SOCKET_HOST = os.environ.get("SOCKET_HOST", "0.0.0.0")
SOCKET_PORT = int(os.environ.get("SOCKET_PORT", "5000"))


# MongoDB параметри
MONGO_URI = os.environ.get("MONGO_URI", "mongodb://mongo:27017")
MONGO_DB = os.environ.get("MONGO_DB", "messagesdb")
MONGO_COLL = os.environ.get("MONGO_COLL", "messages")

BASE_DIR = os.path.dirname(os.path.abspath(__file__))


# ------------------------- TCP Socket-сервер -------------------------
def socket_server():
    """
    Принимает TCP-соединения, считывает полные данные,
    парсит тело формы и сохраняет результат в MongoDB.
    """

    mongo = MongoClient(MONGO_URI)
    collection = mongo[MONGO_DB][MONGO_COLL]

    srv = socket.socket(socket.AF_INET, socket.SOCK_STREAM)
    srv.setsockopt(socket.SOL_SOCKET, socket.SO_REUSEADDR, 1)
    srv.bind((SOCKET_HOST, SOCKET_PORT))
    srv.listen(10)

    print(f"[tcp] Listening on {SOCKET_HOST}:{SOCKET_PORT}")

    try:
        while True:
            conn, addr = srv.accept()
            with conn:
                buffer = []
                while True:
                    chunk = conn.recv(4096)
                    if not chunk:
                        break
                    buffer.append(chunk)

                raw = b"".join(buffer)
                parsed = parse_qs(raw.decode("utf-8", errors="ignore"))

                doc = {
                    "date": datetime.now().strftime("%Y-%m-%d %H:%M:%S.%f"),
                    "username": parsed.get("username", [""])[0].strip(),
                    "message": parsed.get("message", [""])[0].strip(),
                }

                collection.insert_one(doc)
                print(f"[tcp] Saved: {doc}")

    except KeyboardInterrupt:
        print("[tcp] Server stopping...")

    finally:
        srv.close()


# ------------------------------ HTTP-сервер ------------------------------
class WebApp(BaseHTTPRequestHandler):

    # завантаження HTML/CSS/PNG
    def load_file(self, rel_path, binary=False):
        path = os.path.join(BASE_DIR, rel_path.lstrip("/"))
        if not os.path.isfile(path):
            return None, None

        if path.endswith(".html"):
            mime = "text/html; charset=utf-8"
        elif path.endswith(".css"):
            mime = "text/css; charset=utf-8"
        elif path.endswith(".png"):
            mime = "image/png"
        else:
            mime = "text/plain; charset=utf-8"

        mode = "rb" if binary or path.endswith(".png") else "r"
        with open(path, mode) as f:
            data = f.read()

        return mime, data

    # відправити 404
    def send_404(self):
        mime, data = self.load_file("error.html")
        self.send_response(404)
        self.send_header("Content-Type", mime or "text/plain")
        self.end_headers()

        if data:
            if isinstance(data, str):
                data = data.encode("utf-8")
            self.wfile.write(data)
        else:
            self.wfile.write(b"404 Not Found")

    # обробка GET
    def do_GET(self):
        route = urlparse(self.path).path

        if route in ("/", "/index.html"):
            mime, data = self.load_file("index.html")
        elif route == "/message.html":
            mime, data = self.load_file("message.html")
        elif route == "/style.css":
            mime, data = self.load_file("style.css")
        elif route == "/logo.png":
            mime, data = self.load_file("logo.png", binary=True)
        else:
            return self.send_404()

        if mime is None:
            return self.send_404()

        self.send_response(200)
        self.send_header("Content-Type", mime)
        self.end_headers()

        if isinstance(data, str):
            data = data.encode("utf-8")

        self.wfile.write(data)

    # обробка POST
    def do_POST(self):
        parsed = urlparse(self.path)

        if parsed.path != "/message":
            return self.send_404()

        length = int(self.headers.get("Content-Length", "0"))
        body = self.rfile.read(length)

        sock = socket.socket(socket.AF_INET, socket.SOCK_STREAM)
        sock.connect((
            os.environ.get("SOCKET_TARGET_HOST", "127.0.0.1"),
            int(os.environ.get("SOCKET_TARGET_PORT", SOCKET_PORT)),
        ))
        sock.sendall(body)
        sock.close()

        self.send_response(302)
        self.send_header("Location", "/?sent=1")
        self.end_headers()


# запуск HTTP-сервера
def start_http():
    srv = HTTPServer((HTTP_HOST, HTTP_PORT), WebApp)
    print(f"[http] Running on {HTTP_HOST}:{HTTP_PORT}")
    try:
        srv.serve_forever()
    except KeyboardInterrupt:
        pass
    finally:
        srv.server_close()
        print("[http] HTTP server stopped")


# ----------------------------- MAIN -----------------------------
def main():
    proc = mp.Process(target=socket_server, daemon=True)
    proc.start()

    try:
        start_http()
    finally:
        proc.terminate()
        proc.join()


if __name__ == "__main__":
    main()
