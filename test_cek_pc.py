"""Cek cepat bagian penting cek_pc.py:  python test_cek_pc.py"""
import base64
import hashlib
import json
import os
import tempfile
import threading
import xml.etree.ElementTree as ET
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer

import cek_pc


def sensor(nama, nilai, jenis="Temperature"):
    return {"Text": nama, "Type": jenis, "Value": nilai, "RawValue": nilai, "Children": []}


def alat(nama, hid, *isi):
    return {"Text": nama, "HardwareId": hid,
            "Children": [{"Text": "Temperatures", "Children": list(isi)}]}


# bentuk data.json LibreHardwareMonitor; desimal koma = Windows bahasa Indonesia
DATA = {"Text": "Sensor", "Children": [{"Text": "PC", "Children": [
    alat("Samsung SSD 970", "/nvme/0", sensor("Temperature", "38,0 \u00b0C"),
         sensor("Warning Temperature", "85,0 \u00b0C"), sensor("Critical Temperature", "90,0 \u00b0C")),
    alat("GeForce GTX", "/gpu-nvidia/0", sensor("GPU Core", "51.5 \u00b0C")),
    alat("Intel Core i5", "/intelcpu/0", sensor("CPU Package", "62,4 \u00b0C"),
         sensor("CPU Core #1 Distance to TjMax", "40,0 \u00b0C"),
         sensor("CPU Total", "12,0 %", "Load")),
    alat("Nuvoton", "/lpc/nct", sensor("Temperature #3", "127,0 \u00b0C"),
         sensor("Temperature #4", " \u00b0C")),
]}]}
HARAPAN = [{"label": "CPU Package", "value": 62.4},
           {"label": "GPU Core", "value": 51.5},
           {"label": "Samsung SSD 970", "value": 38.0}]


def sha(teks):
    return hashlib.sha256(teks.encode("utf-8")).hexdigest()


class LHMPalsu(BaseHTTPRequestHandler):
    """Meniru cek kata sandi LHM 0.9.6: dibandingkan SHA256(isi config)."""
    hash_sandi = ""

    def do_GET(self):
        auth = self.headers.get("Authorization", "")
        _, _, sandi = base64.b64decode(auth[6:]).decode("utf-8").partition(":")
        ok = sha(sandi) == self.hash_sandi
        self.send_response(200 if ok else 401)
        self.end_headers()
        self.wfile.write(json.dumps(DATA).encode("utf-8") if ok else b"401")

    def log_message(self, *args):
        pass


def isi_config():
    return {e.get("key"): e.get("value") for e in ET.parse(cek_pc.LHM_CONFIG).getroot().iter("add")}


