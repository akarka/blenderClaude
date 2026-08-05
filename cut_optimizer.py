"""cut_optimizer — eldeki stoktan üretilebilir dolap seçeneği (`design_option`).

Bir tasarımı (`panel_layout.json` ya da başka bir layout) alır, elde fiilen bulunan
parçalarla **en az fire ve en az kesim** ile nasıl üretilebileceğini hesaplar,
sonucu `design_option` koleksiyonunda kurar.

Stok listesi `raw_parts_inventory.json`'dan gelir — koda ya da sahneye gömülü
değildir. Bu sayede `optimize()` Blender olmadan koşturulabilir (yalnız sahneye
kurma/renk kodlama bpy ister). Sahneden tazelemek: `save_stock(read_stock())`.

Kullanım (Blender, oturum başına bir kez yükle):
    import sys, importlib
    P = r"F:/PROGRAMCILIK/blenderClaude"
    if P not in sys.path: sys.path.append(P)
    import blender_cabinet_kit as kit, cut_optimizer as opt
    importlib.reload(kit); importlib.reload(opt)

    opt.run()                            # ekrandaki canlı tasarım → design_option
    opt.run(source="panel_layout.json")  # kaydedilmiş tasarım
    opt.run(offset_mm=(3400, 0, 0))      # orijinalin yanına kurup karşılaştır

**Her koşu bir klasöre yazılır** — `runs/<zaman damgası>/` (bkz. `export_run`). Plan
sahnede değil dosyada yaşar: hangi tasarımın, hangi stokla, hangi toleranslarla
kesildiği sonradan doğrulanabilsin ve iki koşu karşılaştırılabilsin diye.

Kısıtlar (sert → asla ihlal edilmez):
  * **Derinlik ("en")** — tasarımdaki parça derinliği (30'luk dolapta 300 mm) korunur;
    şerit genişliği = parça derinliği.
  * **z-seviyeleri** — rafların yüksekliği (900 / 1200 / 1500 …) korunur.
  * **Yatay boyları** — raflar ayraçlar arasına oturur, boyu tasarımdan gelir.

Serbestlik (tolerans):
  * **Dikey ayraçlar** stoktaki en uzun şeridi *tam boy* kullanabilmek için
    `CFG["tol_hi"]` (varsayılan %20) kadar uzayıp kısalabilir → o parça için
    **sıfır ebatlama kesimi**. Niş yüksekliğini (`niche.H`) asla aşmaz.
  * Kalınlık ikamesi `CFG["thk_tol_mm"]` kadar serbest (18 mm yerine 20 mm stok);
    kullanılan gerçek kalınlık parça bazında raporlanır.
"""
import bpy, json, os, time, colorsys
import blender_cabinet_kit as kit
import nesting

RUNS_DIR    = "runs"                    # koşu arşivi: runs/<damga>/
OPTION_COLL = "design_option"
STOCK_COLL  = "Raw_Flat_Manual"
NEST_COLL   = "Nesting_Overlay"
OPTION_RGBA = (0.30, 0.55, 0.75, 1.0)   # design_option mavimsi → orijinalden ayırt edilsin

CFG = {
    "kerf_mm":     4.0,     # testere payı
    "tol_hi":      0.20,    # tam boy kabul: hedeften en çok %20 sapma
    "tol_pref":    0.10,    # %10 altı sapma "ideal" sayılır (rapor)
    "thk_tol_mm":  999.0,   # kalınlık şimdilik kısıt değil (serbest ikame); daralt → 2.0
    "grow_roles":  ("vertical",),   # yalnız dikeyler tam boya uzatılır
    "min_keep_mm": 150.0,   # bundan kısa artık = fire (yeniden kullanılamaz)
}


# ================= veri okuma =================

STOCK_JSON = "raw_parts_inventory.json"


def load_stock(path=None):
    """Stok listesini DOSYADAN oku → [{name,w,h,t}] (mm, w>=h).

    Stok verisinin tek kaynağı bu dosya; sahneye gömülü değil. Böylece
      * optimizasyon Blender olmadan da koşturulabilir/test edilebilir,
      * envanter elle düzenlenebilir (parça eklemek için sahne kurmak gerekmez),
      * hangi levhaların elde olduğu sürüm kontrolünde izlenebilir.
    Sahneden tazelemek için: `save_stock(read_stock())`."""
    path = path or os.path.join(kit.PROJECT_DIR, STOCK_JSON)
    with open(path, "r", encoding="utf-8") as f:
        d = json.load(f)
    out = []
    for g in d.get("groups", []):
        t = float(g["thickness_mm"])
        for p in g.get("parts", []):
            w, h = float(p["w_mm"]), float(p["h_mm"])
            out.append({"name": p["name"], "t": t, "w": max(w, h), "h": min(w, h)})
    out.sort(key=lambda s: -(s["w"] * s["h"]))
    return out


def load_fixtures(path=None):
    """Ön-atanmış parçalar: "stoktaki şu levha ZATEN o kapak/çekmece" — kesim
    gerektirmez, yalnız eşleştirilir. Optimizasyonun tersi bir bilgi olduğu için
    koda değil envanter dosyasına (`fixtures`) ait."""
    path = path or os.path.join(kit.PROJECT_DIR, STOCK_JSON)
    with open(path, "r", encoding="utf-8") as f:
        return json.load(f).get("fixtures", [])


