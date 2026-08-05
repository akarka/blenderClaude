"""Planı içe aktar — `blender_cabinet_kit.import_layout` için panel düğmesi.

Kaynak seçimi `cut_optimizer.resolve_layout`'a devredilir. Sebebi: "hangi tasarım
kuruluyor" sorusunun bu repoda TEK cevabı olmalı. Kesim planı zaten o kapıdan
geçiyor; panel kendi çözümünü yazsaydı, aynı düğmeyle kurulan dolap ile optimize
edilen dolap sessizce farklı olabilirdi.
"""

SNIPPET = {
    "id": "cabinet.import_layout",
    "label": "Planı İçe Aktar",
    "category": "Dolap",
    "order": 10,
    "description": ("Tasarımdan dik dolabı kurar. Kaynak: ekrandaki canlı tasarım "
                    "veya bir JSON dosyası. Kurulan geometri KİLİTLİ doğar "
                    "(türev veri; kaynak layout'un kendisidir)."),
    "params": [
        {"id": "source", "type": "enum", "label": "Kaynak", "default": "auto",
         "items": [
             ("auto", "Otomatik", "Canlı tasarım varsa o, yoksa panel_layout.json"),
             ("live", "Canlı tasarım", "Tasarım aracının son gönderdiği hal; "
                                       "bellek boşsa live_layout.json'dan okunur"),
             ("file", "Dosyadan", "Aşağıdaki plan dosyası"),
         ]},
        {"id": "path", "type": "path", "label": "Plan dosyası", "default": "",
         "description": "Yalnız Kaynak='Dosyadan' iken kullanılır."},

        {"id": "dest", "type": "enum", "label": "Hedef", "default": "assembly",
         "items": [
             ("assembly", "Designed_Cabinet", "Ana dolap koleksiyonu"),
             ("live", "Live_Preview", "Canlı önizleme — tarayıcıdan gelen ilk "
                                      "gönderim burayı yeniden kurar"),
         ]},

        # ☠️ kit'te varsayılan True; UI'da bilerek False.
        {"id": "clear", "type": "bool", "label": "Sahneyi sil", "default": False,
         "description": "AÇIK: clear_scene() — SAHNEDEKİ HER ŞEY SİLİNİR."},

        {"id": "context", "type": "bool", "label": "Hedef hacmi", "default": True,
         "description": "Target_Space: niş sınırı, arka duvar, zemin"},
        {"id": "plan", "type": "bool", "label": "Plan bağlamı", "default": True,
         "description": "Plan_Context: uç duvarlar + kapı boşlukları"},

        {"id": "prefix", "type": "string", "label": "Ad öneki", "default": "",
         "description": "Boş bırak: hedefe göre otomatik (Live_Preview için 'Live_')"},
    ],
}

# Canlı tasarımın disk kopyası düz layout DEĞİL, sarmalayıcıdır:
#   {"type": "live_layout_cache", "at": ..., "layout": {...}}
# `kit.live_layout()` bunu açar, ama dosya yolundan geçen `kit.load_layout()` açmaz.
# Dosya seçicisinden live_layout.json seçilirse modules[] görünmez, v1–v3 düz-liste
# yoluna düşülür ve HATA VERMEDEN neredeyse boş bir dolap kurulur. O yüzden burada
# ayrıca açılıyor.
_WRAPPER_TYPE = "live_layout_cache"


def _unwrap(L):
    if isinstance(L, dict) and L.get("type") == _WRAPPER_TYPE and isinstance(L.get("layout"), dict):
        return L["layout"], True
    return L, False


def run(P, ctx):
    import bpy
    import blender_cabinet_kit as kit
    import cut_optimizer as opt

    if P.source == "file":
        if not P.path.strip():
            raise RuntimeError("Kaynak 'Dosyadan' seçili ama plan dosyası boş.")
        secilen = bpy.path.abspath(P.path)      # dosya seçici '//göreli' verebilir
        L, etiket = opt.resolve_layout(secilen)
    else:
        # "auto" | "live" → kit.live_layout() üzerinden; canlı yoksa "auto"
        # panel_layout.json'a düşer, "live" ise açıklayıcı hata verir.
        L, etiket = opt.resolve_layout(P.source)

    L, acildi = _unwrap(L)
    if acildi:
        etiket += " (sarmalayıcı açıldı)"

    dest = kit.LIVE_COLL if P.dest == "live" else kit.ASSEMBLY_COLL

    # Önek boşsa hedefe göre doldurulur. Obje adları dosya-geneli benzersizdir;
    # Live_Preview'a öneksiz kurulursa Designed_Cabinet'takiyle aynı adlar .001'e
    # düşer ve parça kimliği (kesim planının dayanağı) bozulur. "Live_" uydurma
    # değil, canlı kanalın kendi sözleşmesi (_drain_inbox).
    prefix = P.prefix or ("Live_" if P.dest == "live" else "")

    r = kit.import_layout(data=L, clear=P.clear, context=P.context,
                          plan=P.plan, dest_coll=dest, prefix=prefix)

    # r["source"] `data=` verildiğinde anlamsız (path'e bakıyor) → etiket kullanılıyor.
    return {"kaynak": etiket, "surum": r["version"], "hedef": dest,
            "modul": len(r["modules"]), "parca": r["panel_count"], "obje": r["objects"]}
