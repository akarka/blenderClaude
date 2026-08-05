# AGENTS.md — Blender + Claude çalışma rehberi

Bu dosya, bu projede çalışan AI ajanları (Claude Code vb.) için bağlamı ve bu ortama
özgü tuzakları toplar. Sıfırdan keşfetmek zaman kaybı; buradan başla.

## Ortam

- **Blender**: lab.blender.org derlemesi, **sürüm 5.2**. MCP eklentisiyle bir port dinler.
- **Bağlantı**: Claude, Blender'a **`localhost:9876`** üzerinden MCP ile bağlanır.
  Bir "oturuma" değil, bu porta bağlanılır — o portu hangi Blender dinliyorsa ona iş yapılır.
  Emin değilsen bağlı örneği doğrula (dosya adı / obje sayısı sor).
- Bağlantı kalıcı değildir: her tool çağrısında yeniden bağlanılır. Blender'ı kapatıp
  açmak Claude oturumunu etkilemez; eklenti Auto Start ile ~1-2 sn'de tekrar ayağa kalkar.

## Kritik: bu Blender'da VİDEO ÇIKIŞI YOK

`scene.render.image_settings.file_format` yalnız durağan resim formatları sunar
(PNG, WEBP, EXR…). `'FFMPEG'`/`'AVI_*'` **yoktur** → enum hatası verir.

**Video üretim akışı:**
1. Blender'da PNG kare dizisi render et:
   `file_format='PNG'`, `render.filepath = <dir>/f_`, `bpy.ops.render.render(animation=True)`
   → `f_0001.png … f_0120.png`
2. Harici ffmpeg ile kodla (aşağıdaki yol).

### ffmpeg (kullanıcının verdiği yol)

```
C:\Users\ONCUOGLU\Documents\Kadir\stf\programming\ffmpeg\ffmpeg-6.1.1-essentials_build\bin\ffmpeg.exe
```

Kodlama örneği:

```bash
ffmpeg -y -framerate 24 -i "<frames>/f_%04d.png" \
  -c:v libx264 -pix_fmt yuv420p -crf 18 -movflags +faststart "export/CIKTI.mp4"
```

## Blender 5.x API tuzakları

- **Action API değişti**: `action.fcurves` **artık yok**. F-curve'lere şöyle eriş:
  `action.layers[].strips[].channelbag(slot).fcurves` (uyumlu yardımcı için önceki
  scriptlere bak). Yeni anahtar kare varsayılan olarak zaten Bezier gelir.
- **`render_viewport_to_path` tool'u** verdiğin yola değil, **Blender'ın kendi temp
  klasörüne** yazar. Dönen `filepath` değerini oku ve onu kullan.
- `execute_blender_code` **son çare**; uygun bir özel tool varsa onu tercih et.
  Operatör mü data API mi: side-effect istemiyorsan `bpy.data`, standart aksiyonlar için `bpy.ops`.
- **`undo_push` zorunlu:** `bpy.data.objects.new` + `collection.objects.link` ile yaratılan
  objeler, işlem bir undo adımına yazılmazsa **sonraki execute çağrısında kaybolur** (mesh
  öksüz kalır, obje sayısı 0). Her üretici/yıkıcı işlemin sonunda
  `bpy.ops.ed.undo_push(message=...)` çağır. `blender_cabinet_kit.py` bunu zaten yapar.

## Parametrik dolap sistemi

Bu projedeki asıl iş: nişin sağ duvarına parametrik dolap. Tam dökümantasyon → **[SYSTEM.md](SYSTEM.md)**.
Özet: `panel_separator_designer.html` (tarayıcı) ile **modüller** ve içlerindeki parçalar
çizilir → `panel_layout.json` (v4) export edilir → `blender_cabinet_kit.py` kurar
(`kit.import_layout()`, `kit.flatten()` …) → `cut_optimizer.py` kesim planını çıkarır.
Ölçüler `TARGET_SPACE` / `PLAN` sabitlerinde ve JSON'da; tek yerden değişir.

### Bu hatta özgü tuzaklar

