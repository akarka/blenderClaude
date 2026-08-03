"""cut_optimizer — eldeki stoktan üretilebilir dolap seçeneği (`design_option`).

Bir tasarımı (`panel_layout.json` ya da başka bir layout) alır, elde fiilen bulunan
parçalarla (`Raw_Flat_Manual` koleksiyonu) **en az fire ve en az kesim** ile nasıl
üretilebileceğini hesaplar, sonucu `design_option` koleksiyonunda kurar.

Kullanım (Blender, oturum başına bir kez yükle):
    import sys, importlib
    P = r"F:/PROGRAMCILIK/blenderClaude"
    if P not in sys.path: sys.path.append(P)
    import blender_cabinet_kit as kit, cut_optimizer as opt
    importlib.reload(kit); importlib.reload(opt)

    opt.run()                            # panel_layout.json → design_option
    opt.run(layout="alt_tasarim.json")   # farklı tasarım (aynı algoritma)
    opt.run(offset_mm=(3400, 0, 0))      # orijinalin yanına kurup karşılaştır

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
import bpy, json, os
import blender_cabinet_kit as kit

OPTION_COLL = "design_option"
STOCK_COLL  = "Raw_Flat_Manual"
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

def read_stock(coll=STOCK_COLL):
    """Sahnedeki stok koleksiyonundan levhaları oku → [{name,w,h,t}] (mm, w>=h)."""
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


def read_demand(layout=None):
    """Layout JSON'undan ihtiyaç listesi → (layout, [{id,role,len,depth,thk,ref}])."""
    L = kit.load_layout(layout)
    D = float(L["params"]["depth"]); t = float(L["params"]["thickness"])
    H = float(L["niche"]["H"])
    items = []
    for i, v in enumerate(sorted(L["verticals"], key=lambda a: a["x"]), 1):
        z0, z1 = float(v["z0"]), float(v["z1"])
        items.append({"id": "Vsep_%d" % i, "role": "vertical", "len": z1 - z0,
                      "depth": float(v.get("depth", D)), "thk": t,
                      "max_len": H - z0, "ref": v})
    for i, h in enumerate(sorted(L["horizontals"], key=lambda a: a["z"]), 1):
        x0, x1 = float(h["x0"]), float(h["x1"])
        items.append({"id": "Shelf_%d" % i, "role": "horizontal", "len": x1 - x0,
                      "depth": float(h.get("depth", D)), "thk": t,
                      "max_len": x1 - x0, "ref": h})
    return L, items


# ================= kesim mantığı =================

