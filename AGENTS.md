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
Özet: `panel_separator_designer.html` (tarayıcı) ile ayraçlar çizilir → `panel_layout.json`
export edilir → `blender_cabinet_kit.py` ile Blender'da kurulur (`kit.import_layout()`,
`kit.flatten()` …). Ölçüler `TARGET_SPACE` / `PLAN` sabitlerinde ve JSON'da; tek yerden değişir.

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