def read_stock(coll=STOCK_COLL):
    """Sahnedeki stok koleksiyonundan levhaları oku → [{name,w,h,t}] (mm, w>=h).
    Envanteri sahneden tazelemek için; normal akışta `load_stock()` kullanılır."""
    c = bpy.data.collections.get(coll)
    if c is None:
        raise Exception("%s koleksiyonu yok — önce ham parçaları flatten et." % coll)
    out = []
    for o in c.all_objects:
        if o.type != 'MESH':
            continue
        d = sorted([o.dimensions.x / kit.MM, o.dimensions.y / kit.MM, o.dimensions.z / kit.MM])
        out.append({"name": o.name.replace("FLAT_", ""), "t": round(d[0], 1),
                    "h": round(d[1], 1), "w": round(d[2], 1)})
    out.sort(key=lambda s: -(s["w"] * s["h"]))
    return out


def save_stock(stock=None, path=None, keep_fixtures=True):
    """Stok listesini envanter dosyasına yaz (kalınlığa göre gruplu).
    `stock` verilmezse sahneden okunur — sahne ile dosyayı eşitlemenin yolu budur."""
    path = path or os.path.join(kit.PROJECT_DIR, STOCK_JSON)
    stock = stock if stock is not None else read_stock()
    fixtures = load_fixtures(path) if (keep_fixtures and os.path.exists(path)) else []
    by_t = {}
    for s in stock:
        by_t.setdefault(round(float(s["t"]), 1), []).append(s)
    groups = []
    for t in sorted(by_t, reverse=True):
        parts = sorted(by_t[t], key=lambda s: -(s["w"] * s["h"]))
        groups.append({"thickness_mm": t, "count": len(parts),
                       "parts": [{"name": p["name"], "w_mm": p["w"], "h_mm": p["h"]}
                                 for p in parts]})
    area = sum(s["w"] * s["h"] for s in stock) * 1e-6
    doc = {"type": "raw_parts_inventory", "version": 1, "units": "mm",
           "source_collection": "260728_raw", "flat_layout_collection": STOCK_COLL,
           "total_area_m2": round(area, 3), "groups": groups}
    if fixtures:
        doc["fixtures"] = fixtures
    with open(path, "w", encoding="utf-8") as f:
        json.dump(doc, f, ensure_ascii=False, indent=2)
    return {"path": os.path.basename(path), "sheets": len(stock),
            "groups": len(groups), "total_area_m2": doc["total_area_m2"],
            "fixtures_kept": len(fixtures)}


def resolve_layout(source="auto"):
    """Optimize edilecek tasarımı çöz → (layout dict, kaynak etiketi).

    Tek giriş kapısı: kesim planının "hangi tasarım" sorusuna tek bir yanıtı olsun diye.
      * `"live"`  — tasarım aracının en son gönderdiği hal (`kit.live_layout()`).
      * `"auto"`  — canlı tasarım varsa o, yoksa `panel_layout.json` (varsayılan).
      * dosya yolu — kaydedilmiş bir layout.
      * dict      — doğrudan layout (test/otomasyon).
    Etiket koşu manifestine yazılır: plan hangi kaynaktan çıktı, sonradan okunabilsin."""
    if isinstance(source, dict):
        return source, "dict"
    if source in ("live", "auto", None):
        L = kit.live_layout()
        if L is not None:
            return L, "live@" + (kit.live_stamp() or "?")
        if source == "live":
            raise Exception("Canlı tasarım yok — kit.serve() ile aracı aç ve bir değişiklik "
                            "yap, ya da source=<dosya> ver.")
        return kit.load_layout(None), os.path.basename(kit.DEFAULT_JSON)
    path = source if os.path.isabs(source) else os.path.join(kit.PROJECT_DIR, source)
    return kit.load_layout(path), os.path.basename(path)


def read_demand(layout=None):
    """Layout JSON'undan ihtiyaç listesi → (layout, [{id,role,len,depth,thk,max_len,module,ref}]).

    Gezinme `kit.demand_list`'te: sahneye kurma ile AYNI sıralama, kimlik ve derinlik
    kurallarını kullanır. İkisi ayrışırsa kesim planı sessizce yanlış parçayı raporlar,
    renk kodu da tutmaz (obje adı `<önek><kimlik>__<kaynak levha>` bu kimlikten türer).

    v4 (modules[]): her modül gezilir, kimlik `M1_Vsep_1` gibi modül kapsamlıdır;
    dikeyin uzatma üst sınırı MODÜLÜN yüksekliğidir (niş değil).
    v1–v3: üst seviyedeki düz listeler, kimlik `Vsep_1` (eski davranış korunur).
    Gövde panelleri (`case`), arkalık (`back`) ve kapak (`door`) da talebe girer —
    hepsi levhadan çıkan gerçek parçalar."""
    L, _ = resolve_layout(layout if layout is not None else "auto")
    return L, kit.demand_list(L)


# ================= kesim mantığı =================

def _thk_ok(sheet_t, need_t, tol):
    return abs(sheet_t - need_t) <= tol


