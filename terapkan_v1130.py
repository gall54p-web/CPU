#!/usr/bin/env python3
# -*- coding: utf-8 -*-
# Data patch v1.13.0 - bagian 1 dari 7.
# Dipakai pemasang cek_pc.py v1.13.0 (bootstrap); pasangan
# (teks_lama, teks_baru) diterapkan berurutan pada berkas dasar
# v1.12.2. Hanya data - tidak ada kode yang dijalankan.

GANTI = {
 "cek_pc.py": [
  [
   "  Tes kirim pesan Telegram       : python cek_pc.py --telegram-test\n",
   "  Tes kirim pesan Telegram       : python cek_pc.py --telegram-test\n\nBARU DI VERSI 1.13.0 (dua agen pintar: perbaikan otomatis & analisis sebab)\n----------------------------------------------------------------------\n  - AGEN PERBAIKAN: PC KRITIS DIPERBAIKI SENDIRI. Saat komponen PC\n    masuk taraf KRITIS (RAM >= 92%, CPU >= 95%, suhu >= 85 derajat,\n    disk nyaris penuh), agen ini turun tangan bertahap dan aman:\n    memangkas memori proses terberat TANPA menutupnya (Windows),\n    menurunkan prioritas program penyebab beban, membersihkan file\n    sementara berumur > 7 hari saat disk nyaris penuh, dan sebagai\n    pilihan terakhir menutup program penyebabnya - hanya setelah\n    keadaan kritis bertahan beberapa menit, hanya untuk program\n    pengguna (proses sistem Windows, program pemantau ini, sensor\n    suhu, dan antivirus tidak pernah disentuh). Setiap tindakan\n    dicatat di dashboard dan dikabarkan ke Telegram. Pengaturannya\n    ada di config_perbaikan.txt (bisa dimatikan: aktif=off; mode\n    menutup program juga bisa dimatikan terpisah: tutup_program=off).\n  - AGEN ANALISIS: KENAPA PROGRAM TERBERAT JADI SEBERAT ITU. Dari\n    data 24 jam, agen ini mengambil SATU program terberat CPU dan\n    SATU program terbanyak RAM lalu mendiagnosis sebabnya: bekerja\n    tanpa henti sepanjang hari, beban yang datang terjadwal pada\n    jam tertentu (pembaruan/pemindaian), ledakan sesaat lalu tenya,\n    kebocoran memori (RAM naik terus tanpa kembali), banyak proses\n    sekaligus (satu per tab/pekerjaan), dan berapa persen beban\n    seluruh PC yang disumbangkannya - lengkap dengan saran\n    penanganannya. Hasilnya tampil di kartu \"Agen Analisis\"\n    dashboard, ikut dalam laporan harian Telegram jam 20:00, dan\n    tersimpan di laporan_24jam.txt.\n"
  ],
  [
   "__version__ = \"1.12.2\"",
   "__version__ = \"1.13.0\""
  ],
  [
   "SEHAT_SEMBUH_JEDA = 3600.0        # jeda ulang siaga Telegram komponen kritis\n",
   "SEHAT_SEMBUH_JEDA = 3600.0        # jeda ulang siaga Telegram komponen kritis\n\n# v1.13: AGEN PERBAIKAN - memperbaiki PC sendiri saat kritis\nPERBAIKAN_FILE = os.path.join(BASE_DIR, \"config_perbaikan.txt\")\nPERBAIKAN_INTERVAL = 60.0          # agen memeriksa keadaan tiap 1 menit\nPERBAIKAN_JEDA_AKSI = 300.0        # jeda minimal antar tindakan (5 menit)\nPERBAIKAN_BUKTI = 3                # x kritis berturut-turut sebelum menutup program\nPERBAIKAN_TUTUP_JEDA = 3600.0      # jeda menutup ulang program bernama sama (1 jam)\nPERBAIKAN_TUTUP_MAKS = 8           # batas menutup program per hari\nPERBAIKAN_TEMP_UMUR = 7 * 86400    # file sementara lebih tua dari ini boleh dihapus\n"
  ]
 ]
}