- **Modül koordinatları YERELDİR.** `modules[].verticals[].x` modülün origin'ine göredir,
  nişe göre değil. Dünya koordinatı `modül.x + yerel`. Üst seviyedeki
  `verticals/horizontals/backs/doors` bunun dünya koordinatlı türevidir — **ikisini
  karıştırma**, `modules[]` varsa asıl kaynak odur.
- **Parça kimliğini yalnız kit üretir** (`sort_parts` · `module_id` · `_KIND_TAG`):
  `M1_Vsep_1`, `M1_Case_L` … Kesim planı bu kimlikle eşleşir ve obje adı
  `<önek><kimlik>__<kaynak levha>` buradan türer. Sıralamayı ya da adlandırmayı
  `cut_optimizer` içinde tekrar yazarsan plan sessizce yanlış parçayı raporlar,
  renk kodu da tutmaz. Talep listesi için `kit.demand_list()` kullan.
- **`nesting.py` bpy'siz kalmalı.** Hiçbir import'u yok; kesim koordinatları tek
  kaynaktan hem Blender overlay'ine hem rapora gidiyor. İçine `import bpy` girerse
  Blender'sız test edilebilirlik ölür. En ucuz regresyon: `SheetNesting` üzerinde birkaç
  yerleşim yapıp `validate()`'in boş liste döndüğünü görmek.
- **Stok sahneden değil dosyadan.** `raw_parts_inventory.json` tek kaynak;
  `load_stock()` onu okur, `optimize()` bu sayede Blender olmadan koşar. Sahneden
  tazelemek için `save_stock(read_stock())`. Stok listesini koda gömme.
- **Arkalığın iki hali var** (`autofit`): izleyen → iç kutuyu kaplar, modül zarfına
  girmez; serbest → modül sınırını tanımlar. İkisini birleştirirsen gövde toggle'ında
  modül kutusu her seferinde 2×kalınlık küçülüp salınıma girer.
- **Rafın üç uyum kipi var** (`fit`): `between` (komşu dikeylerin iç yüzleri) ·
  `full` (modülün iç kutusu) · `free` (elle). `between`/`full` raflar arkalıktaki
  "izleyen" gibi **sınırı tanımlamaz, izler** — `contentBox` onları dışlar, yoksa raf iç
  kutuya yayılır, kutu rafa göre büyür, modül şişer. Alan yoksa `free` varsayılır.
  Sebebi: snap yalnız sürükleme *sırasında* çalışır; `fitModule` sonradan parçaları
  kaydırınca artığı kimse yeniden yaslamaz, 1–18 mm'lik sapmalar böyle kalıcılaşmıştı.
- **Kit'in kurduğu her şey kilitli doğar** (`LOCK_BUILT`): koleksiyonda `hide_select`,
  objede `hide_select` + transform kilitleri. Geometri türevdir; elle kaydırmak layout
  JSON'unu değiştirmez, sahne sessizce tasarımdan ayrışır ve sonraki `import_layout()`
  onu uyarı vermeden siler. Kilit `_coll()` ve `_box()` fabrikalarında — kit'te obje
  üreten başka yer yok, `cut_optimizer` da onları çağırır. `kit.lock()` eski sahneleri
  de düzeltir, `kit.unlock()` bilerek açar, `kit.lock_status()` durumu verir.
  Sınır: `hide_select` **viewport seçimini** engeller (Outliner dahil — ölçüldü,
  `select_set(True)` sessizce etkisiz kalır), Edit Mode'a girmeyi veya silmeyi engellemez.
- **Derinlik konvansiyonu tek yerde:** `kit._params(L)` → `back_plane`. Parçalar
  `back_plane − derinlik .. back_plane`, arkalık `back_plane .. D`. Başka yerde elle
  `D − x` yazma; arkalıklı layout'ta işaret hatası duvarın içine taşırır.