def optimize(source="auto", stock=None, cfg=None):
    """Tasarım + stok → üretim planı. Sahneyi değiştirmez (saf hesap).

    `source` → `resolve_layout` ("auto" | "live" | dosya | dict).
    Sezgisel (hangi parça hangi levhaya) burada; 2B yerleşim ve kesim/fire
    muhasebesi `nesting.NestingPlan`'da — aynı koordinatlar hem Blender
    overlay'ine hem rapora gitsin diye."""
    C = dict(CFG); C.update(cfg or {})
    kerf = C["kerf_mm"]
    L, src_label = resolve_layout(source)
    demand = kit.demand_list(L)
    # Stok DOSYADAN gelir (sahneye bağlı değil) — sahneyle eşitlemek için save_stock().
    sheets = [dict(s) for s in (stock if stock is not None else load_stock())]

    np_ = nesting.NestingPlan(kerf=kerf, min_keep=C["min_keep_mm"])
    by_name = {s["name"]: s for s in sheets}
    assign, missing = [], []

    def record(it, sheet_name, cut_len, full):
        rec = {"part": it["id"], "role": it["role"], "need_mm": round(it["len"]),
               "cut_mm": round(cut_len), "depth_mm": round(it["depth"]),
               "from": sheet_name, "thk_mm": by_name[sheet_name]["t"], "full_length": full}
        if full:
            rec["delta_pct"] = round((cut_len - it["len"]) / it["len"] * 100, 1)
            it["opt_len"] = cut_len
        assign.append(rec)

    # Uzun parça önce: uzunlar en kıt kaynağı (uzun şerit) seçsin.
    for it in sorted(demand, key=lambda a: -a["len"]):
        need, w, t = it["len"], it["depth"], it["thk"]
        growable = it["role"] in C["grow_roles"]
        # Alt sınır boş değil: dikey `min_len`in altına inerse üstüne oturan raf
        # boşta kalır. Üst sınır `max_len` (modül yüksekliği) — ikisi de kit'ten gelir.
        lo = max(need * (1 - C["tol_hi"]), it.get("min_len", 0.0))
        hi = min(need * (1 + C["tol_hi"]), it["max_len"])
        if hi < lo:
            lo = hi = need
        done = False

        # 1) TAM BOY: boş bir açık şerit tolerans bandına düşüyorsa ebatlama hiç yapılmaz
        if growable:
            cands = [(sh, st) for sh in np_.sheets.values() for st in sh.open_strips(w)
                     if not st.pieces and lo <= st.length <= hi
                     and _thk_ok(sh.t, t, C["thk_tol_mm"])]
            if cands:
                sh, st = max(cands, key=lambda p: p[1].length)
                sh.place(st, it["id"], st.length, full=True)
                record(it, sh.name, st.length, True)
                done = True

        # 2) Açık şeritlerde best-fit (en az artık bırakan şerit)
        if not done:
            fit = [(sh, st) for sh in np_.sheets.values() for st in sh.open_strips(w)
                   if st.fits(need, kerf) and _thk_ok(sh.t, t, C["thk_tol_mm"])]
            if fit:
                sh, st = min(fit, key=lambda p: p[1].left)
                sh.place(st, it["id"], need)
                record(it, sh.name, need, False)
                done = True

        # 3) Açık levhada yeni şerit yar (levha zaten kesilmiş, ek yarma ucuz)
        if not done:
            for sh in np_.sheets.values():
                if not _thk_ok(sh.t, t, C["thk_tol_mm"]):
                    continue
                st = sh.open_strip(w, min_len=(lo if growable else need))
                if st is None:
                    continue
                if growable and lo <= st.length <= hi:
                    sh.place(st, it["id"], st.length, full=True)
                    record(it, sh.name, st.length, True)
                else:
                    sh.place(st, it["id"], need)
                    record(it, sh.name, need, False)
                done = True
                break

        # 4) Hiç dokunulmamış levha aç — tam boy verebilen öncelikli, sonra en az artık
        if not done:
            best = None
            for s in sheets:
                if s["name"] in np_.sheets or not _thk_ok(s["t"], t, C["thk_tol_mm"]):
                    continue
                probe = nesting.SheetNesting(s["name"], s["w"], s["h"], s["t"],
                                             kerf=kerf, min_keep=C["min_keep_mm"])
                pr = probe.plan_rip(w, min_len=(lo if growable else need))
                if pr is None:
                    continue
                slen = pr[1]
                full = growable and lo <= slen <= hi
                score = (0 if full else 1, abs(slen - need) if full else slen - need)
                if best is None or score < best[0]:
                    best = (score, s, full)
            if best is None:
                missing.append({"part": it["id"], "need_mm": round(need),
                                "depth_mm": round(w), "thk_mm": t})
                continue
            _, s, full = best
            sh = np_.sheet(s["name"], s["w"], s["h"], s["t"])
            st = sh.open_strip(w, min_len=(lo if growable else need))
            if full:
                sh.place(st, it["id"], st.length, full=True)
                record(it, sh.name, st.length, True)
            else:
                sh.place(st, it["id"], need)
                record(it, sh.name, need, False)

    agg = np_.stats()
    plan = {
        "stamp": time.strftime("%Y%m%d_%H%M%S"),
        "source": src_label,
        "stock": sheets,                 # koşuyu yeniden açıklayabilmek için anlık görüntü
        "layout": L,
        "demand": demand,
        "assign": assign,
        "missing": missing,
        "nesting": np_,
        "cuts": {"rip": agg["rip_cuts"], "cross": agg["cross_cuts"],
                 "total": agg["rip_cuts"] + agg["cross_cuts"]},
        "area_m2": {"parts": round(agg["part_area"] * 1e-6, 3),
                    "waste": round(agg["waste_area"] * 1e-6, 3),
                    "reusable_offcut": round(agg["offcut_area"] * 1e-6, 3)},
        "sheets_used": sorted(sh.name for sh in np_.touched()),
        "full_length_parts": [a["part"] for a in assign if a["full_length"]],
        "nesting_errors": np_.validate(),
        "cfg": C,
    }
    plan["opt_layout"] = _apply(L, demand)
    return plan