def tes_v1_2():
    # ---- pembandingan versi ----
    assert cek_pc.versi_tuple("1.10") > cek_pc.versi_tuple("1.9"), "1.10 harus > 1.9"
    assert cek_pc.versi_tuple("1.2") == cek_pc.versi_tuple("1.2")
    assert cek_pc.versi_tuple("0.9") < cek_pc.versi_tuple("1.0")

    # ---- pembacaan config_telegram.txt ----
    with tempfile.TemporaryDirectory() as tmp:
        berkas = os.path.join(tmp, "config_telegram.txt")
        with open(berkas, "w", encoding="utf-8") as f:
            f.write("# komentar\n\nTOKEN = abc123 \nchat_id=194\nlain=x\n")
        cek_pc.TELEGRAM_FILE = berkas
        cfg = cek_pc.baca_config_telegram()
        assert cfg.get("token") == "abc123", cfg
        assert cfg.get("chat_id") == "194", cfg
        # config hilang -> dibuatkan contoh kosong
        cek_pc.TELEGRAM_FILE = os.path.join(tmp, "baru.txt")
        assert cek_pc.baca_config_telegram() == {}
        assert os.path.isfile(cek_pc.TELEGRAM_FILE)
        with open(cek_pc.TELEGRAM_FILE, encoding="utf-8") as f:
            assert "token=" in f.read()
        cek_pc.TELEGRAM_FILE = os.path.join(
            os.path.dirname(os.path.abspath(cek_pc.__file__)), "config_telegram.txt")

    # ---- susunan pesan alamat ----
    port_lama, tun_lama = cek_pc.PORT, cek_pc.TUNNEL_URL
    cek_pc.PORT = 8000
    cek_pc.TUNNEL_URL = "https://coba-cek.trycloudflare.com"
    teks = cek_pc.pesan_alamat("192.168.1.5")
    assert "192.168.1.5" in teks, teks
    assert "http://192.168.1.5:8000" in teks, teks
    assert "coba-cek.trycloudflare.com" in teks, teks
    teks2 = cek_pc.pesan_alamat("127.0.0.1")
    assert "Satu Wi-Fi" not in teks2, teks2
    # pesan saat mulai memuat versi
    st = {"hostname": "PC-KU", "os": "Windows 11"}
    cek_pc.TUNNEL_URL = None
    pm = cek_pc.pesan_mulai(st, "192.168.1.5")
    assert cek_pc.__version__ in pm and "PC-KU" in pm and "belum tersedia" in pm, pm
    cek_pc.PORT, cek_pc.TUNNEL_URL = port_lama, tun_lama

    # ---- alamat repo pembaruan ----
    for u in cek_pc.url_file("version.txt"):
        assert u.endswith("/version.txt") and ("raw.githubusercontent.com" in u
                                               or "jsdelivr" in u), u

    print("Cek fitur v1.2 (Telegram + pembaruan) lulus.")


def main():
    assert cek_pc.suhu_dari_lhm(DATA) == HARAPAN, cek_pc.suhu_dari_lhm(DATA)

    with tempfile.TemporaryDirectory() as tmp:
        cek_pc.LHM_CONFIG = os.path.join(tmp, "LibreHardwareMonitor.config")
        cek_pc.ADDR_FILE = os.path.join(tmp, "alamat_ip.txt")
        cek_pc.QR_FILE = os.path.join(tmp, "qr.png")

        server = ThreadingHTTPServer(("127.0.0.1", 0), LHMPalsu)
        threading.Thread(target=server.serve_forever, daemon=True).start()
        cek_pc.LHM_PORT = server.server_address[1]

        cek_pc.atur_lhm()
        assert isi_config()["runWebServerMenuItem"] == "true"
        tersimpan = isi_config()["authenticationPassword"]
        assert len(tersimpan) == 32
        cek_pc.atur_lhm()           # dijalankan ulang: sandi tidak boleh berganti
        assert isi_config()["authenticationPassword"] == tersimpan
        LHMPalsu.hash_sandi = sha(tersimpan)
        assert cek_pc.baca_suhu_lhm() == HARAPAN

        # LHM ditutup (menyimpan hash) lalu dibuka lagi: harus tetap terbaca
        pohon = ET.parse(cek_pc.LHM_CONFIG)
        for e in pohon.getroot().iter("add"):
            if e.get("key") == "authenticationPassword":
                e.set("value", sha(tersimpan))
        pohon.write(cek_pc.LHM_CONFIG)
        LHMPalsu.hash_sandi = sha(sha(tersimpan))
        assert cek_pc.baca_suhu_lhm() == HARAPAN

        server.shutdown()
        server.server_close()
        assert cek_pc.baca_suhu_lhm() == []

        # alamat_ip.txt ikut berubah saat IP berubah
        monitor = cek_pc.Monitor()
        for ip in ("192.168.1.5", "192.168.1.77", "127.0.0.1"):
            cek_pc.local_ip = lambda ip=ip: ip
            monitor.update_address()
            with open(cek_pc.ADDR_FILE, encoding="utf-8") as f:
                teks = f.read()
            assert (ip if ip != "127.0.0.1" else "tidak terhubung") in teks, teks
            assert monitor.ip == ip

    tes_v1_2()
    print("Semua cek lulus.")


if __name__ == "__main__":
    main()
