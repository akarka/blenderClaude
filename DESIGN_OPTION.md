# DESIGN_OPTION.md — stok kısıtlı üretim seçeneği

`cut_optimizer.run()` çıktısı. Kaynak tasarım → `live@2026-08-05 16:12:49`, stok → `Raw_Flat_Manual` (bkz. [PARTS_INVENTORY.md](PARTS_INVENTORY.md)).
Geometri Blender'da **`design_option`** koleksiyonunda.

## Özet

| Ölçüt | Değer |
|---|---|
| Parça sayısı | 40 |
| Tam boy (ebatlama kesimi yok) | 0 |
| Yarma (rip) kesimi | 16 |
| Ebatlama (cross) kesimi | 40 |
| **Toplam kesim** | **56** |
| Parça alanı | 8.898 m² |
| Fire | 2.158 m² |
| Yeniden kullanılabilir artık | 0.347 m² |
| Kullanılan levha | 18 (group_10, group_12, group_29, group_30, group_31, group_32, group_33, group_35, group_37, group_38, group_43, group_45, group_46, group_5, group_51, group_7, group_8, group_9) |
| Karşılanamayan parça | 4 |

## Parça eşleşmeleri

| Parça | Rol | Tasarım (mm) | Kesilen (mm) | Sapma | Derinlik | Kalınlık | Yöntem |
|---|---|---|---|---|---|---|---|
| SAG_Back_1 | back | 2016 | 2016 | — | 626 | 20 | ebatlanır |
| M4_Back_1 | back | 618 | 618 | — | 474 | 20 | ebatlanır |
| M4-kopya_Back_1 | back | 618 | 618 | — | 474 | 20 | ebatlanır |
| ayna_Case_L | case | 1800 | 1800 | — | 290 | 20 | ebatlanır |
| ayna_Case_R | case | 1800 | 1800 | — | 290 | 20 | ebatlanır |
| ayna_Case_B | case | 821 | 821 | — | 290 | 20 | ebatlanır |
| ayna_Case_T | case | 821 | 821 | — | 290 | 15 | ebatlanır |
| M4_Case_L | case | 618 | 618 | — | 290 | 20 | ebatlanır |
| M4_Case_R | case | 618 | 618 | — | 290 | 20 | ebatlanır |
| M4-kopya_Case_L | case | 618 | 618 | — | 290 | 20 | ebatlanır |
| M4-kopya_Case_R | case | 618 | 618 | — | 290 | 20 | ebatlanır |
| M4_Case_B | case | 438 | 438 | — | 290 | 15 | ebatlanır |
| M4_Case_T | case | 438 | 438 | — | 290 | 15 | ebatlanır |
| M4-kopya_Case_B | case | 438 | 438 | — | 290 | 15 | ebatlanır |
| M4-kopya_Case_T | case | 438 | 438 | — | 290 | 15 | ebatlanır |
| M4_Door_1 | door | 597 | 597 | — | 453 | 20 | ebatlanır |
| M4-kopya_Door_1 | door | 597 | 597 | — | 453 | 20 | ebatlanır |
| ayna_Shelf_1 | horizontal | 857 | 857 | — | 290 | 15 | ebatlanır |
| SOL_Shelf_6 | horizontal | 598 | 598 | — | 290 | 18 | ebatlanır |
| SAG_Shelf_1 | horizontal | 590 | 590 | — | 290 | 18 | ebatlanır |
| SAG_Shelf_2 | horizontal | 590 | 590 | — | 290 | 18 | ebatlanır |
| SAG_Shelf_3 | horizontal | 590 | 590 | — | 290 | 18 | ebatlanır |
| SAG_Shelf_4 | horizontal | 590 | 590 | — | 290 | 18 | ebatlanır |
| SAG_Shelf_5 | horizontal | 590 | 590 | — | 290 | 18 | ebatlanır |
| SAG_Shelf_6 | horizontal | 590 | 590 | — | 290 | 18 | ebatlanır |
| SOL_Shelf_1 | horizontal | 589 | 589 | — | 290 | 18 | ebatlanır |
| SOL_Shelf_2 | horizontal | 589 | 589 | — | 290 | 15 | ebatlanır |
| SOL_Shelf_3 | horizontal | 589 | 589 | — | 290 | 15 | ebatlanır |
| SOL_Shelf_4 | horizontal | 589 | 589 | — | 290 | 15 | ebatlanır |
| SOL_Shelf_5 | horizontal | 589 | 589 | — | 290 | 15 | ebatlanır |
| ayna_Shelf_2 | horizontal | 400 | 400 | — | 10 | 20 | ebatlanır |
| ayna_Shelf_7 | horizontal | 400 | 400 | — | 10 | 20 | ebatlanır |
| ayna_Shelf_3 | horizontal | 254 | 254 | — | 290 | 20 | ebatlanır |
| ayna_Shelf_5 | horizontal | 254 | 254 | — | 290 | 20 | ebatlanır |
| ayna_Shelf_4 | horizontal | 203 | 203 | — | 290 | 20 | ebatlanır |
| ayna_Shelf_6 | horizontal | 203 | 203 | — | 290 | 20 | ebatlanır |
| SAG_Vsep_1 | vertical | 1998 | 1998 | — | 290 | 20 | ebatlanır |
| SAG_Vsep_2 | vertical | 1998 | 1998 | — | 290 | 20 | ebatlanır |
| ayna_Vsep_1 | vertical | 1504 | 1504 | — | 10 | 20 | ebatlanır |
| ayna_Vsep_2 | vertical | 1504 | 1504 | — | 10 | 20 | ebatlanır |