def _apply(L, demand):
    """Optimize edilmiş dikey boylarını layout'a işle → yeni (bağımsız) layout dict.
    Kimlikler `kit.demand_list` ile aynı kuralla üretilir; v4'te modül kapsamlıdır."""
    out = json.loads(json.dumps(L))
    opt = {d["id"]: d["opt_len"] for d in demand if "opt_len" in d}
    if not opt:
        return out

    def stretch(verticals, mid):
        # kit.sort_parts aynı dict nesnelerini döndürür → mutasyon `out`a işler
        for i, v in enumerate(kit.sort_parts(verticals, "verticals"), 1):
            ln = opt.get("%sVsep_%d" % (mid, i))
            if ln is None:
                continue
            v["z1"] = round(float(v["z0"]) + ln, 1)
            v["length"] = round(ln, 1)

    mods = out.get("modules") or []
    if mods:
        for idx, m in enumerate(mods, 1):
            stretch(m.get("verticals", []), kit.module_id(m, idx) + "_")
    else:
        stretch(out.get("verticals", []), "")
    return out


# ================= koşu arşivi (runs/<damga>/) =================
# Bir optimize koşusunun TAMAMI dosyaya yazılır. Sahnedeki geometri uçucudur (yeni koşu
# üstüne yazar); asıl kayıt burasıdır. Dört dosya, iki girdi + iki çıktı:
#
#   raw_html_output_<damga>.json  GİRDİ  — tasarım aracının ürettiği layout, olduğu gibi
#   run_<damga>.json              GİRDİ  — cfg (kerf/tolerans) + STOK anlık görüntüsü + özet
#   design_option_<damga>.json    ÇIKTI  — optimize edilmiş layout + parça↔levha eşleşmesi
#   nesting_<damga>.json          ÇIKTI  — levha içi yerleşim: şerit, dikdörtgen, artık, kesim
#
# `run_...` şart: envanter parça kesildikçe değişir; tasarım+plan ikilisi tek başına
# "bu plan neden böyle çıktı" sorusunu yanıtlayamaz. cfg de sonucu değiştirir.
# `demand` ayrı dosya değil — raw'dan `kit.demand_list()` ile birebir yeniden üretilir;
# yine de design_option içine yazılır ki tasarım↔kesim köprüsü tek dosyada okunabilsin.

def run_dir(stamp, root=None):
    return os.path.join(root or os.path.join(kit.PROJECT_DIR, RUNS_DIR), stamp)


def _write_json(path, doc):
    with open(path, "w", encoding="utf-8") as f:
        json.dump(doc, f, ensure_ascii=False, indent=2)
    return os.path.basename(path)


def export_run(plan, out_dir=None, stamp=None):
    """Planı `runs/<damga>/` altına dört JSON olarak yaz → {"dir", "stamp", "files"}.
    `runs/latest.json` en son koşuyu işaret eder (koşu klasörü listelemeden bulunur)."""
    stamp = stamp or plan.get("stamp") or time.strftime("%Y%m%d_%H%M%S")
    d = out_dir or run_dir(stamp)
    os.makedirs(d, exist_ok=True)
    np_ = plan["nesting"]
    files = {}

    files["raw"] = _write_json(os.path.join(d, "raw_html_output_%s.json" % stamp),
                               plan["layout"])

    demand = [{k: v for k, v in it.items() if k != "ref"} for it in plan["demand"]]
    files["design_option"] = _write_json(
        os.path.join(d, "design_option_%s.json" % stamp),
        {"type": "design_option", "version": 1, "units": "mm", "stamp": stamp,
         "source": plan["source"], "layout": plan["opt_layout"], "demand": demand,
         "assign": plan["assign"], "missing": plan["missing"],
         "full_length_parts": plan["full_length_parts"]})

    nd = np_.to_dict()
    files["nesting"] = _write_json(
        os.path.join(d, "nesting_%s.json" % stamp),
        {"type": "nesting_plan", "version": 1, "units": "mm", "stamp": stamp,
         "kerf": nd["kerf"], "min_keep": nd["min_keep"], "sheets": nd["sheets"],
         "rects": np_.rects(), "offcuts": np_.offcut_rects(),
         "cuts": plan["cuts"], "area_m2": plan["area_m2"],
         "sheets_used": plan["sheets_used"], "errors": plan["nesting_errors"]})

    manifest = {
        "type": "cut_run", "version": 1, "stamp": stamp,
        "created": time.strftime("%Y-%m-%d %H:%M:%S"),
        "source": plan["source"], "layout_version": plan["layout"].get("version"),
        "cfg": plan["cfg"],
        "stock": {"file": STOCK_JSON, "sheets": len(plan["stock"]),
                  "total_area_m2": round(sum(s["w"] * s["h"] for s in plan["stock"]) * 1e-6, 3),
                  "snapshot": plan["stock"]},
        "summary": {"parts": len(plan["assign"]),
                    "full_length": len(plan["full_length_parts"]),
                    "cuts": plan["cuts"], "area_m2": plan["area_m2"],
                    "sheets_used": plan["sheets_used"],
                    "missing": len(plan["missing"]),
                    "nesting_errors": len(plan["nesting_errors"])},
        "files": files,
    }
    files["run"] = "run_%s.json" % stamp        # manifest kendini de listelesin
    _write_json(os.path.join(d, files["run"]), manifest)
    _write_json(os.path.join(os.path.dirname(d), "latest.json"),
                dict(manifest, dir=os.path.basename(d)))
    return {"dir": d, "stamp": stamp, "files": files}


def list_runs(root=None):
    """Arşivdeki koşular, yeniden eskiye → [{stamp, dir, created, source, summary}]."""
    base = root or os.path.join(kit.PROJECT_DIR, RUNS_DIR)
    if not os.path.isdir(base):
        return []
    out = []
    for name in sorted(os.listdir(base), reverse=True):
        p = os.path.join(base, name, "run_%s.json" % name)
        if not os.path.exists(p):
            continue
        with open(p, "r", encoding="utf-8") as f:
            m = json.load(f)
        out.append({"stamp": m["stamp"], "dir": os.path.join(base, name),
                    "created": m.get("created"), "source": m.get("source"),
                    "summary": m.get("summary")})
    return out


