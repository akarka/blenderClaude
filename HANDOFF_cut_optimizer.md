# Handoff — `cut_optimizer`'ı modüler layout'a (v4) uyarlama

**Kime:** `feat/module-designer` hattını tasarlayan session.
**Ne:** `feat/cut-optimizer` dalındaki kesim optimizasyonunu, modül tabanlı yeni
layout şemasına ve yeniden yapılandırılmış `blender_cabinet_kit`'e taşımak.

## 1. Dalların durumu

```
323a71b (kök)
├── c12a5e0 … bcba31d   feat/cut-optimizer   ← senkron (origin ile aynı)
└── d9fd581 master      … 498125e            feat/module-designer  (master'dan 5 commit ileri)
```

`master` = `d9fd581`. İki hat da `blender_cabinet_kit.py`'yi ağır değiştirdi ve
hiç birleşmedi. `feat/cut-optimizer`'da push edilmemiş iş **yok** — güvenle
üzerine rebase/merge edilebilir.

Optimizasyon tarafındaki dosyalar (yalnız `feat/cut-optimizer`'da var):

| Dosya | Ne yapar |
|---|---|
| `nesting.py` | **bpy'siz.** Bir levhanın 2B yerleşim muhasebesi: iki aşamalı guillotine (yarma → ebatlama), kesim sayımı, fire/artık alanı, `validate()` |
| `cut_optimizer.py` | Hangi parça hangi levhaya (sezgisel), `design_option` koleksiyonunu kurma, renk kodu, `Nesting_Overlay`, `DESIGN_OPTION.md` raporu |

## 2. İyi haber: kit API'si uyumlu

`cut_optimizer.py` kit'ten yalnız şunları kullanıyor — **hepsi module-designer'da
uyumlu imzayla duruyor**, import kırılmıyor:

```
MM  PROJECT_DIR  _box  _coll  _flat_mat  _undo  _wood  load_layout
```

`_box` birebir aynı. `_coll` yalnız `parent=None` eklemiş (geriye uyumlu).
`nesting.py` kit'e hiç dokunmuyor, olduğu gibi taşınır.

## 3. Kapatılması gereken üç boşluk

### A. module-designer'da silinmiş fonksiyonlar

`feat/cut-optimizer`'da var, `feat/module-designer`'da yok:

```
compartments  find_compartment  back_range  front_range  _back_heights
build_backs   build_mirror      build_fixtures  build_extras
```

Bunları `cut_optimizer` **çağırmıyor** (yani optimizer bunlar olmadan da çalışır),
ama ayna/kapak/arkalık geometrisi ve `FIXTURES` tablosu buralarda. Birleştirmede
kararın: modül sistemi bunların yerini alıyorsa sil, almıyorsa geri koy.
`FIXTURES` (ham stoktan devşirilen 4 kapak/çekmece, `group_*` kaynak adıyla)
modül şemasında doğrudan karşılığı olmayan tek veri — kaybolmasın.

### B. `read_demand()` `modules` dizisini görmüyor — **asıl iş bu**

`cut_optimizer.read_demand()` yalnız üst seviye `L["verticals"]` / `L["horizontals"]`
okuyor. Modüler layout'ta bunlar boş → optimizer **sıfır parça** bulur, sessizce
boş plan üretir. Gezinmenin `kit._build_module`'un yaptığı gibi modülleri dolaşması
ve yerel koordinatı dünyaya çevirmesi gerekiyor.

Üç detay atlanmasın:

1. **Parça adları kit ile birebir aynı olmalı.** `kit._build_parts` `"%sVsep_%d" % (pfx, i)`
   üretiyor (`pfx = <modül koleksiyon adı>_`). `cut_optimizer`'ın `read_demand`/`_apply`/`_build`
   üçlüsü hâlâ global `"Vsep_%d"` varsayıyor. Bu adlar **izlenebilirliğin taşıyıcısı**:
   obje adı `<prefix>_<parça>__<kaynak levha>` ve `Raw_Flat_Manual` / `design_option` /
   `Nesting_Overlay` üçlüsü aynı renk kodunu bu eşleşmeden alıyor. Adlandırma ayrışırsa
   renk kodu ve rapor sessizce yanlış olur.

2. **`max_len` artık niş yüksekliği değil.** `read_demand` dikeyler için
   `max_len = H - z0` yazıyor (`H` = niş yüksekliği). Bu, "tam boy şerit yakalamak için
   dikeyi ±%20 uzat" serbestliğinin üst sınırı. Modüler layout'ta dikey **modül
   yereli**, dolayısıyla sınır modülün kendi yüksekliği (`m["h"]`) olmalı — yoksa
   optimizer dikeyi modülün dışına taşırır.

3. **Derinlik konvansiyonu değişti.** `cut_optimizer._build` parçayı `D - depth .. D`
   arasına koyuyor; module-designer `back_plane - depth .. back_plane` kullanıyor
   (`back_plane = params.back_plane`, yoksa `D`). Arkalığı olan bir layout'ta optimizer
   geometrisi arkalık kalınlığı kadar kayar. `kit._params(L)` zaten bu çözümü yapıyor,
   `cut_optimizer` de oradan okumalı.

### C. `backs` / `doors` artık birinci sınıf parça

module-designer layout'u `backs` ve `doors` listeleri taşıyor. Bunlar da levhadan
çıkacaksa `read_demand`'in onlar için de talep üretmesi lazım (yeni `role` değerleri).
Dikkat: `CFG["grow_roles"] = ("vertical",)` — yalnız dikeyler esneyebilir. Arkalık ve
kapak **esnememeli**, aksi hâlde optimizer kapağı %20 büyütüp modüle sığmaz hâle getirir.
`nesting.py`'nin şerit modeli geniş panelleri zaten kaldırıyor (şerit genişliği = parça
derinliği), ayrı bir yerleşim algoritması gerekmiyor.

