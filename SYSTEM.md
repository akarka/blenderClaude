# SYSTEM.md — Parametrik Niş Dolabı Sistemi

Koridordaki nişin sağ duvarına, eldeki 18 mm suntalam panellerden kurulacak modüler
kitaplık/dolap için uçtan uca **parametrik tasarım hattı**. Tasarım tarayıcıda bir HTML
aracıyla çizilir → JSON olarak export edilir → Blender'da bir Python kiti bu JSON'u okuyup
3B modeli kurar. Ölçüler değişince tek yaptığın export'u yenileyip yeniden import etmek.

```
┌─────────────────────────┐    panel_layout.json     ┌──────────────────────────┐
│ panel_separator_designer │  ───────────────────►    │  blender_cabinet_kit.py  │
│  (tarayıcı, HTML/JS)     │   (v2, mm)               │  (Blender bpy, MCP)      │
│  ayraç çiz / trim / depth│  ◄───────────────────    │  kit.import_layout()     │
└─────────────────────────┘   import (geri yükle)     │  kit.flatten() ...       │
                                                       └──────────────────────────┘
```

---

## 1. Tasarım aracı — `panel_separator_designer.html`

Standalone HTML (çift tıkla açılır). Nişin **cephesini** düzenlersin; araç net açıklıkları
ölçer ve JSON üretir.

- **Ayraç (separator):** dikey ve yatay. Cephede sürüklenir ya da listeden mm girilir.
  - Ortadaki yuvarlak tutamaç = ayracı **kaydırır**.
  - Uçlardaki kare tutamaçlar = ucu **trim/extend** eder (tam boy olmak zorunda değil).
    Uçlar karşı ayraçlara ve çerçeveye **snap**'ler (yeşil snap çizgisi).
- **Parça derinliği:** her ayraç satırında ayrı **derinlik (mm)** input'u (accent renkli).
  Üstteki "Derinlik — varsayılan" yeni parçalara uygulanır; parça bunu ezebilir.
- **Seçim vurgusu:** cephede bir ayracı seçince ait olduğu kart (Dikey/Yatay) ve satırı
  vurgulanır; satıra tıklayınca da seçilir.
- **Sehim uyarısı:** bir rafın *desteklenmeyen açıklığı* (kendi uçları + onu kesen dikey
  ayraçlar arasındaki en büyük boşluk) 800 mm'yi geçerse kırmızı yanar.
- **Export:** JSON kopyala / indir. **Import:** dosya yükle ya da yapıştır (v2 + eski v1).

## 2. Veri formatı — `panel_layout.json` (v2, birim: mm)

```json
{
  "type": "panel_layout", "version": 2, "units": "mm",
  "niche":  { "W": 3100, "H": 2400 },
  "params": { "depth": 300, "thickness": 18, "outer_frame": true },
  "verticals":   [ { "x": 1033, "z0": 18, "z1": 2382, "depth": 300, "length": 2364 } ],
  "horizontals": [ { "z": 500, "x0": 18, "x1": 3082, "depth": 100, "length": 3064,
                     "max_unsupported_span": 1034 } ]
}
```

- `niche.W/H` — nişin cephe genişliği/yüksekliği.
- `params.depth` — **varsayılan** derinlik; `params.thickness` — panel kalınlığı;
  `outer_frame` — dış çerçeve (sol/sağ/alt/üst) panel olarak kurulsun mu.
- `verticals[]` — dikey ayraçlar: `x` (soldan merkez), `z0..z1` (alt/üst uç), `depth` (parça).
- `horizontals[]` — yatay raflar: `z` (alttan merkez), `x0..x1` (sol/sağ uç), `depth` (parça).
- `depth` alanı parça bazında; yoksa kit `params.depth`'e düşer. `length`/`max_unsupported_span`
  araç tarafından hesaplanır (referans; kit yeniden hesaplar).

## 3. Blender kiti — `blender_cabinet_kit.py`

Oturum başına bir kez yükle (MCP `execute_blender_code` içinden):

```python
import sys, importlib
P = r"C:/Users/ONCUOGLU/Documents/Kadir/projects/blenderClaude"
if P not in sys.path: sys.path.append(P)
import blender_cabinet_kit as kit
importlib.reload(kit)          # dosyadaki son hali al
```

### Metodlar