## Stoktan karşılanamayan

| Parça | Gerekli (mm) | Derinlik | Kalınlık |
|---|---|---|---|
| ayna_Back_1 | 1782 | 821 | 10 |
| SOL_Vsep_2 | 1499 | 290 | 18 |
| SOL_Back_1 | 1499 | 616 | 10 |
| SOL_Vsep_1 | 1481 | 290 | 18 |

## Kaynak levha → parçalar (renk kodu)

Blender'da `design_option` içindeki parça, kesildiği ham levhanın rengindedir; obje adı `<prefix><parça>__<levha>`. Levha üzerindeki gerçek yerleşim için `Nesting_Overlay`: parçalar ham levhanın ÜSTÜNE kesim konumlarında dizilir (sarı dikdörtgenler yeniden kullanılabilir artık). Ham stok koleksiyonunun kendisi boyanmaz — envanterin sahnedeki karşılığıdır, bir koşunun çıktısı değil.

| Ham levha | Çıkan parçalar | Adet |
|---|---|---|
| group_10 | ayna_Case_R, ayna_Shelf_6 | 2 |
| group_12 | SAG_Vsep_1, SAG_Vsep_2, ayna_Case_L, ayna_Shelf_4 | 4 |
| group_29 | SAG_Shelf_1, SOL_Shelf_6 | 2 |
| group_30 | SAG_Shelf_2, SAG_Shelf_3 | 2 |
| group_31 | SAG_Shelf_4, SAG_Shelf_5 | 2 |
| group_32 | SAG_Shelf_6, SOL_Shelf_1 | 2 |
| group_33 | M4-kopya_Case_L, M4-kopya_Case_R, M4_Case_L, M4_Case_R | 4 |
| group_35 | ayna_Case_B | 1 |
| group_37 | ayna_Shelf_5 | 1 |
| group_38 | ayna_Shelf_3 | 1 |
| group_43 | M4-kopya_Case_T, SOL_Shelf_5 | 2 |
| group_45 | ayna_Shelf_1 | 1 |
| group_46 | ayna_Case_T | 1 |
| group_5 | M4-kopya_Back_1, M4_Back_1 | 2 |
| group_51 | M4-kopya_Case_B, M4_Case_B, M4_Case_T, SOL_Shelf_2, SOL_Shelf_3, SOL_Shelf_4 | 6 |
| group_7 | ayna_Shelf_2, ayna_Shelf_7, ayna_Vsep_1, ayna_Vsep_2 | 4 |
| group_8 | SAG_Back_1 | 1 |
| group_9 | M4-kopya_Door_1, M4_Door_1 | 2 |

## Kısıtlar

- Derinlik (dolap eni) ve raf z-seviyeleri **değiştirilmedi**.
- Yatay raf boyları ayraç aralıklarından gelir → sabit.
- Gövde panelleri (`case`), arkalık ve kapak **esnemez**; boyları modül geometrisinden gelir. Yalnız dikey ayraçlar tam boy stok için ±20% esnetildi.
- Dikeyin üst sınırı **modülün yüksekliği** (modülün dışına taşmaz), alt sınırı üstüne oturan en yüksek rafın yüzü (raf boşta kalmaz).
- Kalınlık **kısıt değil** (serbest ikame) — kullanılan gerçek kalınlık yukarıdaki tabloda. Sıkılaştırmak için `CFG["thk_tol_mm"]=2.0`.