## 4. Mimari öneri: paralel builder'ı tekilleştir

`cut_optimizer._build()` şu an `kit.import_layout`'un kutu yerleştirme mantığını
**ikinci kez** yazıyor. İki hat ıraksadığı için bu kopya bugün zaten geride kaldı;
modüller eklenince üçüncü kez ıraksayacak.

Temiz çözüm: `kit._build_parts` / `kit._build_module`'un `mat` parametresi materyal
**ya da** `f(part_id) -> material` çağrılabiliri kabul etsin. O zaman `cut_optimizer`
kendi builder'ını tamamen silip kit'i renk-kodu hook'uyla çağırabilir; geometri tek
yerden gelir, `design_option` ile `Designed_Cabinet` bir daha ayrışamaz.

## 5. Dokunma

- **`nesting.py` bpy'siz kalmalı.** Blender'sız test edilebilmesi bilinçli — kesim
  koordinatları tek kaynaktan (`rects()`) hem Blender overlay'ine hem rapora hem
  ileride SVG/DXF'e gidecek. İçine `import bpy` girerse bu özellik ölür.
- **Kısıt/serbestlik ayrımı.** Sert: parça derinliği, raf z-seviyeleri, raf boyları.
  Serbest: yalnız dikey boyu (`tol_hi`, ±%20) ve kalınlık ikamesi
  (`thk_tol_mm=999` → şu an fiilen kısıt değil). Bu ayrım `DESIGN_OPTION.md`
  raporunda kullanıcıya taahhüt olarak yazılıyor; değiştirilecekse rapor metni de
  değişmeli.

## 6. Doğrulama

`nesting.py` bpy'siz olduğu için Blender'sız koşulabilir; `SheetNesting` üzerinde
birkaç yerleşim yapıp `validate()`'in boş liste döndüğünü (çakışma/sınır taşması yok)
görmek en ucuz regresyon testi.

Blender tarafında uçtan uca: `opt.run()` → dönen `nesting.errors` boş olmalı,
`missing` beklenen parçalardan uzun olmamalı, `design_option` obje sayısı layout'taki
parça sayısıyla tutmalı.

## 7. Bilinen açık (bu handoff'un konusu değil, ama kayda geçsin)

`cut_optimizer._apply()` dikeyi kısaltabiliyor (`tol_hi` iki yönlü) ama o dikeye oturan
rafların hâlâ destekli olduğunu denetlemiyor — `z1` bir rafın `z`'sinin altına inerse
raf boşlukta kalır. Pratikte tetiklenmiyor (kademe 1 `max(cands, key=length)` ile en uzun
şeridi seçtiği için hep uzatma çıkıyor), ama kısıt kodda yok. Modüllere geçerken
`max_len` zaten elden geçecek; alt sınır kontrolünü de o sırada eklemek ucuza gelir.