| Metod | İş |
|---|---|
| `import_layout(path=None, clear=True, context=True, plan=True)` | JSON'dan dik dolabı kurar; opsiyonel hedef hacim + plan duvarları |
| `flatten(gap=60, y0=-700, sort=True, clear=True)` | Panellerin yere yatık, yan yana kopyaları (kesim önizleme) |
| `build_context()` | Sabit hedef hacim (niş sınırı + kabin duvarı + zemin) |
| `build_plan()` | Uç duvarlar + kapı boşlukları + lento (kapı üstü) |
| `rebuild(**flatten_kw)` | `import_layout` + `flatten` (en sık iterasyon) |
| `summary()` | Sahne durumu (yıkıcı değil) |
| `clear_scene()` / `clear_flat()` | Her şey / yalnız yatık dizilim |

**Planı bozmadan yalnız dolabı güncelle:**
`kit.import_layout(clear=False, context=False, plan=False)`

### Koleksiyonlar

- `Designed_Cabinet` — dik kurulan dolap panelleri
- `Cut_Layout_Flat` — yere yatık, yan yana kopyalar
- `Target_Space` — sabit hedef hacim (niş sınırı wireframe, kabin duvarı, zemin)
- `Plan_Context` — koridor uç duvarları + kapı boşlukları

### Sabitler (parametreler tek yerde)

- `TARGET_SPACE` — hedef hacim: `W/H/D`, `corridor_D`, `wall_t`, `floor_t`.
  **Dolap ölçülerinden bağımsız**, odanın kendisi. Sahada ölçülünce buradan güncellenir.
- `PLAN` — koridor bağlamı: `corridor_width`, `door_height`, `openings[]`
  (`wall: left_end|right_end`, `gap_from_wall`, `width`). Karşı duvar (4.) YOK — basit tutuldu.

## 4. Koordinat ve konvansiyonlar

- **Eksenler:** X = genişlik (nişin boyu), Z = yükseklik, Y = derinlik. Birim mm→m (`×0.001`).
- **Derinlik ARKA duvara dayalı:** her panelin arkası `Y=D`'de hizalı; derinlik öne (koridora,
  `−Y` yönü) uzar → `Y aralığı = (D − derinlik) .. D`. Sığ panel içeride kalır, derin panel taşar.
- **Kabin duvarı** `Y = D..D+wall_t` (arkada); koridor/geçiş `Y < 0` (önde, yatık kopyalar orada).

## 5. Kritik tuzak — `undo_push`

Bu Blender-MCP kurulumunda `bpy.data.objects.new` + `collection.objects.link` ile yaratılan
objeler, işlem **bir undo adımına yazılmazsa** bir sonraki `execute_blender_code` çağrısında
**kaybolur** (mesh'ler öksüz kalır, obje sayısı 0'a düşer). Çözüm: her üretici/yıkıcı işlemin
sonunda `bpy.ops.ed.undo_push(message=...)`. Kit bunu tüm metodlarında zaten yapar.

## 6. Canlı güncelleme (opsiyonel, MVP)

Tarayıcıdaki araç, değişiklikleri Blender'a gerçek zamanlı gönderebilir — MCP'den **ayrı** bir kanal.

- Blender: `kit.serve(port=9877)` → yerel HTTP server + `bpy.app.timers` başlatır. `kit.stop_serve()` durdurur.
- `GET /` tasarım aracını servis eder (aynı origin → CORS yok); `POST /layout` layout JSON'unu alır.
- Thread-güvenliği: server thread yalnız kuyruğa yazar; timer (ana thread) kuyruğu boşaltıp
  `import_layout(data=..., clear=False, context=False, plan=False)` ile **yalnız dolabı** günceller.
- HTML: export bar'ında "Canlı" toggle + "Blender'a gönder" butonu; canlı açıkken her değişiklik
  (sürükleme dahil) ~80 ms debounce ile POST edilir.
- Kullanım: `kit.serve()` → tarayıcıda **http://localhost:9877/** → "Canlı"yı işaretle.
- Sınırlar: claude.ai Artifact'ten çalışmaz (CSP); `importlib.reload` öncesi `kit.stop_serve()`;
  her uygulama bir `undo_push` ekler.

## 7. Tipik akış

1. `panel_separator_designer.html` aç, nişi (W/H/derinlik/kalınlık) gir, ayraçları çiz,
   gerekirse uçları trimle ve parça derinliklerini ayarla.
2. **Export → JSON indir** → `panel_layout.json` (proje köküne).
3. Blender'da kiti yükle, `kit.import_layout()` (ilk kez: hedef hacim + plan + dolap).
4. İterasyon: aracı güncelle, export'u yenile, `kit.import_layout(clear=False, context=False, plan=False)`.
5. Kesim önizleme: `kit.flatten()`.