def load_run(stamp=None, root=None):
    """Arşivden bir koşuyu geri oku → {manifest, raw, design_option, nesting}.
    `stamp` verilmezse en son koşu. Sahneyi tekrar kurmak için:
    `kit.import_layout(data=r["design_option"]["layout"], ...)`."""
    base = root or os.path.join(kit.PROJECT_DIR, RUNS_DIR)
    if stamp is None:
        runs = list_runs(base)
        if not runs:
            raise Exception("Arşivde koşu yok (%s) — önce opt.run() çalıştır." % base)
        stamp = runs[0]["stamp"]
    d = run_dir(stamp, base)

    def rd(name):
        with open(os.path.join(d, "%s_%s.json" % (name, stamp)), "r", encoding="utf-8") as f:
            return json.load(f)

    return {"dir": d, "stamp": stamp, "manifest": rd("run"), "raw": rd("raw_html_output"),
            "design_option": rd("design_option"), "nesting": rd("nesting")}


# ================= sahneye kurma =================

def _palette(names):
    """Kaynak levha başına ayırt edilebilir renk. Altın oranla hue dağıtılır →
    komşu levhalar birbirine benzemez."""
    out = {}
    for i, n in enumerate(sorted(names)):
        h = (0.07 + i * 0.6180339887) % 1.0
        r, g, b = colorsys.hsv_to_rgb(h, 0.68, 0.92)
        out[n] = (r, g, b, 1.0)
    return out


def _srcmap(plan):
    """parça id → kesildiği ham levha adı."""
    return {a["part"]: a["from"] for a in plan["assign"]}


def build_option(plan, offset_mm=(0.0, 0.0, 0.0), clear=True, color=True,
                  coll_name=OPTION_COLL, prefix="OPT_"):
    """Planın `opt_layout`'unu `coll_name` koleksiyonunda kurar (varsayılan design_option).
    Obje adı `<prefix><parça kimliği>__<kaynak levha>`; rengi kaynak levhanın rengi.

    Geometri `kit.import_layout`'tan gelir — vaktiyle burada ikinci bir builder vardı
    ve iki hat ıraksadıkça sessizce geride kalıyordu. Renk kodu ve izlenebilirlik eki
    kit'in `deco` kancasıyla veriliyor, böylece design_option ile Designed_Cabinet
    bir daha ayrışamaz (modül alt koleksiyonları da kendiliğinden gelir)."""
    srcmap = _srcmap(plan)
    pal = _palette(set(srcmap.values()))
    plain = kit._flat_mat("OptionPanel", OPTION_RGBA)

    def deco(pid, role):
        s = srcmap.get(pid)
        if s is None:
            return (plain, None)                 # bu parça plana girmemiş (ör. çerçeve)
        mat = kit._flat_mat("SRC_" + s, pal[s]) if color else plain
        return (mat, "__" + s)

    # Koleksiyonu import_layout'un KENDİSİ tazeler (dest_coll → fresh=True). Referansı
    # önceden almak ölü StructRNA bırakır; sonradan al.
    kit.import_layout(data=plan["opt_layout"], clear=False, context=False, plan=False,
                      dest_coll=coll_name, prefix=prefix, deco=deco)
    coll = bpy.data.collections[coll_name]
    ox, oy, oz = offset_mm
    if ox or oy or oz:                           # orijinalin yanına kurup karşılaştırma
        for o in coll.all_objects:
            o.location.x += ox * kit.MM
            o.location.y += oy * kit.MM
            o.location.z += oz * kit.MM
    bpy.context.view_layer.update()
    kit._undo("build " + coll_name)
    return {"collection": coll_name, "objects": len(coll.all_objects)}


def _stock_frames(coll=STOCK_COLL):
    """Stok objelerinin dünya yerleşimi → {levha adı: (x0, y0, z_üst, w, h)}.
    Yerel eksen hardcode edilmez; objenin dünya bbox'ından okunur (w→X, h→Y)."""
    import mathutils
    c = bpy.data.collections.get(coll)
    if c is None:
        raise Exception("%s koleksiyonu yok." % coll)
    out = {}
    for o in c.all_objects:
        if o.type != 'MESH':
            continue
        pts = [o.matrix_world @ mathutils.Vector(v) for v in o.bound_box]
        xs = [p.x / kit.MM for p in pts]; ys = [p.y / kit.MM for p in pts]
        zs = [p.z / kit.MM for p in pts]
        out[o.name.replace("FLAT_", "")] = (min(xs), min(ys), max(zs),
                                            max(xs) - min(xs), max(ys) - min(ys))
    return out


