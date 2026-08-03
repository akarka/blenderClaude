# PARTS_INVENTORY.md — Ham parça envanteri (`260728_raw`)

Kaynak: Blender sahnesindeki `260728_raw` koleksiyonu (31 mesh, mevcut/sökülmüş mobilya
parçaları). Veriler `raw_parts_inventory.json`'da makine-okunur biçimde de tutulur.
Düz (yatık, kesim-karşılaştırması için) kopyalar `Raw_Flat_Manual` koleksiyonunda —
`kit.flatten()`'dan bağımsız, manuel üretildi (kit.flatten şu an yalnız `Designed_Cabinet`
üzerinde çalışıyor, JSON importuna bağlı; bu envanter ondan ayrı).

**Toplam alan: 13.259 m² (31 parça)**

## 20 mm kalınlık — 16 parça, 8.585 m²

| Parça | W × H (mm) | Alan (m²) |
|---|---|---|
| group_8  | 2025 × 935 | 1.893 |
| group_12 | 2025 × 935 | 1.893 |
| group_10 | 2025 × 395 | 0.800 |
| group_33 | 1190 × 670 | 0.797 |
| group_5  | 975 × 700  | 0.683 |
| group_9  | 975 × 700  | 0.683 |
| group_7  | 2025 × 190 | 0.385 |
| group_13 | 2025 × 190 | 0.385 |
| group_35 | 830 × 440  | 0.365 |
| group_37 | 650 × 269  | 0.175 |
| group_34 | 610 × 269  | 0.164 |
| group_36 | 610 × 269  | 0.164 |
| group_38 | 502 × 263  | 0.132 |
| group_39 | 263 × 149  | 0.039 |
| group_40 | 269 × 50   | 0.013 |
| group_41 | 269 × 50   | 0.013 |

Not: `group_8`/`group_12` (935×2025) ve `group_7`/`group_13` (190×2025) eşleşen çiftler —
muhtemelen bir dolabın yan panelleri + dolgu şeritleri.

## 18 mm kalınlık — 4 parça, 1.786 m² *(sistem kalınlığıyla aynı — `panel_layout.json` `thickness=18`)*

| Parça | W × H (mm) | Alan (m²) |
|---|---|---|
| group_30 | 730 × 650 | 0.475 |
| group_31 | 730 × 650 | 0.475 |
| group_32 | 730 × 650 | 0.475 |
| group_29 | 610 × 595 | 0.363 |

`group_30/31/32` birebir aynı ölçüde üçlü set (dikey ayraç/raf adayı). Bu grup, yeni
tasarımlarda doğrudan sistem kalınlığıyla uyumlu olduğu için **öncelikli aday stok**.

## 15 mm kalınlık — 11 parça, 2.888 m² *(muhtemelen kapak/arkalık — sistemden ince)*

| Parça | W × H (mm) | Alan (m²) |
|---|---|---|
| group_51 | 1160 × 900   | 1.044 |
| group_43 | 1190 × 300   | 0.357 |
| group_53 | 1160 × 270   | 0.313 |
| group_45 | 900 × 300    | 0.270 |
| group_46 | 900 × 300    | 0.270 |
| group_44 | 376.5 × 369  | 0.139 |
| group_47 | 376.5 × 369  | 0.139 |
| group_49 | 375 × 270    | 0.101 |
| group_50 | 375 × 270    | 0.101 |
| group_48 | 510 × 150    | 0.077 |
| group_52 | 510 × 150    | 0.077 |

## Karşılaştırma şablonu — yeni tasarım vs. mevcut stok

Yeni bir dolap/panel_layout.json tasarımı çıktığında, ihtiyaç listesindeki her parçayı
buradaki stokla karşılaştırmak için:

| İhtiyaç parçası | Gerekli W×H×kalınlık (mm) | Uygun ham parça | Kesim gerekli mi | Fire (m²) |
|---|---|---|---|---|
| _(doldurulacak)_ | | | | |

Kural: ihtiyaç boyutu, aday ham parçanın W×H sınırları içine sığmalı (kalınlık ideal
olarak eşit veya küçük). Sığan en küçük ham parça seçilir (en az fire) — bu envanterdeki
alan sıralaması bu seçimi kolaylaştırır.
