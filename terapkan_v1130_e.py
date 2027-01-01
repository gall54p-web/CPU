#!/usr/bin/env python3
# -*- coding: utf-8 -*-
# Data patch v1.13.0 - bagian 5 dari 7.
# Dipakai pemasang cek_pc.py v1.13.0 (bootstrap); pasangan
# (teks_lama, teks_baru) diterapkan berurutan pada berkas dasar
# v1.12.2. Hanya data - tidak ada kode yang dijalankan.

GANTI = {
 "cek_pc.py": [
  [
   "        threading.Thread(target=self.kesehatan_loop, daemon=True).start()\n        while True:",
   "        threading.Thread(target=self.kesehatan_loop, daemon=True).start()\n        # v1.13: AGEN PERBAIKAN - memperbaiki PC sendiri saat kritis\n        threading.Thread(target=self.perbaikan_loop, daemon=True).start()\n        while True:"
  ],
  [
   "        try:\n            teks = analisa_teks(analisa_ringkas(self.analisa, time.time()),\n                                self.hostname)",
   "        # v1.13: AGEN ANALISIS - diagnosis \"kenapa berat\" diperbarui\n        # bersamaan (diambil /api/analisa oleh dashboard)\n        try:\n            self.agen_analisis = analisa_kenapa(self.analisa, time.time())\n        except Exception:\n            pass\n        try:\n            teks = analisa_teks(analisa_ringkas(self.analisa, time.time()),\n                                self.hostname)\n            teks += analisa_kenapa_teks(self.agen_analisis)"
  ],
  [
   "                            self.hostname)\n        # v1.12: laporan harian membawa kesimpulan kesehatan komponen",
   "                            self.hostname)\n        # v1.13: AGEN ANALISIS - kenapa program terberat jadi seberat itu\n        teks += analisa_kenapa_teks(analisa_kenapa(self.analisa, time.time()))\n        # v1.12: laporan harian membawa kesimpulan kesehatan komponen"
  ]
 ],
 "cek_pc_b.py": [
  [
   "CEK_PC_B_VERSI = \"1.12.2\"",
   "CEK_PC_B_VERSI = \"1.13.0\""
  ],
  [
   "\n<section class=\"card\" id=\"card-cpu\">",
   "\n<section class=\"card\" id=\"card-agen1\">\n  <div class=\"sec\"><h2>Agen Perbaikan</h2><span class=\"note\">v1.13 - bertindak saat PC kritis</span></div>\n  <div class=\"sehat-top\">\n    <span class=\"badge\" id=\"pb-badge\">...</span>\n    <span class=\"hint\" id=\"pb-ringkas\">memeriksa tiap 1 menit</span>\n  </div>\n  <div class=\"kv\"><span>Tindakan terakhir</span><b id=\"pb-terakhir\">-</b></div>\n  <div class=\"kv\"><span>Tindakan hari ini</span><b id=\"pb-jumlah\">-</b></div>\n  <div class=\"kv\"><span>Program ditutup hari ini</span><b id=\"pb-ditutup\">-</b></div>\n  <div class=\"kv\"><span>Mode tutup program</span><b id=\"pb-mode\">-</b></div>\n</section>\n\n<section class=\"card\" id=\"card-cpu\">"
  ],
  [
   "  <div class=\"plist\" id=\"anram\"></div>\n</section>",
   "  <div class=\"plist\" id=\"anram\"></div>\n</section>\n\n<section class=\"card\" id=\"card-agen2\">\n  <div class=\"sec\"><h2>Agen Analisis</h2><span class=\"note\" id=\"ag-sub\">mendiagnosis sebab keberatan...</span></div>\n  <div class=\"sub\" style=\"margin-bottom:6px\" id=\"ag-cpu-judul\">Terberat CPU 24 jam - kenapa?</div>\n  <div id=\"agcpu\"><p class=\"hint\">mengumpulkan data 24 jam...</p></div>\n  <div class=\"sub\" style=\"margin:10px 0 6px\" id=\"ag-ram-judul\">Terbanyak RAM 24 jam - kenapa?</div>\n  <div id=\"agram\"><p class=\"hint\">mengumpulkan data 24 jam...</p></div>\n</section>"
  ],
  [
   "  $('anram').innerHTML=h||'<p class=\"hint\">Belum ada data.</p>';\n}).catch(function(){}){};}",
   "  $('anram').innerHTML=h||'<p class=\"hint\">Belum ada data.</p>';\n  renderAgen(d);   // v1.13: kartu Agen Analisis\n}).catch(function(){}){};}"
  ],
  [
   "\nwindow.addEventListener('resize',draw);",
   "\n// v1.13: AGEN ANALISIS - \"kenapa program terberat jadi seberat itu\"\nfunction renderAgen(d){\n  var k=d&&d.kenapa;\n  if(!k){\n    $('agcpu').innerHTML='<p class=\"hint\">fitur ini perlu program v1.13 '\n      +'(jalankan python cek_pc.py --update)</p>';\n    $('agram').innerHTML='';\n    return;}\n  if(!k.cpu&&!k.ram){\n    $('agcpu').innerHTML='<p class=\"hint\">'+esc(k.catatan||'data belum cukup')+'</p>';\n    $('agram').innerHTML='';\n    $('ag-sub').textContent='mengumpulkan data 24 jam...';\n    return;}\n  function blok(x,fmt){\n    var h='<div class=\"prow\"><div class=\"nm\"><b>'+esc(x.name)+'</b></div>'\n      +'<b>'+fmt+'</b><span></span></div>';\n    if(x.kenapa&&x.kenapa.length){\n      h+='<div style=\"margin-top:6px\">';\n      for(var i=0;i<x.kenapa.length;i++)\n        h+='<p class=\"hint\" style=\"margin:3px 0\">\\u2022 '+esc(x.kenapa[i])+'</p>';\n      h+='</div>';\n    }\n    return h;\n  }\n  if(k.cpu){\n    $('ag-cpu-judul').textContent='Terberat CPU 24 jam - kenapa? (rata '\n      +k.cpu.avg+'%, puncak '+k.cpu.puncak+'%, '+k.cpu.aktif+' jam aktif)';\n    $('agcpu').innerHTML=blok(k.cpu,k.cpu.avg+'% CPU rata');\n  }\n  if(k.ram){\n    $('ag-ram-judul').textContent='Terbanyak RAM 24 jam - kenapa? (rata '\n      +fmtGB(k.ram.avg)+', puncak '+fmtGB(k.ram.puncak)+', '+k.ram.aktif+' jam aktif)';\n    $('agram').innerHTML=blok(k.ram,fmtGB(k.ram.avg)+' RAM rata');\n  }\n  try{$('ag-sub').textContent='dianalisa '\n    +new Date((k.dibuat||0)*1000).toLocaleTimeString('id-ID',\n      {hour:'2-digit',minute:'2-digit'})+' - diperbarui tiap 5 menit';}\n  catch(e){$('ag-sub').textContent='diperbarui tiap 5 menit';}\n}\n\n// v1.13: AGEN PERBAIKAN - kartu status tindakan perbaikan otomatis\nfunction renderPerbaikan(d){\n  if(!d){return;}\n  if(d.catatan&&!d.terakhir){\n    $('pb-badge').textContent='-';\n    $('pb-ringkas').textContent=d.catatan;\n    return;}\n  $('pb-badge').textContent=d.aktif?'SIAGA':'NONAKTIF';\n  $('card-agen1').className='card '+(d.aktif?'':'warn');\n  $('pb-ringkas').textContent=d.aktif\n    ?'PC kritis diperbaiki sendiri: pangkas memori - turunkan prioritas - tutup program penyebabnya'\n    :'agen dimatikan lewat config_perbaikan.txt';\n  if(d.terakhir){\n    var jm='';\n    try{jm=new Date(d.terakhir.ts*1000).toLocaleString('id-ID',\n      {day:'2-digit',month:'2-digit',hour:'2-digit',minute:'2-digit'})+' - ';}catch(e){}\n    $('pb-terakhir').textContent=jm+d.terakhir.tindakan;\n    $('pb-terakhir').title=d.terakhir.detail||'';\n  }else{\n    $('pb-terakhir').textContent='belum ada (PC sehat)';\n  }\n  $('pb-jumlah').textContent=String(d.jumlah||0)+' tindakan';\n  $('pb-ditutup').textContent=String(d.ditutup||0)+' program';\n  $('pb-mode').textContent=d.tutup_program===false\n    ?'OFF - hanya pangkas memori & prioritas (config_perbaikan.txt)'\n    :'ON - boleh menutup program penyebab kritis';\n}\nfunction tickP(){j('/api/perbaikan').then(function(d){\n  renderPerbaikan(d);}).catch(function(){}){};}\n\nwindow.addEventListener('resize',draw);"
  ],
  [
   "tick();tickH();tickA();tickS();",
   "setInterval(tickP,30000);   // v1.13: Agen Perbaikan\ntick();tickH();tickA();tickS();tickP();"
  ],
  [
   "                self._send(200, json.dumps(analisa_ringkas(MONITOR.analisa, time.time())),",
   "                d = analisa_ringkas(MONITOR.analisa, time.time())\n                # v1.13: AGEN ANALISIS - diagnosis \"kenapa berat\" program\n                # terberat CPU & RAM ikut dikirim (guarded: pasangan berkas\n                # tidak seumur tidak pernah bikin error)\n                k = getattr(MONITOR, \"agen_analisis\", None)\n                if isinstance(k, dict):\n                    d[\"kenapa\"] = k\n                self._send(200, json.dumps(d),\n                           \"application/json; charset=utf-8\")\n            else:\n                self._send(503, '{\"error\":\"belum siap\"}', \"application/json; charset=utf-8\")\n            return\n        if path == \"/api/perbaikan\":\n            if not self._ok():\n                self._send(401, '{\"error\":\"masukkan PIN\"}', \"application/json; charset=utf-8\")\n            elif MONITOR:\n                # v1.13: status AGEN PERBAIKAN (guarded seperti /api/kesehatan\n                # supaya pasangan berkas tidak seumur tetap aman)\n                pb = getattr(MONITOR, \"perbaikan\", None)\n                if pb is None:\n                    pb = {\"aktif\": False, \"tutup_program\": False,\n                          \"status\": \"na\", \"terakhir\": None,\n                          \"jumlah\": 0, \"ditutup\": 0, \"riwayat\": [],\n                          \"catatan\": \"pasangan berkas program belum seumur - \"\n                                     \"jalankan python cek_pc.py --update\"}\n                self._send(200, json.dumps(pb),"
  ],
  [
   "    log(\"  Kesehatan  : seluruh komponen diperiksa tiap 1 menit (v1.12)\")\n    log(\"=\" * 60)",
   "    log(\"  Kesehatan  : seluruh komponen diperiksa tiap 1 menit (v1.12)\")\n    log(\"  Agen Perbaikan  : PC kritis diperbaiki sendiri (v1.13)\")\n    log(\"  Agen Analisis   : sebab program terberat dianalisa (v1.13)\")\n    log(\"=\" * 60)"
  ]
 ],
 "cek_pc_b.py.cpu": [
  [
   "CEK_PC_B_VERSI = \"1.12.2\"",
   "CEK_PC_B_VERSI = \"1.13.0\""
  ],
  [
   "        log(\"  (opsional: python -m pip install qrcode  -> tampil kode QR)\")",
   "        log(\"  (opsional: python -m pip install qrcode  ->  tampil kode QR)\")"
  ],
  [
   "\n<section class=\"card\" id=\"card-cpu\">",
   "\n<section class=\"card\" id=\"card-agen1\">\n  <div class=\"sec\"><h2>Agen Perbaikan</h2><span class=\"note\">v1.13 - bertindak saat PC kritis</span></div>\n  <div class=\"sehat-top\">\n    <span class=\"badge\" id=\"pb-badge\">...</span>\n    <span class=\"hint\" id=\"pb-ringkas\">memeriksa tiap 1 menit</span>\n  </div>\n  <div class=\"kv\"><span>Tindakan terakhir</span><b id=\"pb-terakhir\">-</b></div>\n  <div class=\"kv\"><span>Tindakan hari ini</span><b id=\"pb-jumlah\">-</b></div>\n  <div class=\"kv\"><span>Program ditutup hari ini</span><b id=\"pb-ditutup\">-</b></div>\n  <div class=\"kv\"><span>Mode tutup program</span><b id=\"pb-mode\">-</b></div>\n</section>\n\n<section class=\"card\" id=\"card-cpu\">"
  ],
  [
   "  <div class=\"plist\" id=\"anram\"></div>\n</section>",
   "  <div class=\"plist\" id=\"anram\"></div>\n</section>\n\n<section class=\"card\" id=\"card-agen2\">\n  <div class=\"sec\"><h2>Agen Analisis</h2><span class=\"note\" id=\"ag-sub\">mendiagnosis sebab keberatan...</span></div>\n  <div class=\"sub\" style=\"margin-bottom:6px\" id=\"ag-cpu-judul\">Terberat CPU 24 jam - kenapa?</div>\n  <div id=\"agcpu\"><p class=\"hint\">mengumpulkan data 24 jam...</p></div>\n  <div class=\"sub\" style=\"margin:10px 0 6px\" id=\"ag-ram-judul\">Terbanyak RAM 24 jam - kenapa?</div>\n  <div id=\"agram\"><p class=\"hint\">mengumpulkan data 24 jam...</p></div>\n</section>"
  ],
  [
   "  $('anram').innerHTML=h||'<p class=\"hint\">Belum ada data.</p>';\n}).catch(function(){}){};}",
   "  $('anram').innerHTML=h||'<p class=\"hint\">Belum ada data.</p>';\n  renderAgen(d);   // v1.13: kartu Agen Analisis\n}).catch(function(){}){};}"
  ]
 ]
}