def build_nesting_overlay(plan, coll_name=NEST_COLL, clear=True, lift_mm=6.0,
                          show_offcuts=True, stock=STOCK_COLL):
    """Kesilen parçaları ham levhaların ÜSTÜNE, gerçek nesting konumlarında dizer.

    `nesting.rects()` levha yereli (w,h) koordinatı verir; stok objesinin dünya
    bbox'ıyla toplanıp yerine oturtulur. Parça rengi `design_option`'daki ile aynı
    (kaynak levha rengi), böylece üç koleksiyon tek renk kodunu paylaşır."""
    np_ = plan.get("nesting")
    if np_ is None:
        raise Exception("plan'da nesting yok — optimize()'ı güncel sürümle çalıştır.")
    frames = _stock_frames(stock)
    pal = _palette({sh.name for sh in np_.touched()})
    coll = kit._coll(coll_name, fresh=clear)
    placed, skipped = 0, []
    for sh in np_.touched():
        fr = frames.get(sh.name)
        if fr is None:
            skipped.append(sh.name)
            continue
        x0, y0, ztop, fw, fh = fr
        # stok objesi ile nesting aynı yönde mi? değilse (w,h) eksenlerini takasla
        swap = abs(fw - sh.w) > 1.0 and abs(fw - sh.h) <= 1.0
        mat = kit._flat_mat("SRC_" + sh.name, pal[sh.name])
        for r in sh.rects():
            rx, ry, rw, rh = (r["y"], r["x"], r["h"], r["w"]) if swap else \
                             (r["x"], r["y"], r["w"], r["h"])
            kit._box(coll, mat, "NEST_%s__%s" % (r["part"], sh.name),
                     x0 + rx, x0 + rx + rw, y0 + ry, y0 + ry + rh,
                     ztop + lift_mm, ztop + lift_mm + r["t"])
            placed += 1
        if show_offcuts:
            om = kit._flat_mat("NEST_offcut", (0.85, 0.80, 0.25, 1.0))
            for r in sh.offcut_rects():
                rx, ry, rw, rh = (r["y"], r["x"], r["h"], r["w"]) if swap else \
                                 (r["x"], r["y"], r["w"], r["h"])
                if rw < 1 or rh < 1:
                    continue
                kit._box(coll, om, "OFFCUT_%s_%s" % (sh.name, r["kind"]),
                         x0 + rx, x0 + rx + rw, y0 + ry, y0 + ry + rh,
                         ztop + lift_mm, ztop + lift_mm + 2.0)
    bpy.context.view_layer.update()
    kit._undo("build " + coll_name)
    return {"collection": coll_name, "placed": placed, "sheets": len(np_.touched()),
            "no_stock_object": skipped, "errors": np_.validate()}


WOOD_COLLS = ("260728_raw", STOCK_COLL, "Designed_Cabinet", OPTION_COLL, NEST_COLL)
WOOD_TEX_FILE = "Screenshot_10.png"


def wood_texture_mat(path=None, name="Wood_Tex", scale=1.4, rough=0.55):
    """Ahşap doku materyali. Objelerde UV yok → BOX projeksiyon + Object koordinatı
    (kutu yüzlerine damar yönü tutarlı oturur, ölçek dünya birimiyle sabit kalır)."""
    m = bpy.data.materials.get(name)
    if m is not None:
        return m
    path = path or os.path.join(kit.PROJECT_DIR, WOOD_TEX_FILE)
    if not os.path.exists(path):
        raise Exception("Doku bulunamadı: %s" % path)
    img = bpy.data.images.load(path, check_existing=True)
    m = bpy.data.materials.new(name); m.use_nodes = True
    nt = m.node_tree; nodes, links = nt.nodes, nt.links
    bsdf = nodes.get("Principled BSDF")
    co = nodes.new("ShaderNodeTexCoord");  co.location = (-1000, 200)
    mp = nodes.new("ShaderNodeMapping");   mp.location = (-800, 200)
    tx = nodes.new("ShaderNodeTexImage");  tx.location = (-560, 200)
    tx.image = img; tx.projection = 'BOX'; tx.projection_blend = 0.25
    mp.inputs["Scale"].default_value = (scale, scale, scale)
    links.new(co.outputs["Object"], mp.inputs["Vector"])
    links.new(mp.outputs["Vector"], tx.inputs["Vector"])
    links.new(tx.outputs["Color"], bsdf.inputs["Base Color"])
    if "Roughness" in bsdf.inputs:
        bsdf.inputs["Roughness"].default_value = rough
    m.diffuse_color = (0.42, 0.20, 0.12, 1.0)      # Solid modda yaklaşık ton
    return m


def apply_wood_texture(colls=WOOD_COLLS, skip_prefix=("OFFCUT_", "Ayna_"), remember=True):
    """Ahşap objelere doku materyalini uygular.

    Renk kodu KAYBOLMAZ: her objenin mevcut renk materyali adı `mat_color` custom
    property'sine yazılır ve rengi `obj.color`'a kopyalanır. Böylece
      * Material Preview / Rendered → ahşap doku,
      * Solid shading + Color:Object → renk kodu
    aynı anda erişilebilir kalır. Kalıcı takas için `show_color_codes()`."""
    tex = wood_texture_mat()
    n = 0
    for cn in colls:
        c = bpy.data.collections.get(cn)
        if c is None:
            continue
        for o in c.all_objects:
            if o.type != 'MESH' or o.name.startswith(skip_prefix):
                continue
            cur = o.data.materials[0] if len(o.data.materials) else None
            if remember and cur is not None and cur.name != tex.name:
                o["mat_color"] = cur.name
                o.color = tuple(cur.diffuse_color)
            o.data.materials.clear(); o.data.materials.append(tex)
            n += 1
    bpy.context.view_layer.update(); kit._undo("apply wood texture")
    return {"textured": n, "material": tex.name}


def show_color_codes(on=True, colls=WOOD_COLLS, skip_prefix=("OFFCUT_",)):
    """Renk kodu ↔ ahşap doku arasında kalıcı geçiş (materyali takaslar).
    `on=True` saklanan renk materyaline döner, `False` dokuya geri alır."""
    tex = wood_texture_mat()
    n = 0
    for cn in colls:
        c = bpy.data.collections.get(cn)
        if c is None:
            continue
        for o in c.all_objects:
            if o.type != 'MESH' or o.name.startswith(skip_prefix):
                continue
            if on:
                m = bpy.data.materials.get(o.get("mat_color") or "")
                if m is None:
                    continue                      # bu objenin kayıtlı rengi yok
            else:
                m = tex
            o.data.materials.clear(); o.data.materials.append(m)
            n += 1
    bpy.context.view_layer.update(); kit._undo("swap wood/color")
    return {"switched": n, "mode": "color_code" if on else "wood_texture"}


