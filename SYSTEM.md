# SYSTEM.md — Parametrik Niş Dolabı Sistemi

Koridordaki nişin sağ duvarına, **elde fiilen bulunan** panellerden kurulacak modüler
dolap için uçtan uca hat: tasarım tarayıcıda çizilir → JSON export edilir → Blender'da
bir Python kiti 3B modeli kurar → kesim optimizasyonu hangi parçanın hangi ham levhadan
çıkacağını hesaplar.

```
┌──────────────────────────┐  panel_layout.json  ┌──────────────────────────┐
│ panel_separator_designer │ ──── v4, mm ──────► │  blender_cabinet_kit.py  │
│  (tarayıcı, HTML/JS)     │ ◄─── import ─────── │  import_layout / flatten │
│  modül · ayraç · arkalık │                     └───────────┬──────────────┘
│  kapak · cetvel/kılavuz  │                                 │ demand_list()
└──────────────────────────┘                                 ▼
                          raw_parts_inventory.json  ┌──────────────────────┐
                          (stok + ön-atamalar) ───► │   cut_optimizer.py   │
                                                    │   + nesting.py       │
                                                    └──────────────────────┘
                                                       design_option, rapor
```

Kit'in fonksiyonları ayrıca Blender'ın N-kenar çubuğunda parametrik düğmeler olarak
durur (`blender_snippets/` → **Param** sekmesi, §10) — hattı sürmek için kod yazmak şart değil.

---

## 1. Temel kavram: modül

**Her parça bir modüle aittir.** Modül, kendi origin'i (`x,z`) ve gabarisi (`w,h`) olan
bir *mini niş*tir; üyelerinin koordinatları **modüle görelidir**. Bu yüzden modülü
taşımak yalnız origin'i değiştirir, içerik hiç dokunulmadan kalır. Blender karşılığı
birebir: modül = kendi koleksiyonu, origin = o koleksiyonun ofseti.

İki kural modülün ölçüsünü belirler:

- **Dıştan dışa.** Modül kutusu, içindeki parçaların en dış sınırıdır; ayrıca
  saklanmaz, her düzenlemeden sonra içerikten türer (`fitModule`). Gövde bu kutunun
  *içine* oturur, dışarı taşmaz — gövdeyi açıp kapamak dış ölçüyü değiştirmez.
- **Geometri serbest büyür.** Parçaların hareket sınırı modül değil **niş**tir. Bir rafı
  modül kenarının ötesine çekersen kutu peşinden büyür.

## 2. Tasarım aracı — `panel_separator_designer.html`

Standalone HTML. `kit.serve()` açıkken `http://localhost:9877/` üzerinden de servis edilir.

### İki seviyeli düzenleme

Clutter'ı düşüren asıl kural: aynı anda tek seviye düzenlenir.

- **Niş seviyesi** — yalnız modüller görünür/taşınır. Üyeleri kilitli ve sönük, tutamaç
  çizilmez. Modül etiketinden sürüklenir; kenarları kılavuzlara, niş çerçevesine ve
  diğer modüllerin kenarlarına yapışır. **Modüller birbirinin üstüne binemez** (eksen
  ayrık çözüm: çakışan bileşen reddedilir, diğeri uygulanır → komşusuna dayanır ama
  boyunca kaymayı sürdürür).
- **Modül içi** — etikete çift tık (ya da karttaki ok) ile girilir, `Esc` ile çıkılır.
  Yalnız o modülün parçaları düzenlenir; yan paneldeki listeler de ona filtrelenir.

### Parçalar

| Parça | Nasıl | Not |
|---|---|---|
| Dikey ayraç / yatay raf | Ortadaki yuvarlak tutamaç kaydırır, uçtaki kareler trim/extend eder | Satırda ayrı **derinlik** alanı |
| **Arkalık** | `Arkalık` düğmesi ya da sağ tık menüsü | Aşağıya bak — iki hali var |
| **Kapak** | Boş göze **çift tık** → göz ağzına oturur | Menteşe tarafı (sol/sağ/üst/alt) kenarda işaretli |
| **Gövde** | Modül kartının açık görünümündeki onay kutusu | Modülün kendi yan/alt/üst panelleri |

