# CLAUDE.md

Bu projenin ajan rehberi **[AGENTS.md](AGENTS.md)** dosyasındadır — Claude Code dahil tüm
AI ajanları oradaki bağlamı ve tuzakları takip etmeli.

Hızlı hatırlatma:
- Blender'a MCP ile `localhost:9876` üzerinden bağlanılır (Blender + eklenti açık olmalı).
- Bu Blender derlemesinde **video çıkışı yok** → PNG kare dizisi render et, sonra harici
  ffmpeg ile `.mp4` yap. ffmpeg yolu ve komut örneği AGENTS.md'de.
- Blender 5.x: `action.fcurves` yok; `render_viewport_to_path` kendi temp'ine yazar (dönen yolu oku).

Ayrıntılar → [AGENTS.md](AGENTS.md).
