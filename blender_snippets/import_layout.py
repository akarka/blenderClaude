"""Planı içe aktar — `blender_cabinet_kit.import_layout` için panel düğmesi."""

SNIPPET = {
    "id": "cabinet.import_layout",
    "label": "Planı İçe Aktar",
    "category": "Dolap",
    "order": 10,
    "description": ("JSON plandan dik dolabı kurar. Boş dosya yolu = panel_layout.json. "
                    "Kurulan geometri KİLİTLİ doğar (türev veri; kaynak layout JSON'udur)."),
    "params": [
        {"id": "path", "type": "path", "label": "Plan dosyası", "default": "",
         "description": "Boş bırakılırsa kit'in varsayılanı: panel_layout.json"},

        # Serbest metin yerine enum: gerçek hedef iki tane ve yazım hatası
        # sessizce üçüncü bir koleksiyon yaratırdı.
        {"id": "dest", "type": "enum", "label": "Hedef", "default": "assembly",
         "items": [
             ("assembly", "Designed_Cabinet", "Ana dolap koleksiyonu"),
             ("live", "Live_Preview", "Canlı önizleme — ana dolaba dokunmaz"),
         ]},

        # ☠️ kit'te varsayılan True; UI'da bilerek False.
        # Tek tıkla erişilen bir düğmede sahneyi silen varsayılan olmaz.
        {"id": "clear", "type": "bool", "label": "Önce sahneyi temizle", "default": False,
         "description": "AÇIK: clear_scene() — SAHNEDEKİ HER ŞEY SİLİNİR, geri alınamaz."},

        {"id": "context", "type": "bool", "label": "Hedef hacmi kur", "default": True,
         "description": "Target_Space: niş sınırı, arka duvar, zemin"},
        {"id": "plan", "type": "bool", "label": "Plan bağlamını kur", "default": True,
         "description": "Plan_Context: uç duvarlar + kapı boşlukları"},

        {"id": "prefix", "type": "string", "label": "Ad öneki", "default": "",
         "description": "Boş bırak: hedefe göre otomatik (Live_Preview için 'Live_')"},
    ],
}


def run(P, ctx):
    import bpy
    import blender_cabinet_kit as kit

    dest = kit.LIVE_COLL if P.dest == "live" else kit.ASSEMBLY_COLL

    # Önek boşsa hedefe göre doldurulur. Sebebi somut: obje adları dosya-geneli
    # benzersizdir; Live_Preview'a öneksiz kurulursa Designed_Cabinet'takiyle aynı
    # adlar .001'e düşer ve parça kimliği (kesim planının dayanağı) bozulur.
    # "Live_" değeri uydurma değil, canlı kanalın kendi sözleşmesi (_drain_inbox).
    prefix = P.prefix or ("Live_" if P.dest == "live" else "")

    # Blender dosya seçicisi "//göreli" yol verebilir; kit düz open() yapıyor.
    path = bpy.path.abspath(P.path) if P.path else None

    r = kit.import_layout(path=path, clear=P.clear, context=P.context,
                          plan=P.plan, dest_coll=dest, prefix=prefix)

    return {"kaynak": r["source"], "surum": r["version"], "hedef": dest,
            "modul": len(r["modules"]), "parca": r["panel_count"], "obje": r["objects"]}
