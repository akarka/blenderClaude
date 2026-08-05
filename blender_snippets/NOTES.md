# Snippet paketi — bulgular

## Açık

Yok.

---

## Kapatıldı

### `object.*` yerleşik örnekleri dolap parçalarını bozabilir mi ✔ (hayır)

Endişe: `Sıralı Yeniden Adlandır` parça adlarını değiştirir; `AGENTS.md`'ye göre
parça kimliğini yalnız `kit` üretir, yeniden adlandırma kesim planının renk kodunu
ve izlenebilirliğini koparır.

Ölçüldü — endişe fazla güçlü yazılmıştı. Snippet `ctx.selected_objects` üzerinde
çalışıyor ve kilitli obje **seçilemiyor**: `select_set(True)` istisna atmıyor ama
sessizce etkisiz kalıyor, obje `selected_objects` listesine girmiyor. Outliner
tıklaması da bu yola çıktığı için oradan da seçilemez.

Kalan gerçek risk yalnız `kit.unlock()` sonrasıdır. Ayrıca kilitli obje **aktif**
yapılabiliyor (`view_layer.objects.active` kabul ediyor) — yani Edit Mode deliği
duruyor; bu zaten `SYSTEM.md`'de kilidin sınırı olarak yazılı.

Kod değişikliği gerekmedi.

### `live_layout.json` "Plan dosyası" alanından seçilince boş dolap kuruyordu ✔

İki dosya farklı biçimde, alan ise dosya seçici olduğu için ikisi de seçilebiliyordu:

| dosya | üst anahtarlar |
|---|---|
| `panel_layout.json` | `type, version, units, niche, params, verticals` (v2, düz layout) |
| `live_layout.json` | `type, at, layout` (**sarmalayıcı**) |

`_remember_live()` canlı tasarımı `{"type": "live_layout_cache", "at": ..., "layout": ...}`
olarak yazıyor. `kit.live_layout()` bunu açıyor, ama dosya yolundan geçen
`kit.load_layout()` açmıyordu → `modules[]` görünmez, v1–v3 düz-liste yoluna
düşülür, **hata vermeden** neredeyse boş bir dolap kurulurdu. Sessiz yanlış sonuç.

**Çözüm:** `import_layout.py`'ye "Kaynak" seçimi (Otomatik / Canlı tasarım /
Dosyadan) eklendi ve çözümleme `cut_optimizer.resolve_layout`'a devredildi — "hangi
tasarım kuruluyor" sorusunun bu repoda tek cevabı o. Ayrıca dosya yolundan gelen
sarmalayıcı `_unwrap()` ile açılıyor.

Doğrulandı (sahneye dokunmadan):

| Kaynak | etiket | sürüm | modül |
|---|---|---|---|
| Otomatik | `live@2026-08-05 20:37:34` | 4 | 7 |
| Canlı tasarım | `live@2026-08-05 20:37:34` | 4 | 7 |
| Dosyadan → `live_layout.json` | sarmalayıcı açıldı | 4 | 7 |
| Dosyadan → `panel_layout.json` | — | 2 | 0 |

### Panelde etiketler kırpılıyordu ✔

N-paneli dar; `Önce sahneyi te…`, `Evet, sahnedeki h…`, `Sahneyi Tamamen…`
kesiliyordu. Etiketler kısaltıldı, tam metin `description`'da (tooltip) kaldı:
`Sahneyi sil`, `Hedef hacmi`, `Plan bağlamı`, `Onaylıyorum`, `Her Şeyi Sil`.
