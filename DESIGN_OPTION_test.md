# DESIGN_OPTION_test.md — stok kısıtlı üretim seçeneği

`cut_optimizer.run()` çıktısı. Kaynak tasarım → `panel_layout test.json`, stok → `Raw_Flat_Manual` (bkz. [PARTS_INVENTORY.md](PARTS_INVENTORY.md)).
Geometri Blender'da **`design_option_test`** koleksiyonunda.

## Özet

| Ölçüt | Değer |
|---|---|
| Parça sayısı | 7 |
| Tam boy (ebatlama kesimi yok) | 7 |
| Yarma (rip) kesimi | 4 |
| Ebatlama (cross) kesimi | 0 |
| **Toplam kesim** | **4** |
| Parça alanı | 4.252 m² |
| Fire | 0.334 m² |
| Yeniden kullanılabilir artık | 0.000 m² |
| Kullanılan levha | 3 (group_10, group_12, group_8) |
| Karşılanamayan parça | 3 |

## Parça eşleşmeleri

| Parça | Rol | Tasarım (mm) | Kesilen (mm) | Sapma | Derinlik | Kalınlık | Yöntem |
|---|---|---|---|---|---|---|---|
| Vsep_1 | vertical | 2400 | 2025 | -15.6% | 300 | 20 | TAM BOY |
| Vsep_2 | vertical | 2400 | 2025 | -15.6% | 300 | 20 | TAM BOY |
| Vsep_3 | vertical | 2400 | 2025 | -15.6% | 300 | 20 | TAM BOY |
| Vsep_4 | vertical | 2400 | 2025 | -15.6% | 300 | 20 | TAM BOY |
| Vsep_5 | vertical | 2400 | 2025 | -15.6% | 300 | 20 | TAM BOY |
| Vsep_6 | vertical | 2400 | 2025 | -15.6% | 300 | 20 | TAM BOY |
| Vsep_7 | vertical | 2400 | 2025 | -15.6% | 300 | 20 | TAM BOY |

## Stoktan karşılanamayan

| Parça | Gerekli (mm) | Derinlik | Kalınlık |
|---|---|---|---|
| Shelf_1 | 3100 | 300 | 18 |
| Shelf_2 | 3100 | 300 | 18 |
| Shelf_3 | 3100 | 300 | 18 |

## Kaynak levha → parçalar (renk kodu)

Blender'da `design_option_test` parçası ile `Raw_Flat_Manual`'daki kaynak levhası **aynı renktedir**; obje adı `<prefix>_<parça>__<levha>`. Kullanılmayan levhalar gri.

| Ham levha | Çıkan parçalar | Adet |
|---|---|---|
| group_10 | Vsep_7 | 1 |
| group_12 | Vsep_4, Vsep_5, Vsep_6 | 3 |
| group_8 | Vsep_1, Vsep_2, Vsep_3 | 3 |

## Kısıtlar

- Derinlik (dolap eni) ve raf z-seviyeleri **değiştirilmedi**.
- Yatay raf boyları ayraç aralıklarından gelir → sabit.
- Yalnız dikey ayraçlar tam boy stok için ±20% uzatıldı (niş yüksekliği aşılmadı).
- Kalınlık **kısıt değil** (serbest ikame) — kullanılan gerçek kalınlık yukarıdaki tabloda. Sıkılaştırmak için `CFG["thk_tol_mm"]=2.0`.
