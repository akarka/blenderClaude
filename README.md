# blenderClaude

Claude + Blender (MCP üzerinden) ile 3D sahne/animasyon üretimi. Claude, çalışan bir
Blender örneğine `bpy` kodu göndererek modelleme yapar, PNG kare dizisi render eder ve
harici `ffmpeg` ile videoya çevirir.

## Parametrik dolap sistemi

Ana iş: koridor nişinin sağ duvarına, **elde fiilen bulunan** panellerden modüler dolap.
Tasarım tarayıcıda çizilir → JSON export → Blender'da script kurar → kesim optimizasyonu
hangi parçanın hangi ham levhadan çıkacağını hesaplar. Tam anlatım: **[SYSTEM.md](SYSTEM.md)**.

Her parça bir **modüle** aittir; modülün kendi origin'i ve gabarisi vardır, üyelerinin
koordinatları ona görelidir. Blender karşılığı birebir: modül = kendi koleksiyonu.

## Dosyalar

**Tasarım hattı**

- `panel_separator_designer.html` — tarayıcı tasarım aracı: modül, ayraç, arkalık, kapak,
  cetvel/kılavuz, sağ tık menüsü, geri-al. Raflarda üç durumlu **uyum kipi**
  (dikeyler arası / tam genişlik / serbest), arkalıkta izleyen-serbest anahtarı
- `panel_layout.json` — kalıcılaştırılmış tasarım (v4, mm)
- `live_layout.json` — canlı tasarımın disk kopyası. **Sarmalayıcıdır**
  (`{type, at, layout}`) — `kit.live_layout()` ile oku, `import_layout(path=…)`'a verme
- `blender_cabinet_kit.py` — Blender kiti: `import_layout()`, `flatten()`, `demand_list()`,
  canlı kanal (`serve()`, `live_layout()`, `live_status()`), kilit (`lock()`/`unlock()`) …
- `blender_snippets/` — Blender içi panel arayüzü: kit fonksiyonlarını N-kenar
  çubuğunda parametrik düğmelere çeviren **Param Runner** snippet paketi

**Kesim optimizasyonu**

- `cut_optimizer.py` — hangi parça hangi levhadan; koşu arşivi, `design_option`, renk kodu, rapor
- `nesting.py` — levha içi 2B yerleşim muhasebesi (**bpy'siz**, Blender olmadan test edilebilir)
- `raw_parts_inventory.json` — **stok listesinin tek kaynağı** (+ `fixtures` ön-atamaları)
- `runs/<damga>/` — **her `opt.run()` koşusunun kalıcı kaydı**: raw girdi, cfg+stok
  manifesti, design_option, nesting (sahnedeki geometri uçucudur, kayıt burasıdır)
- `PARTS_INVENTORY.md` — envanterin okunur dökümü
- `DESIGN_OPTION.md` — en son koşunun raporu: parça-levha eşleşmesi, kesim/fire

**Döküman**

- `SYSTEM.md` — parametrik dolap sisteminin tam dökümantasyonu
- `AGENTS.md` — AI ajanları için çalışma rehberi (bu ortama özgü tuzaklar)
- `CLAUDE.md` — AGENTS.md'ye yönlendirir
- `.claude/` — Claude Code proje ayarları (izinler vs.)

## Nasıl çalışır (özet)

1. Blender açık ve **MCP eklentisi çalışıyor** olmalı (`localhost:9876`, "Server is running").
2. Kiti yükle, `kit.serve()` ile canlı kanalı aç → tarayıcıda `http://localhost:9877/`.
3. Tasarla; "Canlı" açıkken değişiklikler `Live_Preview` koleksiyonuna düşer.
4. Kesim planı için `opt.run()`.
5. Video için **PNG kare dizisi** render edilir (bu Blender derlemesinde video çıkışı yok),
   kareler harici **ffmpeg** ile `.mp4`'e kodlanır.

Adım 2–4'ün büyük kısmı kod yazmadan da yapılabilir: `blender_snippets/` klasörünü
**Param Runner** eklentisine tanıtınca kit fonksiyonları 3D görünümde `N` → **Param**
sekmesinde parametrik düğmeler olarak çıkar (bkz. [SYSTEM.md §10](SYSTEM.md)).

Kit'in kurduğu geometri **kilitli doğar** — türev veridir, elle kaydırmak tasarımı
değiştirmez, yalnız sahneyi tasarımdan ayrıştırırdı. Bilerek oynamak için `kit.unlock()`.

Detaylar ve dikkat edilecekler için **[AGENTS.md](AGENTS.md)**.