def _rip(sheet, width, kerf, min_len=0.0):
    """Levhayı `width` genişliğinde şeritlere böl. İki yön denenir; `min_len`'den kısa
    şerit veren yön elenir (uzun parça o levhadan çıkmıyorsa o yön işe yaramaz).
    Kalanlar arasında toplam şerit uzunluğu en yüksek olan seçilir (eşitlikte uzun şerit).
    → {len, count, rem_area} ya da None."""
    best = None
    for L, cross in ((sheet["w"], sheet["h"]), (sheet["h"], sheet["w"])):
        n = int((cross + kerf) // (width + kerf))
        if n < 1 or L + 0.5 < min_len:
            continue
        used = n * width + max(0, n - 1) * kerf
        cand = (n * L, L, n, (cross - used) * L)
        if best is None or cand[:2] > best[:2]:
            best = cand
    if best is None:
        return None
    _, L, n, rem = best
    return {"len": L, "count": n, "rem_area": rem}


def _thk_ok(sheet_t, need_t, tol):
    return abs(sheet_t - need_t) <= tol


def optimize(layout=None, stock=None, cfg=None):
    """Tasarım + stok → üretim planı. Sahneyi değiştirmez (saf hesap)."""
    C = dict(CFG); C.update(cfg or {})
    kerf = C["kerf_mm"]
    L, demand = read_demand(layout)
    sheets = [dict(s) for s in (stock if stock is not None else read_stock())]
    for s in sheets:
        s["used"] = False

    strips = []          # açık şeritler: {sheet,len,left,width,t,pieces[]}
    assign, missing = [], []

    # Uzun parça önce: uzunlar en kıt kaynağı (uzun şerit) seçsin.
    for it in sorted(demand, key=lambda a: -a["len"]):
        need, w, t = it["len"], it["depth"], it["thk"]
        growable = it["role"] in C["grow_roles"]
        lo, hi = need * (1 - C["tol_hi"]), min(need * (1 + C["tol_hi"]), it["max_len"])

        # 1) TAM BOY: açık şeritlerden tolerans bandına düşen var mı (hiç ebatlama yok)
        hit = None
        if growable:
            cands = [s for s in strips
                     if abs(s["width"] - w) < 0.5 and _thk_ok(s["t"], t, C["thk_tol_mm"])
                     and not s["pieces"] and lo <= s["len"] <= hi]
            if cands:
                hit = max(cands, key=lambda s: s["len"])

        # 2) Açık şeritte yer var mı (ebatlama kesimi ile)
        if hit is None:
            fit = [s for s in strips
                   if abs(s["width"] - w) < 0.5 and _thk_ok(s["t"], t, C["thk_tol_mm"])
                   and s["left"] >= need + (kerf if s["pieces"] else 0)]
            if fit:
                s = min(fit, key=lambda s: s["left"])        # best-fit → en az artık
                s["left"] -= need + (kerf if s["pieces"] else 0)
                s["pieces"].append(it["id"])
                assign.append({"part": it["id"], "role": it["role"], "need_mm": round(need),
                               "cut_mm": round(need), "depth_mm": round(w),
                               "from": s["sheet"], "thk_mm": s["t"], "full_length": False})
                continue

        # 3) Yeni levha aç
        if hit is None:
            best_sheet, best_rip, best_score = None, None, None
            for s in sheets:
                if s["used"] or not _thk_ok(s["t"], t, C["thk_tol_mm"]):
                    continue
                r = _rip(s, w, kerf, min_len=(lo if growable else need))
                if r is None:
                    continue
                # skor: tam boy kullanılabiliyorsa öncelik, sonra en az artık
                full = growable and lo <= r["len"] <= hi
                score = (0 if full else 1, abs(r["len"] - need) if full else r["len"] - need)
                if best_score is None or score < best_score:
                    best_sheet, best_rip, best_score = s, r, score
            if best_sheet is None:
                missing.append({"part": it["id"], "need_mm": round(need),
                                "depth_mm": round(w), "thk_mm": t})
                continue
            best_sheet["used"] = True
            for _ in range(best_rip["count"]):
                strips.append({"sheet": best_sheet["name"], "len": best_rip["len"],
                               "left": best_rip["len"], "width": w, "t": best_sheet["t"],
                               "pieces": [], "rem_area": best_rip["rem_area"]})
            open_strips = [s for s in strips if s["sheet"] == best_sheet["name"] and not s["pieces"]]
            hit = open_strips[0] if (growable and lo <= best_rip["len"] <= hi) else None
            if hit is None:
                s = open_strips[0]
                s["left"] -= need
                s["pieces"].append(it["id"])
                assign.append({"part": it["id"], "role": it["role"], "need_mm": round(need),
                               "cut_mm": round(need), "depth_mm": round(w),
                               "from": s["sheet"], "thk_mm": s["t"], "full_length": False})
                continue

        # TAM BOY kullan: şerit bütün olarak parçaya gider
        hit["left"] = 0.0
        hit["pieces"].append(it["id"])
        hit["full"] = True
        it["opt_len"] = hit["len"]
        assign.append({"part": it["id"], "role": it["role"], "need_mm": round(need),
                       "cut_mm": round(hit["len"]), "depth_mm": round(w),
                       "from": hit["sheet"], "thk_mm": hit["t"], "full_length": True,
                       "delta_pct": round((hit["len"] - need) / need * 100, 1)})

    # --- kesim ve fire muhasebesi: yalnız FİİLEN yapılan kesimler sayılır.
    # Bir levhadan 2 şerit lazımsa 2 yarma yapılır; levhanın geri kalanı kesilmeden stokta kalır.
    from collections import defaultdict
    rip_cuts = cross_cuts = 0
    waste_mm2 = offcut_mm2 = 0.0
    by_sheet = defaultdict(list)
    for s in strips:
        by_sheet[s["sheet"]].append(s)
    for _name, ss in by_sheet.items():
        n = len(ss)
        used = [s for s in ss if s["pieces"]]
        if not used:
            continue                                      # levhaya hiç dokunulmadı
        rip_cuts += len(used) if len(used) < n else max(0, n - 1)
        waste_mm2 += len(used) * kerf * ss[0]["len"]      # yarma testere payı
        if len(used) == n:
            waste_mm2 += ss[0]["rem_area"]                # levha bitti → kenar artığı fire
        else:
            offcut_mm2 += (n - len(used)) * ss[0]["len"] * ss[0]["width"]
        for s in used:
            k = len(s["pieces"])
            if s.get("full"):
                continue                                  # tam boy → ebatlama kesimi yok
            cross_cuts += k if s["left"] >= kerf else max(0, k - 1)
            if s["left"] >= C["min_keep_mm"]:
                offcut_mm2 += s["left"] * s["width"]      # kullanılabilir artık
            else:
                waste_mm2 += s["left"] * s["width"]       # fire
    used_strips = [s for s in strips if s["pieces"]]

    part_area = sum(a["cut_mm"] * a["depth_mm"] for a in assign)
    plan = {
        "layout": L,
        "demand": demand,
        "assign": assign,
        "missing": missing,
        "cuts": {"rip": round(rip_cuts), "cross": round(cross_cuts),
                 "total": round(rip_cuts + cross_cuts)},
        "area_m2": {"parts": round(part_area * 1e-6, 3),
                    "waste": round(waste_mm2 * 1e-6, 3),
                    "reusable_offcut": round(offcut_mm2 * 1e-6, 3)},
        "sheets_used": sorted({s["sheet"] for s in used_strips}),
        "full_length_parts": [a["part"] for a in assign if a["full_length"]],
        "cfg": C,
    }
    plan["opt_layout"] = _apply(L, demand)
    return plan


def _apply(L, demand):
    """Optimize edilmiş boyları layout'a işle → yeni (bağımsız) layout dict."""
    out = json.loads(json.dumps(L))
    vs = sorted(out["verticals"], key=lambda a: a["x"])
    for i, v in enumerate(vs, 1):
        it = next((d for d in demand if d["id"] == "Vsep_%d" % i), None)
        if it and "opt_len" in it:
            v["z1"] = round(float(v["z0"]) + it["opt_len"], 1)
            v["length"] = round(it["opt_len"], 1)
    return out


# ================= sahneye kurma =================

def _build(coll, L, mat, off=(0.0, 0.0, 0.0), prefix="OPT"):
    """Layout'u kit'in konvansiyonuyla kur (X=genişlik, Z=yükseklik, arka hizalı derinlik)."""
    D = float(L["params"]["depth"]); t = float(L["params"]["thickness"])
    W = float(L["niche"]["W"]); H = float(L["niche"]["H"])
    ox, oy, oz = off
    if bool(L["params"].get("outer_frame", False)):
        kit._box(coll, mat, prefix + "_Frame_L", ox, ox + t, oy, oy + D, oz, oz + H)
        kit._box(coll, mat, prefix + "_Frame_R", ox + W - t, ox + W, oy, oy + D, oz, oz + H)
    for i, v in enumerate(sorted(L["verticals"], key=lambda a: a["x"]), 1):
        dv = float(v.get("depth", D))
        kit._box(coll, mat, "%s_Vsep_%d" % (prefix, i),
                 ox + v["x"] - t / 2, ox + v["x"] + t / 2,
                 oy + D - dv, oy + D, oz + v["z0"], oz + v["z1"])
    for i, h in enumerate(sorted(L["horizontals"], key=lambda a: a["z"]), 1):
        dh = float(h.get("depth", D))
        kit._box(coll, mat, "%s_Shelf_%d" % (prefix, i),
                 ox + h["x0"], ox + h["x1"], oy + D - dh, oy + D,
                 oz + h["z"] - t / 2, oz + h["z"] + t / 2)


def build_option(plan, offset_mm=(0.0, 0.0, 0.0), clear=True):
    """Planın `opt_layout`'unu `design_option` koleksiyonunda kurar."""
    coll = kit._coll(OPTION_COLL, fresh=clear)
    mat = kit._flat_mat("OptionPanel", OPTION_RGBA)
    _build(coll, plan["opt_layout"], mat, off=offset_mm)
    bpy.context.view_layer.update()
    kit._undo("build design_option")
    return {"collection": OPTION_COLL, "objects": len(coll.objects)}


# ================= rapor =================

def report_md(plan, path=None):
    """Karşılaştırma dökümanı yaz (tasarım ↔ optimize edilmiş ↔ kesim planı)."""
    path = path or os.path.join(kit.PROJECT_DIR, "DESIGN_OPTION.md")
    a = plan["area_m2"]; c = plan["cuts"]
    rows = []
    for x in sorted(plan["assign"], key=lambda r: (r["role"], -r["need_mm"])):
        d = ("%+.1f%%" % x["delta_pct"]) if x.get("delta_pct") is not None and x["full_length"] else "—"
        rows.append("| %s | %s | %d | %d | %s | %d | %s | %s |" % (
            x["part"], x["role"], x["need_mm"], x["cut_mm"], d,
            x["depth_mm"], "%.0f" % x["thk_mm"], "TAM BOY" if x["full_length"] else "ebatlanır"))
    md = [
        "# DESIGN_OPTION.md — stok kısıtlı üretim seçeneği",
        "",
        "`cut_optimizer.run()` çıktısı. Kaynak tasarım → `panel_layout.json`, "
        "stok → `Raw_Flat_Manual` (bkz. [PARTS_INVENTORY.md](PARTS_INVENTORY.md)).",
        "Geometri Blender'da **`design_option`** koleksiyonunda.",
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
    md += ["", "## Kısıtlar", "",
           "- Derinlik (dolap eni) ve raf z-seviyeleri **değiştirilmedi**.",
           "- Yatay raf boyları ayraç aralıklarından gelir → sabit.",
           "- Yalnız dikey ayraçlar tam boy stok için ±%d%% uzatıldı (niş yüksekliği aşılmadı)."
           % int(plan["cfg"]["tol_hi"] * 100),
           ("- Kalınlık **kısıt değil** (serbest ikame) — kullanılan gerçek kalınlık "
            "yukarıdaki tabloda. Sıkılaştırmak için `CFG[\"thk_tol_mm\"]=2.0`."
            if plan["cfg"]["thk_tol_mm"] > 100 else
            "- Kalınlık ikamesi ±%.0f mm." % plan["cfg"]["thk_tol_mm"]),
           ""]
    with open(path, "w", encoding="utf-8") as f:
        f.write("\n".join(md))
    return path


def run(layout=None, offset_mm=(0.0, 0.0, 0.0), clear=True, cfg=None, write_report=True):
    """Uçtan uca: optimize → design_option kur → rapor yaz. Kompakt özet döner."""
    plan = optimize(layout, cfg=cfg)
    built = build_option(plan, offset_mm=offset_mm, clear=clear)
    rep = report_md(plan) if write_report else None
    return {"objects": built["objects"], "cuts": plan["cuts"], "area_m2": plan["area_m2"],
            "full_length": plan["full_length_parts"], "missing": plan["missing"],
            "sheets_used": plan["sheets_used"], "report": os.path.basename(rep) if rep else None}
