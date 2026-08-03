# blenderClaude

Claude + Blender (MCP üzerinden) ile 3D sahne/animasyon üretimi. Claude, çalışan bir
Blender örneğine `bpy` kodu göndererek modelleme yapar, PNG kare dizisi render eder ve
harici `ffmpeg` ile videoya çevirir.

## Parametrik dolap sistemi

Ana iş: koridor nişinin sağ duvarına, eldeki 18 mm suntalamdan modüler dolap. Tasarım
tarayıcıda çizilir → JSON export → Blender'da script kurar. Tam anlatım: **[SYSTEM.md](SYSTEM.md)**.

- `panel_separator_designer.html` — tarayıcı tasarım aracı (ayraç çiz / trim / derinlik, JSON export-import)
- `panel_layout.json` — tasarımın tek doğru kaynağı (v2, mm)
- `blender_cabinet_kit.py` — Blender kiti: `kit.import_layout()`, `kit.flatten()`, `kit.rebuild()` …

## Dosyalar

- `README.md` — bu dosya
- `SYSTEM.md` — parametrik dolap sisteminin tam dökümantasyonu
- `AGENTS.md` — AI ajanları için çalışma rehberi
- `CLAUDE.md` — AGENTS.md'ye yönlendirir
- `.claude/` — Claude Code proje ayarları (izinler vs.)

## Nasıl çalışır (özet)

1. Blender açık ve **MCP eklentisi çalışıyor** olmalı (`localhost:9876`, "Server is running").
2. Claude sahneyi inceler (`get_objects_summary`) ve `execute_blender_code` ile kurar.
3. Video için **PNG kare dizisi** render edilir (bu Blender derlemesinde video çıkışı yok).
4. Kareler harici **ffmpeg** ile `.mp4`'e kodlanır.

Detaylar ve dikkat edilecekler için **[AGENTS.md](AGENTS.md)**.