def viewport_color(mode="OBJECT"):
    """Solid shading renk kaynağı: 'OBJECT' (renk kodu) | 'MATERIAL' | 'TEXTURE'."""
    n = 0
    for area in bpy.context.screen.areas:
        if area.type != 'VIEW_3D':
            continue
        for sp in area.spaces:
            if sp.type == 'VIEW_3D':
                sp.shading.color_type = mode
                n += 1
    return {"viewports": n, "color_type": mode}


def uncolor_stock(coll=STOCK_COLL):
    """`color_stock`'un tersi: stoku özgün ahşap malzemesine döndürür (renk kodunu kaldırır)."""
    c = bpy.data.collections.get(coll)
    if c is None:
        raise Exception("%s koleksiyonu yok." % coll)
    wood = kit._wood()
    n = 0
    for o in c.all_objects:
        if o.type != 'MESH':
            continue
        o.data.materials.clear()
        o.data.materials.append(wood)
        n += 1
    bpy.context.view_layer.update()
    kit._undo("uncolor stock")
    return {"reset": n}


def color_stock(plan, coll=STOCK_COLL, dim_unused=True):
    """**DEPRECATED** — ham stoku boyama. Artık `run()` tarafından çağrılmaz.

    Ham stok koleksiyonu envanterin sahnedeki karşılığıdır: bir koşunun sonucuna göre
    boyanınca *ham malzeme* olmaktan çıkıp *o koşunun* çıktısına dönüşür — birden fazla
    seçenek denerken hangi lejantın geçerli olduğu belirsizleşir ve özgün malzemesi
    (uncolor ile "yaklaşık" geri gelen) kaybolur.

    Renk kodu zaten iki yerde duruyor: `design_option` parçaları ve `Nesting_Overlay` —
    ikincisi parçaları ham levhanın ÜSTÜNE gerçek kesim konumunda dizer, yani hangi
    parçanın hangi levhadan çıktığını boyamadan da doğrudan gösterir.
    Geri almak için `uncolor_stock()`."""
    print("[cut_optimizer] color_stock DEPRECATED — renk kodu için Nesting_Overlay'e bak.")
    c = bpy.data.collections.get(coll)
    if c is None:
        raise Exception("%s koleksiyonu yok." % coll)
    srcmap = _srcmap(plan)
    used = {}
    for pid, s in srcmap.items():
        used.setdefault(s, []).append(pid)
    pal = _palette(used)
    grey = kit._flat_mat("SRC_unused", (0.30, 0.30, 0.30, 1.0))
    n = 0
    for o in c.all_objects:
        if o.type != 'MESH':
            continue
        base = o.name.replace("FLAT_", "")
        o.data.materials.clear()
        if base in used:
            o.data.materials.append(kit._flat_mat("SRC_" + base, pal[base]))
            n += 1
        elif dim_unused:
            o.data.materials.append(grey)
    bpy.context.view_layer.update()
    kit._undo("color stock")
    return {"used_sheets": len(used), "colored": n,
            "legend": {k: sorted(v) for k, v in sorted(used.items())}}


# ================= rapor =================