**Kapak oturumu:** *tam örtü* ayraçların yarısını örter, komşu kapakla arasında
`door_gap` bırakır; *gömme* göz ağzının içine boşlukla girer. Göz ağzını `cellAt()`
dört yönde ışın tarayarak bulur (ayraçlar kısmi olabildiği için doğru sonuç verir).

**Arkalığın iki hali** — biri sınırı tanımlar, diğeri izler:

- **İzleyen** (`autofit: true`) — düğmeyle eklenmiş; iç kutuyu kaplar, gövde açılıp
  kapandıkça ona uyar. Modül zarfına **girmez**.
- **Serbest** (`autofit: false`) — kenarına elle dokunulmuş (satırdaki ölçü ya da tuvalde
  sürükleme); sıradan geometri olur, zarfa girer ve **modül sınırını tanımlar**.

> Bir arkalık aynı anda hem sınırı tanımlayıp hem sınırı izleyemez: izleseydi gövde
> toggle'ında kutu her seferinde 2×kalınlık küçülüp salınıma girerdi. Satırdaki ⟲/□
> anahtarı hangi halde olduğunu gösterir ve elle çevirir.

**Rafın üç uyum kipi** (`fit`) — satırdaki üç durumlu anahtar, tıkladıkça döner:

| Kip | Anahtar | Davranış |
|---|---|---|
| `between` | ⇥⇤ | Rafın **merkezini çevreleyen gözün ağzına** oturur (komşu iki dikeyin iç yüzleri). Yeni rafların varsayılanı. |
| `full` | ↔ | Modülün iç kutusunu boydan boya kaplar. |
| `free` | □ | Elle; uyum uygulanmaz. Ucu sürüklemek veya satırdaki ölçüye dokunmak rafı **otomatik olarak buna çevirir**. |

`between`/`full` raflar arkalıktaki "izleyen" hali gibi **sınırı tanımlamaz, izler**
(`contentBox` onları dışarıda bırakır) — yoksa geri besleme olurdu: raf iç kutuya
yayılır, kutu rafa göre büyür, modül şişerdi. Uyum her `fitModule`'da yeniden uygulanır.

> **Neden gerekliydi:** snap yalnız sürükleme *sırasında* çalışır. Sürükleme bitince
> `fitModule` parçaları kaydırıp kutuyu yeniden hesaplar ve o artığı hiçbir şey yeniden
> yaslamaz. Üretilen tasarımlarda 1–18 mm'lik sapmalar böyle kalıcılaşmıştı
> (ölçüldü: `SAG` arkalığı solda 5 mm taşmış / sağda 18 mm eksik, `SAG1` 11 mm, `M4` 1 mm).
> Uyum kipi, hizayı sürüklemeye değil bildirime bağlayarak sorunu kaynağında keser.

> **Sınır:** rafın merkezi bir dikeyin *içine* düşerse o dikey yok sayılır ve raf onu
> aşarak yayılmaya devam eder — hangi tarafa oturacağı belirsiz olduğu için. O durumda
> makas (`böl`) düğmesi kullanılır; bölünen parçalar kipi devralır (`full` → `between`,
> çünkü her parçanın iç kutuyu kaplaması hepsini üst üste bindirirdi).

### Cetvel, kılavuz, snap

- Üstte ve solda mm cetveli; adım ölçeğe göre 10–1000 arası seçilir (çizgi ~8 px altına
  düşmez).
- Cetvelden sürükleyerek kılavuz çekilir. Her kılavuz cetvelde ölçüsüyle işaretlidir;
  **etikete tıklayınca sayısal giriş** açılır (Enter uygular, Esc vazgeçer). Kılavuz
  çizgisine çift tık da aynı düzenleyiciyi açar, sağ tık siler.
