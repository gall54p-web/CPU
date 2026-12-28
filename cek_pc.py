#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
CEK KONDISI PC - pantau PC Anda dari iPhone / HP
=================================================
Menampilkan CPU, RAM, disk, suhu, jaringan, aplikasi paling berat,
dan grafik 60 menit terakhir pada halaman web yang bisa dibuka
lewat Safari iPhone, dari Wi-Fi lokal maupun dari mana saja
lewat internet (tunnel Cloudflare).

CARA PAKAI
----------
  Mode internet (dari mana saja) : python cek_pc.py --internet
  Mode lokal    (Wi-Fi sama)     : python cek_pc.py
  Ganti port                     : python cek_pc.py --port 8080
  Dengan PIN (opsional)          : python cek_pc.py --internet --pin 123456
  Jalan di latar belakang        : python cek_pc.py --background --internet
  Hentikan yang di latar belakang: python cek_pc.py --stop
  Pasang sensor suhu (Windows)   : python cek_pc.py --setup-suhu
  Periksa pembaruan dari GitHub  : python cek_pc.py --update
  Tes kirim pesan Telegram       : python cek_pc.py --telegram-test

BARU DI VERSI 1.2
-----------------
  - Alamat PC (IP lokal + alamat internet) otomatis dikirim ke bot
    Telegram setiap program dinyalakan dan setiap kali alamatnya
    berubah. Pengaturannya ada di file config_telegram.txt.
  - Pembaruan otomatis: program mengecek repo GitHub
    (gall54p-web/CPU) saat dinyalakan dan setiap 6 jam; bila ada
    versi baru, ia mengunduh, memasang sendiri, lalu menjalankan
    ulang dirinya.

Kebutuhan : Python 3.7+ dan modul psutil  (python -m pip install psutil)
            Modul qrcode opsional, untuk kode QR di terminal.
