# CLAUDE.md

Bu projenin ajan rehberi **[AGENTS.md](AGENTS.md)** dosyasındadır — Claude Code dahil tüm
AI ajanları oradaki bağlamı ve tuzakları takip etmeli.

Hızlı hatırlatma:
- Blender'a MCP ile `localhost:9876` üzerinden bağlanılır (Blender + eklenti açık olmalı).
- Bu Blender derlemesinde **video çıkışı yok** → PNG kare dizisi render et, sonra harici
  ffmpeg ile `.mp4` yap. ffmpeg yolu ve komut örneği AGENTS.md'de.
- Blender 5.x: `action.fcurves` yok; `render_viewport_to_path` kendi temp'ine yazar (dönen yolu oku).
- Dolap hattı: layout **v4** ve `modules[]` içindeki koordinatlar **modüle görelidir**
  (dünya = `modül.x + yerel`). Parça kimliğini yalnız `kit` üretir — kesim planı ve renk
  kodu ona bağlı, başka yerde yeniden adlandırma. `nesting.py` bpy'siz kalmalı; stok
  `raw_parts_inventory.json`'dan gelir, sahneden değil.
- Kit'in kurduğu geometri **kilitli doğar** (`LOCK_BUILT`) — türevdir, elle kaydırılmaz.
  Bilerek oynamak için `kit.unlock()`, durum için `kit.lock_status()`.
- `live_layout.json` **sarmalayıcıdır** (`{type, at, layout}`): `kit.live_layout()` ya da
  `opt.resolve_layout()` ile oku. `import_layout(path=…)`'a verirsen sessizce boş dolap kurar.
- Blender içi panel: `blender_snippets/` (Param Runner paketi). Eklenti ayrı repoda ve
  jeneriktir — içine `import blender_cabinet_kit` girmez.

Ayrıntılar → [AGENTS.md](AGENTS.md) · sistem dökümantasyonu → [SYSTEM.md](SYSTEM.md).
