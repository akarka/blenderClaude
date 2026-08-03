# DESIGN_OPTION.md — stok kısıtlı üretim seçeneği

`cut_optimizer.run()` çıktısı. Kaynak tasarım → `panel_layout.json`, stok → `Raw_Flat_Manual` (bkz. [PARTS_INVENTORY.md](PARTS_INVENTORY.md)).
Geometri Blender'da **`design_option`** koleksiyonunda.

## Özet

| Ölçüt | Değer |
|---|---|
| Parça sayısı | 20 |
| Tam boy (ebatlama kesimi yok) | 4 |
| Yarma (rip) kesimi | 12 |
| Ebatlama (cross) kesimi | 16 |
| **Toplam kesim** | **28** |
| Parça alanı | 4.823 m² |
| Fire | 0.900 m² |
| Yeniden kullanılabilir artık | 2.146 m² |
| Kullanılan levha | 9 (group_10, group_12, group_29, group_35, group_5, group_51, group_7, group_8, group_9) |
| Karşılanamayan parça | 0 |

## Parça eşleşmeleri

| Parça | Rol | Tasarım (mm) | Kesilen (mm) | Sapma | Derinlik | Kalınlık | Yöntem |
|---|---|---|---|---|---|---|---|
| Shelf_15 | horizontal | 1896 | 1896 | — | 150 | 20 | ebatlanır |
| Shelf_13 | horizontal | 1066 | 1066 | — | 300 | 15 | ebatlanır |
| Shelf_1 | horizontal | 740 | 740 | — | 10 | 20 | ebatlanır |
| Shelf_11 | horizontal | 740 | 740 | — | 10 | 20 | ebatlanır |
| Shelf_3 | horizontal | 670 | 670 | — | 300 | 15 | ebatlanır |
| Shelf_8 | horizontal | 670 | 670 | — | 300 | 20 | ebatlanır |
| Shelf_14 | horizontal | 670 | 670 | — | 300 | 20 | ebatlanır |
| Shelf_7 | horizontal | 532 | 532 | — | 300 | 20 | ebatlanır |
| Shelf_2 | horizontal | 531 | 531 | — | 300 | 18 | ebatlanır |
| Shelf_4 | horizontal | 531 | 531 | — | 300 | 18 | ebatlanır |
| Shelf_10 | horizontal | 531 | 531 | — | 300 | 20 | ebatlanır |
| Shelf_5 | horizontal | 432 | 432 | — | 300 | 15 | ebatlanır |
| Shelf_6 | horizontal | 432 | 432 | — | 300 | 20 | ebatlanır |
| Shelf_9 | horizontal | 432 | 432 | — | 300 | 20 | ebatlanır |
| Shelf_12 | horizontal | 432 | 432 | — | 300 | 20 | ebatlanır |
| Vsep_5 | vertical | 2000 | 2025 | +1.2% | 300 | 20 | TAM BOY |
| Vsep_1 | vertical | 1746 | 2025 | +16.0% | 300 | 20 | TAM BOY |
| Vsep_2 | vertical | 1746 | 2025 | +16.0% | 300 | 20 | TAM BOY |
| Vsep_4 | vertical | 1743 | 2025 | +16.2% | 300 | 20 | TAM BOY |
| Vsep_3 | vertical | 1536 | 1536 | — | 10 | 20 | ebatlanır |

## Kaynak levha → parçalar (renk kodu)

Blender'da `design_option` parçası ile `Raw_Flat_Manual`'daki kaynak levhası **aynı renktedir**; obje adı `<prefix>_<parça>__<levha>`. Kullanılmayan levhalar gri.

| Ham levha | Çıkan parçalar | Adet |
|---|---|---|
| group_10 | Vsep_4 | 1 |
| group_12 | Shelf_15 | 1 |
| group_29 | Shelf_2, Shelf_4 | 2 |
| group_35 | Shelf_12 | 1 |
| group_5 | Shelf_14, Shelf_7, Shelf_8 | 3 |
| group_51 | Shelf_13, Shelf_3, Shelf_5 | 3 |
| group_7 | Shelf_1, Shelf_11, Vsep_3 | 3 |
| group_8 | Vsep_1, Vsep_2, Vsep_5 | 3 |
| group_9 | Shelf_10, Shelf_6, Shelf_9 | 3 |

## Kısıtlar

- Derinlik (dolap eni) ve raf z-seviyeleri **değiştirilmedi**.
- Yatay raf boyları ayraç aralıklarından gelir → sabit.
- Yalnız dikey ayraçlar tam boy stok için ±20% uzatıldı (niş yüksekliği aşılmadı).
- Kalınlık **kısıt değil** (serbest ikame) — kullanılan gerçek kalınlık yukarıdaki tabloda. Sıkılaştırmak için `CFG["thk_tol_mm"]=2.0`.
