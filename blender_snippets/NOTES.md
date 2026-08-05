# Snippet paketi — açık bulgular

Panel ilk kez kullanıldığında çıkan, henüz kapatılmamış iki konu.

## 1. `live_layout.json` "Plan dosyası" alanından seçilemez  ⚠️

İki dosya farklı biçimde ve alan dosya seçici olduğu için ikisi de seçilebiliyor:

| dosya | üst anahtarlar | `import_layout` ne yapar |
|---|---|---|
| `panel_layout.json` | `type, version, units, niche, params, verticals` (v2) | doğru kurar |
| `live_layout.json` | `type, at, layout` (**sarmalayıcı**) | `layout`'u açmaz |

`_remember_live()` canlı tasarımı `{"type": "live_layout_cache", "at": ..., "layout": ...}`
olarak yazıyor; `load_layout()` ise dosyayı olduğu gibi döndürüyor. Sarmalayıcı
seçilirse `modules[]` bulunamaz, v1–v3 düz-liste yoluna düşülür ve **hata vermeden
neredeyse boş bir dolap** kurulur. Sessiz yanlış sonuç — bu sınıf hatanın en kötüsü.

Şu an diskteki canlı tasarım: `layout.version = 4`, 7 modül
(`SAG, M4, ayna, M4-kopya, SAG1, AYNA_ALT, M4-kopya-3`).

**Çözüm yönü:** snippet'e "Kaynak" seçimi (Dosya / Ekrandaki canlı tasarım) eklenip
canlı taraf `kit.live_layout()` üzerinden okunmalı — o fonksiyon bellek boşsa zaten
`LIVE_JSON`'a düşüyor, yani sarmalayıcıyı doğru açan tek giriş kapısı o.
Ayrıca dosya yolundan gelen sarmalayıcı da tanınıp açılmalı.

## 2. Panelde etiketler kırpılıyor

N-paneli dar; `Önce sahneyi te…`, `Evet, sahnedeki h…`, `Sahneyi Tamamen…`,
`Sıralı Yeniden Adl…` kesiliyor. Tam metin tooltip'te duruyor ama düğmenin ne
yaptığı ilk bakışta okunamıyor. Etiketler kısaltılmalı, açıklama `description`'da
kalmalı.

## 3. `object.*` yerleşik örnekleri dolap parçalarında kullanılmamalı

`Sıralı Yeniden Adlandır` parça adlarını değiştirir. `AGENTS.md`: parça kimliğini
yalnız `kit` üretir — yeniden adlandırma kesim planının renk kodunu ve
izlenebilirliğini koparır. Kilit (`LOCK_BUILT`) viewport seçimini engelliyor ama
Outliner'dan seçim hâlâ mümkün. Şimdilik yalnız bir uyarı; kod değişikliği yok.