"""

import argparse
import base64
import hashlib
import json
import os
import platform
import re
import secrets
import shutil
import socket
import subprocess
import sys
import threading
import time
import urllib.request
import xml.etree.ElementTree as ET
import zipfile
from collections import deque
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from urllib.parse import parse_qs, urlencode

try:
    import psutil
except ImportError:
    print("Modul 'psutil' belum terpasang.")
    print("Jalankan perintah berikut, lalu coba lagi:")
    print("    python -m pip install psutil")
    sys.exit(1)

__version__ = "1.2"
IS_WINDOWS = platform.system() == "Windows"
BASE_DIR = os.path.dirname(os.path.abspath(__file__))
TUNNEL_URL_RE = re.compile(r"https://[a-zA-Z0-9-]+\.trycloudflare\.com")

SAMPLE_INTERVAL = 2.0      # detik - pembaruan statistik
HISTORY_INTERVAL = 5.0      # detik - satu titik grafik
HISTORY_SECONDS = 3600.0    # rentang grafik: 60 menit
DISK_INTERVAL = 5.0
TEMP_INTERVAL = 30.0
COOKIE_OK = "cekpc_ok"

ADDR_FILE = os.path.join(BASE_DIR, "alamat_ip.txt")
QR_FILE = os.path.join(BASE_DIR, "qr_cek_pc.png")
LOG_FILE = os.path.join(BASE_DIR, "cek_pc.log")

# Notifikasi Telegram: pengaturan di config_telegram.txt
TELEGRAM_FILE = os.path.join(BASE_DIR, "config_telegram.txt")
TELEGRAM_API = "https://api.telegram.org/bot%s/%s"

# Pembaruan otomatis dari GitHub (repo tempat versi terbaru disimpan)
REPO_OWNER = "gall54p-web"
REPO_NAME = "CPU"
REPO_BRANCH = "main"
UPDATE_INTERVAL = 6 * 3600.0      # cek pembaruan tiap 6 jam
UPDATE_DELAY = 20.0               # jeda sebelum cek pertama setelah mulai
ARGS_FILE = os.path.join(BASE_DIR, ".cekpc_argumen.json")

# LibreHardwareMonitor: program gratis sumber data suhu di Windows.
LHM_DIR = os.path.join(BASE_DIR, "LibreHardwareMonitor")
LHM_EXE = os.path.join(LHM_DIR, "LibreHardwareMonitor.exe")
LHM_CONFIG = os.path.join(LHM_DIR, "LibreHardwareMonitor.config")
LHM_PORT = 8085
LHM_URL = ("https://github.com/LibreHardwareMonitor/LibreHardwareMonitor"
           "/releases/download/v0.9.6/LibreHardwareMonitor.zip")
LHM_SHA256 = "086d9f1b5a99e643edc2cfaaac16051685b551e4c5ac0b32a57c58c0e529c001"

PORT = 8000
TUNNEL_URL = None
PIN = None
MONITOR = None
TUNNEL_PROC = None
LATAR = False        # True bila ini instance server yang berjalan di latar belakang

# Keadaan notifikasi Telegram (diisi saat program mulai)
TG = {"token": "", "chat": "", "on": False, "siap": False,
      "last_key": None, "last_time": 0.0, "err_time": 0.0}


def log(msg):
    print(msg, flush=True)


def local_ip():
    """Cari IP lokal PC (tanpa benar-benar mengirim paket)."""
    try:
        s = socket.socket(socket.AF_INET, socket.SOCK_DGRAM)
        s.connect(("8.8.8.8", 80))
        ip = s.getsockname()[0]
        s.close()
        return ip
    except Exception:
        return "127.0.0.1"


def write_address_file(ip):
    """Tulis alamat terbaru ke alamat_ip.txt di folder program."""
    baris = [
        "Diperbarui    : " + time.strftime("%Y-%m-%d %H:%M:%S"),
        "IP Lokal      : " + (ip if ip != "127.0.0.1" else "tidak terhubung ke jaringan"),
        "Satu Wi-Fi    : " + ("http://%s:%d" % (ip, PORT) if ip != "127.0.0.1" else "-"),
        "Dari internet : " + (TUNNEL_URL or "belum tersedia / tidak aktif"),
    ]
    with open(ADDR_FILE, "w", encoding="utf-8") as f:
        f.write("\n".join(baris) + "\n")


def save_qr(url):
    try:
        import qrcode
        qrcode.make(url).save(QR_FILE)
    except Exception:
        pass    # modul qrcode opsional


def ps_run(cmd, timeout=4.0):
    """Jalankan PowerShell, kembalikan stdout atau None (khusus Windows)."""
    if not IS_WINDOWS:
        return None
    try:
        r = subprocess.run(
            ["powershell", "-NoProfile", "-NonInteractive",
             "-ExecutionPolicy", "Bypass", "-Command", cmd],
            capture_output=True, text=True, timeout=timeout)
        if r.returncode == 0 and r.stdout and r.stdout.strip():
            return r.stdout.strip()
    except Exception:
        pass
    return None


def ps_json(cmd, timeout=4.0):
    """Jalankan PowerShell dengan keluaran JSON, kembalikan list/None."""
    out = ps_run(cmd + " | ConvertTo-Json -Compress", timeout)
    if not out:
        return None
    try:
        data = json.loads(out)
    except Exception:
        return None
    if isinstance(data, dict):
        data = [data]
    return data or None


# ==================================================================
#  TELEGRAM - kirim alamat PC ke bot Telegram Anda
# ==================================================================

TEMPLATE_TELEGRAM = """\
# CekPC - pengaturan notifikasi Telegram
# --------------------------------------
# token   : token bot Anda dari @BotFather
# chat_id : angka ID Anda (cara mencarinya ada di PANDUAN.txt)
# Isi keduanya lalu simpan file ini. Program mengirim alamat PC
# ke Telegram setiap dinyalakan dan setiap alamat berubah.
token=
chat_id=
"""


def baca_config_telegram():
    """Baca config_telegram.txt; buatkan contoh bila belum ada."""
    if not os.path.isfile(TELEGRAM_FILE):
        try:
            with open(TELEGRAM_FILE, "w", encoding="utf-8") as f:
                f.write(TEMPLATE_TELEGRAM)
        except OSError:
            pass
        return {}
    hasil = {}
    try:
        with open(TELEGRAM_FILE, encoding="utf-8") as f:
            for line in f:
                line = line.strip()
                if not line or line.startswith("#") or "=" not in line:
                    continue
                kunci, _, nilai = line.partition("=")
                hasil[kunci.strip().lower()] = nilai.strip()
    except OSError:
        return {}
    return hasil


def gabung_telegram(args=None):
    """Pengaturan Telegram: argumen baris perintah menimpa config file."""
    cfg = baca_config_telegram()
    token = (getattr(args, "telegram_token", None) or "").strip() or cfg.get("token", "")
    chat = (getattr(args, "telegram_chat_id", None) or "").strip() or cfg.get("chat_id", "")
    return token, chat


def kirim_telegram(teks):
    """Kirim pesan ke chat Telegram yang terdaftar. True bila berhasil."""
    if not TG["on"]:
        return False
    data = urlencode({"chat_id": TG["chat"], "text": teks[:4000]}).encode("utf-8")
    req = urllib.request.Request(TELEGRAM_API % (TG["token"], "sendMessage"), data=data)
    try:
        buka = urllib.request.build_opener(urllib.request.ProxyHandler({})).open
        with buka(req, timeout=15) as r:
            return bool(json.loads(r.read().decode("utf-8")).get("ok"))
    except Exception as e:
        if time.time() - TG["err_time"] > 300:   # catat error paling sering tiap 5 menit
            TG["err_time"] = time.time()
            log("[!] Gagal mengirim ke Telegram: %s" % e)
        return False


def pesan_alamat(ip):
    """Susun pesan alamat PC untuk Telegram."""
    baris = ["[CekPC] " + (platform.node() or "PC")]
    baris.append("IP lokal      : " + ip)
    if ip != "127.0.0.1":
        baris.append("Satu Wi-Fi    : http://%s:%d" % (ip, PORT))
    baris.append("Dari internet : " + (TUNNEL_URL or "belum tersedia"))
    return "\n".join(baris)


def pesan_mulai(st, ip):
    """Pesan pertama yang dikirim saat program dinyalakan."""
    baris = ["[CekPC] v%s aktif" % __version__]
    if st.get("hostname"):
        baris.append("PC            : %s" % st["hostname"])
    if st.get("os"):
        baris.append("Sistem        : %s" % st["os"])
    baris.append("IP lokal      : " + ip)
    if ip != "127.0.0.1":
        baris.append("Satu Wi-Fi    : http://%s:%d" % (ip, PORT))
    baris.append("Dari internet : " + (TUNNEL_URL or "belum tersedia"))
    return "\n".join(baris)


def telegram_alamat(ip):
    """Kirim alamat ke Telegram bila berubah (maks. satu percobaan tiap 30 detik)."""
    if not (TG["on"] and TG["siap"]):
        return
    kunci = (ip, TUNNEL_URL)
    if kunci == TG["last_key"] or time.time() - TG["last_time"] < 30:
        return
    if kirim_telegram(pesan_alamat(ip)):
        TG["last_key"] = kunci      # terkirim: alamat ini tidak perlu dikirim lagi
    TG["last_time"] = time.time()


def telegram_test():
    """Kirim pesan percobaan; untuk memeriksa token dan chat_id."""
    if not TG["on"]:
        log("[X] Token / chat_id Telegram belum terisi.")
        log("    Isi file berikut ini: " + TELEGRAM_FILE)
        log("    Cara lengkap ada di PANDUAN.txt, bagian TELEGRAM.")
        return 1
    log("[i] Mengirim pesan percobaan ke chat %s ..." % TG["chat"])
    if kirim_telegram("[CekPC] Percobaan kirim berhasil.\n"
                      "Program siap mengirim alamat PC ke sini."):
        log("[ok] Terkirim. Cek aplikasi Telegram Anda.")
        return 0
    log("[X] Gagal terkirim. Periksa token, chat_id, dan koneksi internet,")
    log("    lalu jalankan lagi:  python cek_pc.py --telegram-test")
    return 1


def telegram_dengar(token):
    """Tunggu pesan masuk ke bot lalu tampilkan chat_id pengirimnya."""
    log("[i] Sekarang kirim pesan apa saja ke bot Anda dari Telegram,")
    log("    misal tulis: halo")
    log("    (tekan Ctrl+C untuk berhenti)")
    offset = 0
    buka = urllib.request.build_opener(urllib.request.ProxyHandler({})).open
    while True:
        try:
            data = urlencode({"offset": offset, "timeout": 25}).encode("utf-8")
            req = urllib.request.Request(TELEGRAM_API % (token, "getUpdates"), data=data)
            with buka(req, timeout=35) as r:
                hasil = json.loads(r.read().decode("utf-8"))
            for u in hasil.get("result") or []:
                offset = max(offset, u["update_id"] + 1)
                m = u.get("message") or u.get("channel_post") or {}
                chat = m.get("chat") or {}
                if chat.get("id"):
                    log("")
                    log("[ok] Pesan diterima dari %s" % (
                        chat.get("first_name") or chat.get("title")
                        or chat.get("username") or "-"))
                    log("    chat_id Anda : %s" % chat["id"])
                    log("    Tulis angka itu pada baris chat_id di config_telegram.txt")
                    return 0
        except KeyboardInterrupt:
            log("")
            log("[i] Dihentikan.")
            return 0
        except Exception as e:
            log("[!] %s (mencoba lagi)" % e)
            time.sleep(5)


# ==================================================================
#  PEMBARUAN OTOMATIS DARI GITHUB
# ==================================================================

def url_file(nama):
    """Alamat file di repo; dua sumber agar tetap jalan bila salah satu terblokir."""
    return [
        "https://raw.githubusercontent.com/%s/%s/%s/%s"
        % (REPO_OWNER, REPO_NAME, REPO_BRANCH, nama),
        "https://cdn.jsdelivr.net/gh/%s/%s@%s/%s"
        % (REPO_OWNER, REPO_NAME, REPO_BRANCH, nama),
    ]


def ambil_teks(url, timeout=15.0):
    req = urllib.request.Request(url, headers={"User-Agent": "CekPC/" + __version__})
    buka = urllib.request.build_opener(urllib.request.ProxyHandler({})).open
    with buka(req, timeout=timeout) as r:
        return r.read().decode("utf-8")


def ambil_dari_repo(nama, timeout=15.0):
    for url in url_file(nama):
        try:
            return ambil_teks(url, timeout)
        except Exception:
            continue
    return None


def versi_tuple(v):
    """Ubah '1.10' menjadi (1,10) supaya pembandingan versi benar."""
    try:
        angka = re.findall(r"\d+", str(v))
        return tuple(int(x) for x in angka[:3])
    except Exception:
        return (0,)


def cek_versi_baru():
    """Baca version.txt di repo; kembalikan nomor versi baru (teks) atau None."""
    isi = ambil_dari_repo("version.txt")
    if not isi:
        return None
    v = isi.strip()
    return v if versi_tuple(v) > versi_tuple(__version__) else None


def terapkan_pembaruan(v_baru):
    """Unduh cek_pc.py terbaru dari repo lalu ganti file ini. True bila berhasil."""
    kode = ambil_dari_repo("cek_pc.py", timeout=60.0)
    if not kode:
        log("[X] Gagal mengunduh cek_pc.py dari GitHub.")
        return False
    try:
        compile(kode, "cek_pc.py", "exec")       # pastikan file tidak rusak
    except SyntaxError as e:
        log("[X] File di repo tidak valid (%s). Pembaruan dibatalkan." % e)
        return False
    m = re.search(r'^__version__\s*=\s*["\']([^"\']+)', kode, re.M)
    if not m or versi_tuple(m.group(1)) <= versi_tuple(__version__):
        log("[X] File di repo bukan versi lebih baru. Pembaruan dibatalkan.")
        return False
    skrip = os.path.abspath(__file__)
    try:
        shutil.copy2(skrip, skrip + ".lama")      # cadangan versi lama
    except OSError:
        pass
    sementara = skrip + ".baru"
    try:
        with open(sementara, "w", encoding="utf-8", newline="") as f:
            f.write(kode)
        os.replace(sementara, skrip)
    except OSError as e:
        log("[X] Gagal menulis file baru: %s" % e)
        return False
    log("[ok] cek_pc.py diperbarui: v%s -> v%s (cadangan: cek_pc.py.lama)"
        % (__version__, v_baru))
    return True


def mulai_ulang_otomatis():
    """Jalankan instance baru (file sudah diperbarui), lalu matikan yang ini."""
    global TUNNEL_PROC
    log("[i] Menjalankan ulang program dengan versi baru...")
    try:
        if TUNNEL_PROC:
            TUNNEL_PROC.kill()         # instance baru membuat tunnel sendiri
    except Exception:
        pass
    argumen = [a for a in sys.argv[1:] if a != "--menunggu-restart"]
    cmd = [sys.executable, os.path.abspath(__file__)] + argumen + ["--menunggu-restart"]
    opsi = ({"creationflags": subprocess.CREATE_NO_WINDOW} if IS_WINDOWS
            else {"start_new_session": True})
    try:
        with open(LOG_FILE, "a", encoding="utf-8") as f:
            subprocess.Popen(cmd, cwd=BASE_DIR, stdin=subprocess.DEVNULL,
                             stdout=f, stderr=subprocess.STDOUT, **opsi)
    except OSError as e:
        log("[!] Gagal menjalankan ulang: %s" % e)
        log("    Jalankan MULAI_CEK_PC.bat untuk memakai versi baru.")
        return
    os._exit(0)


def simpan_args():
    """Ingat argumen awal agar instance latar belakang bisa dinyalakan ulang."""
    try:
        with open(ARGS_FILE, "w", encoding="utf-8") as f:
            json.dump([a for a in sys.argv[1:] if a != "--menunggu-restart"], f)
    except OSError:
        pass


def baca_args_tersimpan():
    try:
        with open(ARGS_FILE, encoding="utf-8") as f:
            d = json.load(f)
        return d if isinstance(d, list) else None
    except (OSError, ValueError):
        return None


def nyalakan_latar_belakang(argumen):
    """Nyalakan instance server tanpa jendela dengan argumen yang diberikan."""
    cmd = [sys.executable, os.path.abspath(__file__)] + list(argumen) + ["--menunggu-restart"]
    opsi = ({"creationflags": subprocess.CREATE_NO_WINDOW} if IS_WINDOWS
            else {"start_new_session": True})
    with open(LOG_FILE, "a", encoding="utf-8") as f:
        subprocess.Popen(cmd, cwd=BASE_DIR, stdin=subprocess.DEVNULL,
                         stdout=f, stderr=subprocess.STDOUT, **opsi)


_sudah_dipasang = None


def update_loop():
    """Cek pembaruan secara berkala; pasang dan jalankan ulang bila ada."""
    global _sudah_dipasang
    time.sleep(UPDATE_DELAY)
    while True:
        try:
            v = cek_versi_baru()
            if v and v != _sudah_dipasang:
                log("[i] Versi baru di GitHub: v%s. Memasang..." % v)
                kirim_telegram("[CekPC] Memasang pembaruan v%s dari GitHub..." % v)
                if terapkan_pembaruan(v):
                    _sudah_dipasang = v
                    if LATAR:
                        mulai_ulang_otomatis()
                        return
                    log("[i] Versi baru sudah terpasang. Jalankan ulang program")
                    log("    (atau MULAI_CEK_PC.bat) untuk memakainya.")
        except Exception as e:
            log("[!] Pemeriksaan pembaruan gagal: %s" % e)
        time.sleep(UPDATE_INTERVAL)


def jalankan_update_manual():
    """python cek_pc.py --update : periksa dan pasang pembaruan sekarang."""
    log("[i] Memeriksa pembaruan dari github.com/%s/%s ..." % (REPO_OWNER, REPO_NAME))
    v = cek_versi_baru()
    if not v:
        log("[ok] Program sudah versi terbaru (v%s)." % __version__)
        return 0
    log("[i] Versi baru ditemukan: v%s" % v)
    if not terapkan_pembaruan(v):
        return 1
    if cari_instance():
        log("[i] Menyalakan ulang program yang berjalan di latar belakang...")
        stop_background()
        argumen = baca_args_tersimpan()
        if argumen:
            nyalakan_latar_belakang(argumen)
            log("[ok] Selesai. Versi baru sudah berjalan.")
        else:
            log("[i] Jalankan MULAI_CEK_PC.bat untuk memakai versi baru.")
    else:
        log("[i] Jalankan MULAI_CEK_PC.bat untuk memakai versi baru.")
    return 0


# ==================================================================
#  SUHU - LibreHardwareMonitor (web server lokal)
# ==================================================================

def suhu_dari_lhm(data):
    """Ambil sensor suhu dari isi data.json milik LibreHardwareMonitor."""
    hasil = []

    def telusuri(node, hw, urutan):
        if "HardwareId" in node:
            hw = node.get("Text") or ""
            hid = node["HardwareId"]
            urutan = 0 if "cpu" in hid else (1 if "gpu" in hid else 2)
        nama = node.get("Text") or "Suhu"
        # batas/ambang suhu bukan suhu yang sedang terukur
        bukan_suhu = ("Limit", "Resolution", "Warning", "Critical", "Distance")
        if node.get("Type") == "Temperature" and not any(k in nama for k in bukan_suhu):
            # RawValue selalu Celsius; desimalnya bisa koma (Windows bahasa Indonesia)
            m = re.search(r"-?\d+(?:[.,]\d+)?", node.get("RawValue") or node.get("Value") or "")
            v = float(m.group(0).replace(",", ".")) if m else 0.0
            if 0 < v < 125:     # sensor yang tidak tersambung melapor 0 / 127 / minus
                if nama.startswith(("Temperature", "Composite")):   # nama terlalu umum
                    nama = "%s %s" % (hw[:20], nama.replace("Temperature", "").strip())
                hasil.append((urutan, {"label": nama.strip()[:24], "value": round(v, 1)}))
        for anak in node.get("Children") or []:
            telusuri(anak, hw, urutan)

    telusuri(data, "", 2)
    hasil.sort(key=lambda x: x[0])      # CPU dulu, lalu GPU, lalu lainnya
    return [item for _, item in hasil]


def baca_suhu_lhm():
    """Baca suhu dari LibreHardwareMonitor di PC ini; [] jika tidak aktif."""
    try:
        atur = {e.get("key"): e.get("value") for e in ET.parse(LHM_CONFIG).getroot().iter("add")}
    except (OSError, ET.ParseError):
        atur = {}
    req = urllib.request.Request(
        "http://127.0.0.1:%s/data.json" % atur.get("listenerPort", LHM_PORT))
    if atur.get("authenticationEnabled") == "true":
        # LHM 0.9.6 meng-hash ulang isi config saat dimuat, jadi "sandi"-nya
        # adalah persis nilai yang sedang tersimpan di file config.
        kunci = "%s:%s" % (atur.get("authenticationUserName", ""),
                           atur.get("authenticationPassword", ""))
        req.add_header("Authorization",
                       "Basic " + base64.b64encode(kunci.encode("utf-8")).decode("ascii"))
    try:
        buka = urllib.request.build_opener(urllib.request.ProxyHandler({})).open
        with buka(req, timeout=3) as r:
            return suhu_dari_lhm(json.loads(r.read().decode("utf-8-sig")))
    except (OSError, ValueError):
        return []


def atur_lhm():
    """Nyalakan web server LHM (berkata sandi) dan mulai diam di system tray."""
    try:
        akar = ET.parse(LHM_CONFIG).getroot()
    except (OSError, ET.ParseError):
        akar = ET.Element("configuration")
    bagian = akar.find("appSettings")
    if bagian is None:
        bagian = ET.SubElement(akar, "appSettings")
    ada = {e.get("key"): e for e in bagian.findall("add")}
    lama = {kunci: e.get("value") for kunci, e in ada.items()}
    sandi = lama.get("authenticationPassword") if lama.get("authenticationUserName") == "cekpc" else ""
    for kunci, nilai in (
            ("runWebServerMenuItem", "true"),
            ("listenerPort", str(LHM_PORT)),
            ("authenticationEnabled", "true"),
            ("authenticationUserName", "cekpc"),
            ("authenticationPassword", sandi or secrets.token_hex(16)),
            ("startMinMenuItem", "true"),
            ("minTrayMenuItem", "true"),
            ("minCloseMenuItem", "true")):
        if kunci not in ada:
            ada[kunci] = ET.SubElement(bagian, "add", key=kunci)
        ada[kunci].set("value", nilai)
    ET.ElementTree(akar).write(LHM_CONFIG, encoding="utf-8", xml_declaration=True)


def unduh_lhm():
    log("[i] Mengunduh LibreHardwareMonitor (gratis, sekali saja)...")
    arsip = LHM_DIR + ".zip"
    try:
        urllib.request.urlretrieve(LHM_URL, arsip)
        with open(arsip, "rb") as f:
            # file ini nanti dijalankan sebagai administrator: pastikan asli
            if hashlib.sha256(f.read()).hexdigest() != LHM_SHA256:
                raise ValueError("sidik jari (SHA-256) file tidak cocok")
        with zipfile.ZipFile(arsip) as z:
            z.extractall(LHM_DIR)
        return True
    except Exception as e:
        log("[X] Gagal menyiapkan sensor suhu: %s" % e)
        return False
    finally:
        if os.path.isfile(arsip):
            os.remove(arsip)


def lhm_berjalan():
    for p in psutil.process_iter():
        try:
            if p.name().lower() == "librehardwaremonitor.exe":
                return True
        except (psutil.Error, OSError):
            continue
    return False


def setup_suhu():
    """Pasang (sekali) dan jalankan LibreHardwareMonitor."""
    if not IS_WINDOWS:
        log("[i] Langkah ini hanya untuk Windows.")
        return
    if lhm_berjalan():
        log("[i] LibreHardwareMonitor sudah berjalan.")
        return
    if not os.path.isfile(LHM_EXE) and not unduh_lhm():
        return
    atur_lhm()
    log("[i] Klik YES pada jendela izin Windows.")
    log("    Jika ditanya memasang PawnIO, klik OK (driver gratis pembaca suhu CPU).")
    try:
        os.startfile(LHM_EXE)       # Windows akan meminta izin administrator
    except OSError as e:
        log("[!] Sensor suhu tidak dijalankan: %s" % e)


# ==================================================================
#  MONITOR - thread pengumpul data PC
# ==================================================================

class Monitor(threading.Thread):

    def __init__(self):
        super().__init__(daemon=True)
        self.lock = threading.Lock()
        self.state = {}
        self.hostname = platform.node() or "PC"
        self.os_name = "%s %s (%s)" % (platform.system(), platform.release(), platform.machine())
        self.cpu_name = ""
        self.ip = local_ip()
        self._addr_key = None
        self.hist_t = deque(maxlen=int(HISTORY_SECONDS / HISTORY_INTERVAL) + 2)
        self.hist_cpu = deque(maxlen=len(self.hist_t))
        self.hist_ram = deque(maxlen=len(self.hist_t))
        self._last_disk = 0.0
        self._last_hist = 0.0
        self._net_prev = psutil.net_io_counters()
        self._net_t = time.time()
        self._disks = []
        self._temps = []
        self._temps_note = ""
        self.detect_hardware()
        # priming cpu_percent agar nilai pertama tidak 0
        try:
            psutil.cpu_percent(interval=None)
        except Exception:
            pass
        try:
            psutil.cpu_percent(interval=None, percpu=True)
        except Exception:
            pass

    # ---------------------------------------------------------- info awal
    def detect_hardware(self):
        name = None
        if IS_WINDOWS:
            out = ps_run("(Get-CimInstance Win32_Processor | Select-Object -First 1).Name", 4.0)
            if out and ("GHz" in out or "CPU" in out):
                name = " ".join(out.split())
        if not name:
            try:
                with open("/proc/cpuinfo", encoding="utf-8", errors="ignore") as f:
                    for line in f:
                        if line.startswith("model name"):
                            name = line.split(":", 1)[1].strip()
                            break
            except Exception:
                pass
        if not name:
            p = platform.processor()
            if p:
                name = p
        self.cpu_name = (name or "").strip()[:52]

    # ---------------------------------------------------------- suhu
    def read_temperatures(self):
        hasil = []
        fn = getattr(psutil, "sensors_temperatures", None)
        if fn:
            try:
                groups = fn() or {}
                for grp, entries in groups.items():
                    for e in entries:
                        if e.current is not None:
                            hasil.append({"label": e.label or grp, "value": round(e.current, 1)})
            except Exception:
                pass
        if hasil:
            self._temps_note = ""
            return hasil
        if not IS_WINDOWS:
            self._temps_note = "Sensor suhu tidak terdeteksi pada sistem ini."
            return []
        # 0) LibreHardwareMonitor versi baru: hanya lewat web server lokalnya
        hasil = baca_suhu_lhm()
        if hasil:
            self._temps_note = ""
            return hasil
        # 1) LibreHardwareMonitor lama / OpenHardwareMonitor jika sedang berjalan
        for ns in ("root/LibreHardwareMonitor", "root/OpenHardwareMonitor"):
            data = ps_json(
                "Get-CimInstance -Namespace %s -ClassName Sensor -Filter \"SensorType='Temperature'\"" % ns, 3.0)
            if data:
                for d in data:
                    try:
                        v = float(d.get("Value"))
                    except Exception:
                        continue
                    if -20 < v < 150:
                        nm = str(d.get("Name") or "Suhu").split("/")[-1]
                        hasil.append({"label": nm[:24], "value": round(v, 1)})
            if hasil:
                self._temps_note = ""
                return hasil
        # 2) Thermal zone ACPI (butuh hak admin, tidak selalu tersedia)
        data = ps_json("Get-CimInstance -Namespace root/WMI -ClassName MSAcpi_ThermalZoneTemperature", 3.0)
        if data:
            for d in data:
                try:
                    v = float(d.get("CurrentTemperature"))
                except Exception:
                    continue
                c = v / 10.0 - 273.15
                if 0 < c < 120:
                    nm = str(d.get("InstanceName") or "ThermalZone").split("\\")[-1]
                    hasil.append({"label": nm[:24], "value": round(c, 1)})
        self._temps_note = ("Sensor suhu belum terbaca. Jalankan MULAI_CEK_PC.bat di PC, "
                            "klik Yes pada izin Windows, dan OK jika diminta memasang PawnIO."
                            ) if not hasil else ""
        return hasil

    def temp_loop(self):
        while True:
            try:
                self._temps = self.read_temperatures()
            except Exception:
                pass
            time.sleep(TEMP_INTERVAL)

    # ---------------------------------------------------------- disk
    def read_disks(self):
        out = []
        seen = set()
        try:
            parts = psutil.disk_partitions(all=False)
            if not parts:
                parts = psutil.disk_partitions(all=True)
        except Exception:
            return out
        for part in parts:
            if "cdrom" in part.opts or not (part.device or part.mountpoint):
                continue
            if part.mountpoint in seen:
                continue
            try:
                u = psutil.disk_usage(part.mountpoint)
            except Exception:
                continue
            if u.total <= 0:
                continue
            seen.add(part.mountpoint)
            label = part.device.rstrip("\\/") if IS_WINDOWS else (part.mountpoint or part.device)
            out.append({"device": label, "total": u.total, "used": u.used,
                        "percent": u.percent})
        return out

    # ---------------------------------------------------------- proses
    def read_processes(self):
        rows = []
        try:
            it = psutil.process_iter(["pid", "name"])
        except Exception:
            return rows
        for p in it:
            try:
                if p.pid == 0:
                    continue
                cpu = p.cpu_percent(interval=None)   # 0.0 pada pemanggilan pertama
                mem = p.memory_info().rss
                rows.append(((p.info.get("name") or "?"), cpu, mem))
            except (psutil.NoSuchProcess, psutil.AccessDenied, psutil.ZombieProcess):
                continue
            except Exception:
                continue
        rows.sort(key=lambda r: (r[1], r[2]), reverse=True)
        return [{"name": n[:32], "cpu": round(c, 1), "mem": m} for n, c, m in rows[:10]]

    # ---------------------------------------------------------- alamat
    def update_address(self):
        """Tulis ulang alamat_ip.txt + QR bila IP atau alamat internet berubah."""
        ip = local_ip()
        key = (ip, TUNNEL_URL)
        if key == self._addr_key and os.path.isfile(ADDR_FILE):
            return
        if ip != self.ip:
            log("[i] Alamat IP berubah: %s -> %s" % (self.ip, ip))
            self.ip = ip
        write_address_file(ip)
        save_qr(TUNNEL_URL or "http://%s:%d" % (ip, PORT))
        telegram_alamat(ip)          # v1.2: kabari juga ke Telegram bila berubah
        self._addr_key = key

    # ---------------------------------------------------------- tick
    def _tick(self):
        now = time.time()
        cpu = psutil.cpu_percent(interval=None)
        per = psutil.cpu_percent(interval=None, percpu=True)
        try:
            fr = psutil.cpu_freq()
            f_cur = fr.current if fr else None
        except Exception:
            f_cur = None
        vm = psutil.virtual_memory()
        sw = psutil.swap_memory()

        nio = psutil.net_io_counters()
        dt = max(0.1, now - self._net_t)
        down = max(0.0, (nio.bytes_recv - self._net_prev.bytes_recv) / dt)
        up = max(0.0, (nio.bytes_sent - self._net_prev.bytes_sent) / dt)
        self._net_prev, self._net_t = nio, now

        if now - self._last_disk >= DISK_INTERVAL:
            self._disks = self.read_disks()
            self._last_disk = now

        try:
            uptime = now - psutil.boot_time()
        except Exception:
            uptime = 0

        self.state = {
            "ts": now,
            "hostname": self.hostname,
            "os": self.os_name,
            "cpu_name": self.cpu_name,
            "cpu": {"percent": cpu, "per_core": per, "freq_mhz": f_cur},
            "ram": {"total": vm.total, "used": vm.total - vm.available,
                    "percent": vm.percent, "swap_percent": sw.percent},
            "disks": self._disks,
            "temps": self._temps,
            "temps_note": self._temps_note,
            "net": {"ip": self.ip, "down": down, "up": up},
            "uptime": uptime,
            "processes": self.read_processes(),
        }
        if now - self._last_hist >= HISTORY_INTERVAL:
            self.hist_t.append(int(now))
            self.hist_cpu.append(cpu)
            self.hist_ram.append(vm.percent)
            self._last_hist = now

    def run(self):
        threading.Thread(target=self.temp_loop, daemon=True).start()
        while True:
            t0 = time.time()
            try:
                self.update_address()
            except OSError as e:
                log("[!] gagal menulis alamat_ip.txt: %s" % e)
            try:
                with self.lock:
                    self._tick()
            except Exception as e:
                try:
                    log("[!] sampling error: %r" % (e,))
                except Exception:
                    pass
            time.sleep(max(0.2, SAMPLE_INTERVAL - (time.time() - t0)))

    def snapshot(self):
        with self.lock:
            return dict(self.state)

    def history(self):
        with self.lock:
            return {"t": list(self.hist_t),
                    "cpu": [round(x, 1) for x in self.hist_cpu],
                    "ram": [round(x, 1) for x in self.hist_ram]}