def report_md(plan, path=None, source_name=None, option_name=OPTION_COLL):
    """Karşılaştırma dökümanı yaz (tasarım ↔ optimize edilmiş ↔ kesim planı)."""
    path = path or os.path.join(kit.PROJECT_DIR, "DESIGN_OPTION.md")
    src = source_name or "panel_layout.json"
    a = plan["area_m2"]; c = plan["cuts"]
    rows = []
    for x in sorted(plan["assign"], key=lambda r: (r["role"], -r["need_mm"])):
        d = ("%+.1f%%" % x["delta_pct"]) if x.get("delta_pct") is not None and x["full_length"] else "—"
        rows.append("| %s | %s | %d | %d | %s | %d | %s | %s |" % (
            x["part"], x["role"], x["need_mm"], x["cut_mm"], d,
            x["depth_mm"], "%.0f" % x["thk_mm"], "TAM BOY" if x["full_length"] else "ebatlanır"))
    md = [
        "# %s — stok kısıtlı üretim seçeneği" % os.path.basename(path),
        "",
        "`cut_optimizer.run()` çıktısı. Kaynak tasarım → `%s`, "
        "stok → `Raw_Flat_Manual` (bkz. [PARTS_INVENTORY.md](PARTS_INVENTORY.md))." % src,
        "Geometri Blender'da **`%s`** koleksiyonunda." % option_name,
        "",
        "## Özet",
        "",
        "| Ölçüt | Değer |",
        "|---|---|",
        "| Parça sayısı | %d |" % len(plan["assign"]),
        "| Tam boy (ebatlama kesimi yok) | %d |" % len(plan["full_length_parts"]),
        "| Yarma (rip) kesimi | %d |" % c["rip"],
        "| Ebatlama (cross) kesimi | %d |" % c["cross"],
        "| **Toplam kesim** | **%d** |" % c["total"],
        "| Parça alanı | %.3f m² |" % a["parts"],
        "| Fire | %.3f m² |" % a["waste"],
        "| Yeniden kullanılabilir artık | %.3f m² |" % a["reusable_offcut"],
        "| Kullanılan levha | %d (%s) |" % (len(plan["sheets_used"]), ", ".join(plan["sheets_used"])),
        "| Karşılanamayan parça | %d |" % len(plan["missing"]),
        "",
        "## Parça eşleşmeleri",
        "",
        "| Parça | Rol | Tasarım (mm) | Kesilen (mm) | Sapma | Derinlik | Kalınlık | Yöntem |",
        "|---|---|---|---|---|---|---|---|",
    ] + rows
    if plan["missing"]:
        md += ["", "## Stoktan karşılanamayan", "",
               "| Parça | Gerekli (mm) | Derinlik | Kalınlık |", "|---|---|---|---|"] + [
            "| %s | %d | %d | %.0f |" % (m["part"], m["need_mm"], m["depth_mm"], m["thk_mm"])
            for m in plan["missing"]]
    used = {}
    for x in plan["assign"]:
        used.setdefault(x["from"], []).append(x["part"])
    md += ["", "## Kaynak levha → parçalar (renk kodu)", "",
           "Blender'da `%s` içindeki parça, kesildiği ham levhanın rengindedir; obje adı "
           "`<prefix><parça>__<levha>`. Levha üzerindeki gerçek yerleşim için "
           "`Nesting_Overlay`: parçalar ham levhanın ÜSTÜNE kesim konumlarında dizilir "
           "(sarı dikdörtgenler yeniden kullanılabilir artık). Ham stok koleksiyonunun "
           "kendisi boyanmaz — envanterin sahnedeki karşılığıdır, bir koşunun çıktısı "
           "değil." % option_name,
           "",
           "| Ham levha | Çıkan parçalar | Adet |", "|---|---|---|"] + [
        "| %s | %s | %d |" % (k, ", ".join(sorted(v)), len(v)) for k, v in sorted(used.items())]
    md += ["", "## Kısıtlar", "",
           "- Derinlik (dolap eni) ve raf z-seviyeleri **değiştirilmedi**.",
           "- Yatay raf boyları ayraç aralıklarından gelir → sabit.",
           "- Gövde panelleri (`case`), arkalık ve kapak **esnemez**; boyları modül "
           "geometrisinden gelir. Yalnız dikey ayraçlar tam boy stok için ±%d%% "
           "esnetildi." % int(plan["cfg"]["tol_hi"] * 100),
           "- Dikeyin üst sınırı **modülün yüksekliği** (modülün dışına taşmaz), alt "
           "sınırı üstüne oturan en yüksek rafın yüzü (raf boşta kalmaz).",
           ("- Kalınlık **kısıt değil** (serbest ikame) — kullanılan gerçek kalınlık "
            "yukarıdaki tabloda. Sıkılaştırmak için `CFG[\"thk_tol_mm\"]=2.0`."
            if plan["cfg"]["thk_tol_mm"] > 100 else
            "- Kalınlık ikamesi ±%.0f mm." % plan["cfg"]["thk_tol_mm"]),
           ""]
    with open(path, "w", encoding="utf-8") as f:
        f.write("\n".join(md))
    return path


def run(source="auto", offset_mm=(0.0, 0.0, 0.0), clear=True, cfg=None,
        write_report=True, color=True, option_name=OPTION_COLL, report_name=None,
        recolor_stock=False, overlay=True, nest_name=NEST_COLL, archive=True):
    """Uçtan uca: kaynağı çöz → optimize → **koşuyu arşivle** → sahneye kur → rapor yaz.

    Varsayılan kaynak ekrandaki canlı tasarım (`resolve_layout("auto")`) — tasarım
    aracında gördüğün şey optimize edilir, ayrıca dosyaya export etmen gerekmez.
    Arşiv (`runs/<damga>/`) koşunun kalıcı kaydıdır; sahne yalnız görselleştirme.

    `option_name` / `report_name` farklı tasarımları ayrı koleksiyon/rapor olarak tutar.
    `recolor_stock` **deprecated** ve varsayılan olarak kapalı: ham stok koleksiyonu
    envanterin sahnedeki karşılığıdır, bir koşunun çıktısına göre boyanmaz. Hangi parça
    hangi levhadan çıktığı `Nesting_Overlay`'de (parçalar levhanın üstünde, gerçek kesim
    konumunda) ve raporda duruyor."""
    plan = optimize(source, cfg=cfg)
    arch = export_run(plan) if archive else None
    built = build_option(plan, offset_mm=offset_mm, clear=clear, color=color,
                          coll_name=option_name)
    leg = color_stock(plan) if (color and recolor_stock) else None
    nest = build_nesting_overlay(plan, coll_name=nest_name) if overlay else None
    # Rapor koşu klasörüne yazılır (arşivle birlikte kalsın); ayrıca proje kökündeki
    # DESIGN_OPTION.md "en son koşu" olarak tazelenir.
    rep = None
    if write_report:
        rep = report_md(plan, path=_report_path(report_name), source_name=plan["source"],
                        option_name=option_name)
        if arch:
            report_md(plan, path=os.path.join(arch["dir"], "DESIGN_OPTION_%s.md" % arch["stamp"]),
                      source_name=plan["source"], option_name=option_name)
    return {"source": plan["source"], "run": arch["stamp"] if arch else None,
            "run_dir": arch["dir"] if arch else None,
            "objects": built["objects"], "collection": option_name, "cuts": plan["cuts"],
            "area_m2": plan["area_m2"], "full_length": plan["full_length_parts"],
            "missing": plan["missing"], "legend": leg["legend"] if leg else None,
            "nesting": {"placed": nest["placed"], "sheets": nest["sheets"],
                        "errors": nest["errors"]} if nest else None,
            "report": os.path.basename(rep) if rep else None}


def _report_path(report_name):
    if report_name is None:
        return None
    name = report_name if report_name.endswith(".md") else report_name + ".md"
    return os.path.join(kit.PROJECT_DIR, name)