- **Reload öksüz server bırakır.** `importlib.reload(kit)` thread'i ve timer'ı öldürmez;
  `allow_reuse_address` açıkken ikinci server aynı porta sessizce bağlanır ve POST'lar
  ölü modülün kuyruğuna düşer — tarayıcı `{"ok":true}` alır, Blender'a hiçbir şey gelmez.
  Bu yüzden kanal durumu `bpy.app.driver_namespace` içindeki ortak sözlükte ve
  `allow_reuse_address=False`. `serve()` zaten `stop_serve()` çağırır; reload'dan sonra
  doğrudan çağrılabilir; `_sweep_orphans()` gc'de porta oturmuş erişilemeyen server ve
  `_drain_inbox` timer'larını da kapatır (önceki sürümlerden kalanlar için).
  Şüphelenince **önce `kit.live_status()`** — `listeners` **1 olmalı**, ayrıca port,
  timer, kuyruk ve son gelen tasarım oradadır. Kanalı yıkıcı olmadan sınamak için:
  timer'ı durdur → sonda payload POST et → kuyrukta gör → kuyruğu boşalt → timer'ı geri
  al (böylece `Live_Preview` geometrisine dokunulmaz).
- **Canlı tasarım kazınmaz, saklanır.** `kit.live_layout()` ekrandaki layout'un son halini
  verir (`live_layout.json`'a da yazılır). Tarayıcının textarea'sından JSON okumak çözüm
  değil — kaynak tek olmalı, ayrıca hangi sekmenin güncel olduğunu bilemezsin.
- **`live_layout.json` düz layout değil, sarmalayıcıdır** (`{type, at, layout}`).
  `live_layout()` açar, `load_layout()` **açmaz** → dosyayı doğrudan `import_layout(path=…)`
  'a verirsen `modules[]` görünmez, v1–v3 yoluna düşülür ve **hata vermeden** neredeyse boş
  bir dolap kurulur. Sessiz yanlış sonuç. Kaynak seçimi için `opt.resolve_layout()` kullan —
  "hangi tasarım" sorusunun tek kapısı odur; kendi çözümünü yazma.
- **Panel arayüzü ayrı repodaki jenerik bir eklentidir.** `blender_snippets/` bu projeye
  ait snippet paketidir; Param Runner (`F:\PROGRAMCILIK\blenderParamRunner`) onu yalnız
  `_pack.py`'nin bildirdiği `sys_path` üzerinden görür. Eklentinin içine
  `import blender_cabinet_kit` **girmeyecek**. Ayrıca eklentinin operatörü yalnız
  `execute()` tanımlar → **onay diyaloğu yoktur**; yıkıcı bir snippet'in emniyeti
  kendi içinde olmak zorunda (bkz. `clear_scene.py`).
- **Her `opt.run()` bir koşu klasörü yazar** (`runs/<damga>/`): raw girdi, cfg+stok
  manifesti, design_option, nesting. Sahnedeki geometri uçucudur (sonraki koşu üstüne
  yazar) — kalıcı kayıt arşivdir. Stok anlık görüntüsünü atlama: envanter kesildikçe
  değişir, onsuz plan sonradan doğrulanamaz.

## 3D metin animasyonu deseni (bu projede yerleşik workflow)

1. `bpy.data.curves.new(type='FONT')`, `body`, **Arial Bold** yükle
   (`C:\Windows\Fonts\arialbd.ttf`), `align_x/y='CENTER'`.
2. `extrude` (derinlik) ve küçük `bevel_depth`. İnce extrusion'da bevel'i de küçült,
   yoksa harfleri yuvarlayıp bozar.
3. **Metni 90° X'te döndür** (`rotation_euler=(radians(90),0,0)`): FONT objesi varsayılan
   olarak **yere yatık** oluşur (yükseklik Y'de, extrude Z'de). 90° döndürünce dik durur
   ve **-Y'deki kameraya bakar**. Zemini `-yükseklik/2` civarına koy.
4. Kamera: bir Empty hedefe **TRACK_TO** constraint; kamera ve hedefin `location`'ını
   anahtar karele. Tipik kurgu: ilk harfte yakın plan → son harfe pan → geri çekilip
   tüm yazıyı ortala → sabit tut ve bitir.
5. EEVEE, 1280×720, 24 fps. Geniş/uzun metinde son "ortala" karesi doğal olarak uzak olur.

## Davranış

- Sahneyi **yıkıcı biçimde değiştirmeden önce incele**; "her şeyi sil" gibi taleplerde
  kapsamı netleştir (sadece üretilen mi, tüm sahne mi).
- Mevcut yapı ve isimlendirmeye saygı göster; yeni işleri ayrı bir koleksiyonda topla.
