"""Sahneyi tamamen temizle — `blender_cabinet_kit.clear_scene` için panel düğmesi.

☠️ Bu dosyadaki tek tasarım kararı emniyettir. `PR_OT_run` yalnız `execute()`
tanımlar (`invoke()` yok) → Param Runner'da onay diyaloğu YOKTUR, düğmeye basıldığı
an çalışır. Yıkıcı bir işlem için bu yeterli değil, o yüzden kilit snippet'in
içinde: `onay` işaretlenmeden gövde çalışmaz ve iş bitince kendini geri kapatır.
"""

SNIPPET = {
    "id": "cabinet.clear_scene",
    "label": "Sahneyi Tamamen Temizle",
    "category": "Dolap",
    "order": 90,                     # kategorinin dibinde dursun; yanlışlıkla tıklanmasın
    "description": ("TÜM objeleri, TÜM koleksiyonları ve öksüz mesh/materyalleri siler. "
                    "Yalnız dolabı değil, sahnedeki her şeyi. Önce onay kutusunu işaretle."),
    "params": [
        {"id": "onay", "type": "bool", "label": "Evet, sahnedeki her şeyi sil",
         "default": False,
         "description": ("Emniyet kilidi. İşaretlenmeden çalışmaz. "
                         "İşlem bitince kendiliğinden geri kapanır.")},
    ],
}


def run(P, ctx):
    import bpy
    import blender_cabinet_kit as kit

    if not P.onay:
        # İstisna yutulmuyor: operatör bunu panelde kırmızı ERROR satırı yapar.
        raise RuntimeError("Emniyet kilidi kapalı — önce 'Evet, sahnedeki her şeyi sil'i işaretle.")

    objeler = len(bpy.data.objects)
    koleksiyonlar = len(bpy.data.collections)

    # Canlı kanal açıksa sahne boşalır ama tarayıcıdan gelen ilk gönderim
    # Live_Preview'ı yeniden kurar — silinmiş "kalmaz". Sürpriz olmasın diye raporlanıyor.
    try:
        canli = bool(kit.live_status().get("serving"))
    except Exception:
        canli = None

    sonuc = kit.clear_scene()

    # Kilidi geri kapat: art arda iki tık, ikinci sahneyi de götürmesin.
    # slug sözleşmesi deterministik (id'deki nokta alt tireye döner), yine de
    # getattr ile savunmacı — eklenti tarafı değişirse sessizce geçilsin.
    grup = getattr(getattr(ctx.scene, "param_runner", None), "cabinet_clear_scene", None)
    if grup is not None:
        grup.onay = False

    return {"silinen_obje": sonuc["removed_objects"],
            "silinen_koleksiyon": koleksiyonlar,
            "onceki_obje_sayisi": objeler,
            "canli_sunucu_acik": canli}