- Snap toleransı `min(9 px, 20 mm)` — kaba ölçekte mıknatıs alanı taşmasın diye.
  Yapıştığında hedefin **tam değeri** alınır; yapışma çizgisi yalnız gerçekten
  yapışıldığında çizilir.
- **Kılavuz → merkez ekseni**, **yüz yapışması → fiziksel temas** (gövde iç yüzü, komşu
  panelin yüzü). İkisi karıştırılırsa sonuç imlecin son birkaç pikseline bağlı kalır.

### Diğer

- **Sağ tık menüsü** dört bağlama göre değişir: parça, modül içi boşluk, modül, boş niş.
- **Kopyala/yapıştır** `Ctrl+C/V/D`, sil `Del`. Modül adı Blender'da koleksiyon adı
  olduğu için benzersizlik zorlanır: `M1` → `M1-kopya` → `M1-kopya-2`.
- **Geri/ileri al** `Ctrl+Z` / `Ctrl+Shift+Z`, 10 adım. Sürükleme sürerken adım
  harcanmaz — tüm sürükleme tek adımdır.
- **Kilit** (taşınamaz/girilemez) ve **gizle** (çizimden kalkar, **dışa aktarımdan
  kalkmaz** — görünürlüğü Blender'da koleksiyon ayarlarından yönetirsin).
- **Sehim uyarısı:** rafın desteklenmeyen açıklığı 800 mm'yi geçerse kırmızı yanar.
- **Derinlik bütçesi:** niş sabit hacim; arkalık varsa gövdenin arka hizası `back_plane`e
  çekilir. Taşma, dış çerçeveyle çakışma ve modül binişmeleri özet kartında uyarılır.

## 3. Veri formatı — `panel_layout.json` (v4, mm)

```json
{
  "type": "panel_layout", "version": 4, "units": "mm",
  "niche":  { "W": 3100, "H": 2400, "D": 300 },
  "params": { "depth": 300, "thickness": 18, "outer_frame": true,
              "frame_thickness": 18, "back_thickness": 10, "back_plane": 290,
              "door_thickness": 18, "door_gap": 3, "door_mode": "overlay" },
  "modules": [
    { "name": "M1", "x": 36, "z": 1191, "w": 1500, "h": 38,
      "carcass": true, "locked": false, "hidden": false, "thickness": 18,
      "verticals":   [ { "x": 500, "z0": 0, "z1": 2000, "depth": 290 } ],
      "horizontals": [ { "z": 9, "x0": 0, "x1": 600, "depth": 300,
                         "length": 600, "max_unsupported_span": 600,
                         "fit": "between" } ],
      "backs":       [ { "x0": 18, "x1": 1500, "z0": 18, "z1": 38,
                         "width": 1482, "height": 20, "autofit": false } ],
      "doors":       [ { "x0": 0, "x1": 500, "z0": 0, "z1": 700,
                         "hinge": "left" } ] }
  ],
  "verticals": [], "horizontals": [], "backs": [], "doors": [],
  "checks": { "depth_over_mm": 10, "door_protrusion_mm": 0 }
}
```

**Kritik ayrım:** `modules[]` içindeki koordinatlar **modüle görelidir**. Üst seviyedeki
`verticals/horizontals/backs/doors` ise aynı parçaların **dünya koordinatındaki** türevidir
(her birinde `module` etiketi vardır). Bu ikilik bilinçli: modül farkındalığı olmayan
tüketiciler (eski script, dış araç) bozulmadan çalışmaya devam eder.

- `params.back_plane` — gövdenin arka hizası (`depth − back_thickness`). Arkalık yoksa
  `depth`'e eşittir.
- `params.door_mode` — `overlay` (tam örtü, öne taşar) | `inset` (gömme, niş içine girer).
- `backs[].autofit` — izleyen mi serbest mi (bkz. §2).
- `horizontals[].fit` — rafın uyum kipi: `between` | `full` | `free` (bkz. §2). **Alan
  yoksa `free`** varsayılır; kip eklenmeden önce kaydedilmiş tasarımlar açılınca oynamaz.
  `x0`/`x1` her zaman yazılır — tüketici kipi bilmek zorunda değil, hesaplanmış ölçüyü okur.
- `checks` — araç tarafından hesaplanan uyarılar (referans; kit yeniden hesaplar).

**Geriye uyum:** v1/v2/v3 dosyalar hâlâ yüklenir. Modülsüz layout, origin'i `(0,0)` olan
tek modüle sarılır; koordinatlar aynen geçerli kalır.

## 4. Blender kiti — `blender_cabinet_kit.py`

Oturum başına bir kez yükle:

```python
import sys, importlib
P = r"C:/Users/ONCUOGLU/Documents/Kadir/projects/blenderClaude"
if P not in sys.path: sys.path.append(P)
import blender_cabinet_kit as kit
importlib.reload(kit)          # önce kit.stop_serve() — canlı server açıksa
```

| Metod | İş |
|---|---|
| `import_layout(path, clear, context, plan, data, dest_coll, prefix, deco)` | JSON'dan dolabı kurar; v4'te her modül kendi alt koleksiyonuna |
| `demand_list(L)` | Layout → kesim talebi `[{id, role, len, depth, thk, max_len, min_len, module}]` |
| `module_carcass(m, P)` | Modülün gövde panelleri (modül yereli) — hem kurmaya hem talebe kaynak |
| `flatten(gap, y0, sort, clear)` | Panellerin yere yatık kopyaları (kesim önizleme) |
| `build_context()` / `build_plan()` | Hedef hacim / koridor uç duvarları + kapı boşlukları |
| `rebuild(**kw)` · `summary()` · `clear_scene()` · `clear_flat()` | — |
| `serve(port=9877)` / `stop_serve()` | Canlı güncelleme kanalı (§6) |

### Koleksiyonlar

- `Designed_Cabinet` — dik kurulan dolap. v4'te **iç içe**: modül başına bir alt
  koleksiyon (`M1`, `M2` …), niş çerçevesi üst koleksiyonda.
- `Live_Preview` — canlı güncelleme buraya kurar (`Live_` önekiyle), `Designed_Cabinet`'a
  dokunmaz.
- `Cut_Layout_Flat` · `Target_Space` · `Plan_Context` · `design_option` · `Nesting_Overlay`

### Kilit — sahne tasarımdan ayrışamaz (`LOCK_BUILT`)

Kit'in kurduğu geometri **türevdir**: tek kaynak layout JSON'u. Blender'da bir paneli
elle kaydırmak kaynağı değiştirmez; sahne sessizce tasarımdan ayrışır ve bir sonraki
`import_layout()` o kaydırmayı uyarı vermeden siler. Bu yüzden üretilen her şey
**kilitli doğar**: koleksiyonda `hide_select`, objede `hide_select` + `lock_location`
/`lock_rotation`/`lock_scale`.

Kilit iki fabrikaya konmuştur — `_coll()` ve `_box()`. Kit'te obje/koleksiyon üreten
başka yer yok, `cut_optimizer` da bu ikisini çağırır (`Nesting_Overlay` dahil); yani
sonradan eklenen builder da kendiliğinden kilitli üretir.

| çağrı | ne yapar |
|---|---|
| `kit.lock()` | hepsini kilitle — **eski sahneleri de düzeltir** |
| `kit.unlock()` | bilerek elle oynamak için aç |
| `kit.lock_status()` | hangi koleksiyon kilitli, kilit dışında kalan obje var mı |
| `kit.LOCK_BUILT = False` | kaçış valfi: bundan sonra üretilenler kilitsiz doğar |

> Sınır: `hide_select` **viewport seçimini** engeller, Outliner'dan objeyi aktif yapıp
> Edit Mode'a girmeyi veya silmeyi değil. Kazayı keser, kararlı müdahaleyi değil.
> Ayrıca kilit ayrışmayı **önler, tespit etmez** — `unlock()` sonrası taşıma
> `layout` JSON'una geri yazılmaz.

### Adlandırma sözleşmesi (izlenebilirliğin taşıyıcısı)

Parça kimliği modül kapsamlıdır ve dış önekten bağımsızdır: `M1_Vsep_1`, `M1_Shelf_2`,
`M1_Back_1`, `M1_Door_1`, `M1_Case_L`. Sahne adı `<önek><kimlik>`, optimizasyon
çıktısında `<önek><kimlik>__<kaynak levha>`.

> Kimliği üreten tek yer `kit`tir (`sort_parts` · `module_id` · `_KIND_TAG`). Talep
> listesi ile sahneye kurma aynı sıralamayı kullanmak zorundadır; ayrışırlarsa kesim
> planı sessizce yanlış parçayı raporlar ve renk kodu tutmaz.

`deco(pid, role) -> (materyal, ad_eki)` kancası geometriyi tek builder'da tutarken renk
kodu ve `__levha` ekini dışarıdan verir — `cut_optimizer` bunu kullanır.

## 5. Koordinat ve konvansiyonlar

- **Eksenler:** X = genişlik, Z = yükseklik, Y = derinlik. Birim mm→m (`×0.001`).
- **Derinlik arkaya dayalı:** parçalar `back_plane − derinlik .. back_plane` arasında.
  Arkalık varsa `back_plane = D − back_thickness`; arkalığın kendisi
  `back_plane .. D` arasında duvara dayanır. Bu ayrım olmasa arkalık duvarın içine girerdi.
- **Kapak:** tam örtü `−door_t .. 0` (cepheden koridora taşar), gömme `0 .. door_t`.
- **Kabin duvarı** `Y = D..D+wall_t`; koridor `Y < 0`.
- Tek kaynak `kit._params(L)` — derinlik konvansiyonunu başka yerde elle yazma.

## 6. Canlı güncelleme

MCP'den (9876) **ayrı** bir kanal.

- Blender: `kit.serve(port=9877)` → yerel HTTP server + `bpy.app.timers`.
- `GET /` tasarım aracını servis eder (aynı origin → CORS yok); `POST /layout` layout alır;
  `GET /health` kuyruk durumu.
- Thread-güvenliği: server thread yalnız kuyruğa yazar; timer (ana thread) kuyruğu
  boşaltıp **en son** payload'ı uygular (ara haller atlanır).
- Hedef `Live_Preview` koleksiyonu, `Live_` öneki — `Designed_Cabinet` korunur.
- HTML'de "Canlı" toggle; her değişiklik ~80 ms debounce ile POST edilir.
- **Gelen layout saklanır**, yalnız geometriye çevrilip atılmaz: `kit.live_layout()`
  ekrandaki tasarımın son halini dict olarak döndürür, `kit.live_stamp()` ne zaman
  geldiğini. Ayrıca her uygulamada `live_layout.json`'a yazılır → modül reload'u,
  tarayıcının kapanması ya da Blender'ın yeniden başlaması tasarımı düşürmez.
  Kesim optimizasyonunun varsayılan kaynağı budur (bkz. §7): "gördüğün şeyi optimize et"
  için ayrıca dosya export etmen gerekmez.
- ⚠️ **`live_layout.json` düz layout DEĞİL, sarmalayıcıdır:**
  `{"type": "live_layout_cache", "at": ..., "layout": {...}}`. `kit.live_layout()` bunu
  açar; `kit.load_layout()` **açmaz** — o dosyayı doğrudan `import_layout(path=...)`'a
  verirsen `modules[]` görünmez, v1–v3 düz-liste yoluna düşülür ve **hata vermeden**
  neredeyse boş bir dolap kurulur. Canlı tasarıma daima `live_layout()` /
  `opt.resolve_layout("live")` üzerinden eriş.
- **Kanal durumu tek adresten:** `kit.live_status()` → port, server/timer canlı mı,
  kuyrukta kaç payload, son gelen tasarım. "Blender'a bir şey gelmiyor" bununla teşhis edilir.
- Server/kuyruk durumu modül global'lerinde değil, `bpy.app.driver_namespace` içindeki
  ortak sözlükte tutulur — `importlib.reload` bunları sıfırlamasın diye (aşağıdaki tuzak).
- Sınırlar: claude.ai Artifact'ten çalışmaz (CSP); her uygulama bir `undo_push` ekler.

### Tuzak — reload öksüz server bırakır

`importlib.reload(kit)` modül global'lerini tazeler ama **çalışan thread'i ve timer'ı
öldürmez**. Durum modülde tutulsaydı yeni örnek eski server'ı ne görebilir ne
durdurabilirdi; `allow_reuse_address` açıkken ikinci server aynı porta **sessizce**
bağlanır ve POST'lar hangi listener'a düşerse oraya gider — tarayıcı `{"ok":true}` alır,
Blender'a hiçbir şey ulaşmaz. İki önlem birlikte:

- ortak durum sözlüğü (kuyruk tek nesne; `stop_serve()` eski httpd/timer'ı bulup kapatır),
- `allow_reuse_address = False` → aynı hata sessizlik yerine "port kullanımda" der,
- `_sweep_orphans()` — `serve()` her başlangıçta gc'de porta oturmuş **erişilemeyen**
  server ve `_drain_inbox` timer'larını bulup kapatır. Ortak sözlük bundan sonrası için
  yeterli; süpürme, durumu kendi global'lerinde tutan **önceki sürümlerden** kalan
  kalıntılar için gerekli — onlara referans yoktur, `stop_serve` göremez.

`serve()` zaten önce `stop_serve()` + süpürme yapar, yani reload'dan sonra doğrudan
çağrılabilir. Teşhiste `kit.live_status()["listeners"]` **1 olmalı**; büyükse porta
öksüz bir dinleyici oturmuş, POST'ların bir kısmı ona düşüyor demektir.

## 7. Kesim optimizasyonu — `cut_optimizer.py` + `nesting.py`

Bir tasarımı alır, **elde fiilen bulunan** levhalarla en az fire ve en az kesimle nasıl
üretileceğini hesaplar; sonucu `design_option` koleksiyonunda kurar ve `DESIGN_OPTION.md`
raporunu yazar.

- **Stok tek kaynağı `raw_parts_inventory.json`** — koda ya da sahneye gömülü değil.
  `load_stock()` dosyadan okur (varsayılan), `read_stock()` sahneden, `save_stock()`
  sahneyi dosyaya yazar. Bu yüzden `optimize()` **Blender olmadan** koşturulabilir.
- `nesting.py` hiçbir şey import etmez (**bpy'siz**) — bu bilinçli: kesim koordinatları
  tek kaynaktan (`rects()`) hem Blender overlay'ine hem rapora hem ileride SVG/DXF'e
  gider. İçine `import bpy` girerse bu özellik ölür. `validate()` çakışma/sınır taşması
  döndürür; en ucuz regresyon testi budur.
- Talep listesi `kit.demand_list()`'ten gelir: dikey/yatay **ve** arkalık, kapak,
  **modül gövde panelleri** — hepsi levhadan çıkan gerçek parçalardır.
- **Kısıt/serbestlik:** sert → parça derinliği, raf z-seviyeleri, raf boyları, gövde ve
  arkalık/kapak boyları. Serbest → yalnız dikey boyu (`tol_hi`, ±%20) ve kalınlık ikamesi
  (`thk_tol_mm`, şu an fiilen kısıt değil). Dikeyin üst sınırı **modülün yüksekliği**,
  alt sınırı üstüne oturan en yüksek rafın yüzü (raf boşta kalmasın).
- **Renk kodu:** `design_option` ve `Nesting_Overlay` aynı kaynak-levha rengini paylaşır;
  obje adı `__<levha>` ile biter. **Ham stok (`Raw_Flat_Manual`) boyanmaz** — envanterin
  sahnedeki karşılığıdır, bir koşunun çıktısı değil; boyanınca birden fazla seçenek
  denerken hangi lejantın geçerli olduğu belirsizleşir ve özgün malzemesi kaybolur.
  Hangi parçanın hangi levhadan çıktığını `Nesting_Overlay` zaten doğrudan gösterir
  (parçalar ham levhanın üstünde, gerçek kesim konumunda). `color_stock()` deprecated;
  geri alma `uncolor_stock()`.
- `fixtures` (envanter dosyasında) — "stoktaki şu levha zaten bu ölçüde bitmiş bir
  kapak/çekmece", yani ön-atama. `load_fixtures()` ile okunur; **eşleştirme mantığı henüz
  bağlanmadı.**

### Kaynak seçimi — `resolve_layout`

Kesim planının "hangi tasarım" sorusuna **tek** yanıtı olsun diye tüm girişler buradan
geçer: `"auto"` (varsayılan — canlı tasarım varsa o, yoksa `panel_layout.json`),
`"live"` (yalnız ekrandaki), dosya yolu, ya da doğrudan dict. Seçilen kaynağın etiketi
(`live@2026-08-05 15:38:41` gibi) koşu manifestine yazılır.

### Koşu arşivi — `runs/<damga>/`

Her `opt.run()` bir klasöre yazılır. **Asıl kayıt burasıdır; sahnedeki geometri
uçucudur** (sonraki koşu üstüne yazar). Dört dosya — iki girdi, iki çıktı:

| Dosya | Yön | İçerik |
|---|---|---|
| `raw_html_output_<damga>.json` | girdi | tasarım aracının ürettiği layout, olduğu gibi |
| `run_<damga>.json` | girdi | `cfg` (kerf/tolerans) + **stok anlık görüntüsü** + özet + dosya listesi |
| `design_option_<damga>.json` | çıktı | optimize edilmiş layout + talep + parça↔levha eşleşmesi |
| `nesting_<damga>.json` | çıktı | levha içi yerleşim: şerit, dikdörtgen, artık, kesim sayıları |

Rapor da (`DESIGN_OPTION_<damga>.md`) aynı klasöre düşer; proje kökündeki
`DESIGN_OPTION.md` "en son koşu" olarak tazelenir. `runs/latest.json` en son koşuyu
işaret eder (klasör listelemeden bulunur).

**Neden `run_...` şart:** envanter parça kesildikçe değişir, `cfg` de sonucu değiştirir.
Tasarım + plan ikilisi tek başına "bu plan neden böyle çıktı" sorusunu yanıtlayamaz —
hangi stoktan, hangi toleranslarla kesildiği yazılmazsa koşu ne doğrulanabilir ne de
başka bir koşuyla karşılaştırılabilir. `demand` ayrı dosya değil: `raw`dan
`kit.demand_list()` ile birebir yeniden üretilir (yine de design_option içine yazılır).

```python
import cut_optimizer as opt
opt.run()                         # canlı tasarım → arşiv + design_option + renk kodu + rapor
opt.run(source="panel_layout.json")   # kaydedilmiş tasarım
opt.optimize()                    # yalnız hesap (Blender gerekmez)
opt.list_runs()                   # arşivdeki koşular, yeniden eskiye
opt.load_run()                    # en son koşuyu geri oku (damga verilebilir)
opt.save_stock(opt.read_stock())  # sahnedeki stoku envanter dosyasına yaz
```

## 8. Kritik tuzak — `undo_push`

`bpy.data.objects.new` + `collection.objects.link` ile yaratılan objeler, işlem **bir undo
adımına yazılmazsa** bir sonraki `execute_blender_code` çağrısında **kaybolur** (mesh'ler
öksüz kalır, obje sayısı 0'a düşer). Her üretici/yıkıcı işlemin sonunda
`bpy.ops.ed.undo_push(message=...)`. Kit bunu tüm metodlarında zaten yapar.

## 9. Tipik akış

1. Tasarım aracını aç (`kit.serve()` sonrası `http://localhost:9877/`).
2. Niş ölçülerini gir → **Modül ekle** → modüle gir (çift tık) → ayraç/raf/arkalık/kapak.
3. "Canlı"yı işaretle → değişiklikler `Live_Preview`'a düşer ve layout kit'te saklanır.
4. Bağlam: `kit.build_context()` + `kit.build_plan()` (niş sınırı, duvarlar, kapı boşlukları).
5. Kesim planı: `opt.run()` → **`runs/<damga>/`** (kalıcı kayıt) + `design_option`,
   `Nesting_Overlay`, stok renk kodu, `DESIGN_OPTION.md`.
6. Beğenilen tasarımı kalıcılaştır: **JSON indir** → `panel_layout.json` →
   `kit.import_layout()` (`Designed_Cabinet`, canlı önizlemeden ayrı durur).

Adım 5 için ayrıca dosya export etmeye gerek yok — `opt.run()` varsayılan olarak
ekrandaki canlı tasarımı alır ve girdisini arşive kendisi yazar.

Adımların çoğu Blender içinden, kod yazmadan da yapılabilir → §10.

## 10. Panel arayüzü — `blender_snippets/` (Param Runner paketi)

Kit fonksiyonlarını Blender'ın N-kenar çubuğunda **parametrik düğmelere** çevirir:
3D görünüm → `N` → **Param** sekmesi.

**Param Runner** ayrı bir repodadır (`F:\PROGRAMCILIK\blenderParamRunner`) ve
**jeneriktir** — bu projeyi bilmez. Bağ tek yönlü kurulur: `blender_snippets/_pack.py`
kendi `sys_path`'ini `__file__`'dan türetip bildirir, eklenti de onu `sys.path`'e ekler.

> Eklentinin içine `import blender_cabinet_kit` girerse tasarım bozulmuş demektir.
> Projeye özgü her şey bu klasörde kalır.

| Snippet | Panelde | Not |
|---|---|---|
| `cabinet.import_layout` | Dolap → Planı İçe Aktar | Kaynak: Otomatik / Canlı tasarım / Dosyadan |
| `cabinet.clear_scene` | Dolap → Her Şeyi Sil | Onay kutusu işaretlenmeden çalışmaz |

İki tasarım kararı:

- **Kaynak çözümlemesi `opt.resolve_layout`'a devredilir**, kopyalanmaz. "Hangi tasarım
  kuruluyor" sorusunun tek cevabı olmalı; panel kendi çözümünü yazsaydı aynı düğmeyle
  *kurulan* dolap ile *optimize edilen* dolap sessizce ayrışabilirdi.
- **Yıkıcı işlemin emniyeti snippet'in içindedir.** Param Runner'ın operatörü yalnız
  `execute()` tanımlar (`invoke()` yok) → **onay diyaloğu yoktur**, düğmeye basıldığı an
  çalışır. Bu yüzden `clear_scene` bir onay kutusu ister ve iş bitince kendini kapatır;
  `import_layout`'ta `clear` varsayılanı kit'te `True` iken UI'da bilerek `False`.

Kurulum ve döngü: Tercihler → Eklentiler → Param Runner → *Snippet Klasörü Ekle* →
bu klasör. Sonrası: snippet dosyasını düzenle → panelde **Yeniden Yükle** → dene.
Bulgular ve kapatılmış maddeler: [`blender_snippets/NOTES.md`](blender_snippets/NOTES.md).
