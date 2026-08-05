"""blender_cabinet_kit — niş dolabı tasarım akışı için yeniden kullanılabilir sekanslar.

Blender'da bir kez (oturum başına) yükle:
    import sys, importlib
    P = r"C:/Users/ONCUOGLU/Documents/Kadir/projects/blenderClaude"
    if P not in sys.path: sys.path.append(P)
    import blender_cabinet_kit as kit
    importlib.reload(kit)          # dosyadaki son değişiklikleri al

Sonra istediğin metodu çağır:
    kit.import_layout()            # sahneyi temizle + panel_layout.json'dan dik dolabı kur
    kit.flatten()                  # panellerin yere yatık, yan yana kopyalarını diz
    kit.rebuild()                  # import_layout + flatten (en sık iterasyon adımı)
    kit.summary()                  # mevcut durumu döndür (yıkıcı değil)
    kit.clear_scene()              # her şeyi sil

Not: her yıkıcı/üretici metod sonunda bir undo adımı (`undo_push`) itilir — bu, bpy.data
ile yaratılan objelerin MCP çağrıları arasında kalıcı olması için gereklidir (bu tuzak
AGENTS.md'ye de eklenmeli).
"""
import bpy, json, os, time, threading, http.server

# ---- sabitler ----
PROJECT_DIR = os.path.dirname(__file__) if "__file__" in globals() \
    else r"C:/Users/ONCUOGLU/Documents/Kadir/projects/blenderClaude"
DEFAULT_JSON = os.path.join(PROJECT_DIR, "panel_layout.json")
LIVE_JSON    = os.path.join(PROJECT_DIR, "live_layout.json")   # canlı tasarımın disk kopyası

ASSEMBLY_COLL = "Designed_Cabinet"     # dik kurulan dolap
LIVE_COLL     = "Live_Preview"         # canlı güncelleme burayı kurar, Designed_Cabinet'a dokunmaz
FLAT_COLL     = "Cut_Layout_Flat"      # yere yatık dizilim
CONTEXT_COLL  = "Target_Space"         # sabit hedef hacim (hol sağ duvarı)
WOOD_MAT      = "Wood_Panel"
WOOD_RGBA     = (0.55, 0.33, 0.17, 1.0)
# tasarım aracındaki renklerle eşleşsin diye ayrı malzemeler (arkalık yeşil, kapak mor)
CASE_RGBA     = (0.62, 0.45, 0.28, 1.0)   # modül gövdesi (yan/alt/üst panel)
BACK_RGBA     = (0.37, 0.48, 0.39, 1.0)   # arkalık
DOOR_RGBA     = (0.49, 0.42, 0.66, 1.0)   # kapak
MM = 0.001                              # mm -> m

# Kit'in kurduğu geometri TÜREVDİR: tek kaynak layout JSON'u (tasarım aracı / live_layout).
# Blender'da bir paneli elle kaydırmak o kaynağı değiştirmez — sahne sessizce tasarımdan
# ayrışır ve bir sonraki import_layout() değişikliği hiçbir uyarı vermeden siler. Bu yüzden
# üretilen her şey KİLİTLİ doğar: seçilemez + taşınamaz/döndürülemez/ölçeklenemez.
# Bilerek oynamak istersen: kit.unlock() → işini gör → kit.lock().
LOCK_BUILT = True

# Sabit hedef hacim — fotoğraftaki küçük holün SAĞ duvarındaki iş alanı.
# Ölçüler sahada ölçülünce buradan güncellenir (parametrik: tek yerden değişir).
#   W: duvar boyunca genişlik, H: tavan yüksekliği,
#   D: dolabın kullandığı derinlik, corridor_D: koridorun toplam derinliği (geçiş payı dahil).
TARGET_SPACE = {"W": 3100, "H": 2400, "D": 300, "corridor_D": 600,
                "wall_t": 50, "floor_t": 30}

# Kat planı bağlamı (CORRIDOR 5,5 m²). Kabin duvarı = 310 cm (=TARGET_SPACE.W).
# BASİT tutuldu: sadece duvarlar + kapı boşlukları. Karşı duvar (4. duvar, diğer oda
# kapıları) YOK. Kapı kanadı/açılım yayı YOK.
#   corridor_width: kabin duvarına dik koridor genişliği (5.5m²/3.1m ≈ 1774)
#   Uç duvar kapıları: wall = "left_end" (giriş ucu) | "right_end" (banyo ucu)
#     gap_from_wall = kabin duvarından (Y=0) kapı boşluğunun başına mesafe (mm)
#     width = kapı boşluğu genişliği (mm). Boşluk tam yükseklik (lento yok — basit).
PLAN = {
    "corridor_width": 1774,
    "door_height": 2100,      # kapı boşluğu yüksekliği; üstü lento (kapı üstü duvar) ile kapanır
    "openings": [
        {"name": "Entrance", "wall": "left_end",  "gap_from_wall": 250, "width": 680},
        {"name": "Bathroom", "wall": "right_end", "gap_from_wall": 250, "width": 791},
    ],
}
PLAN_COLL = "Plan_Context"


# ================= düşük seviye yardımcılar =================
def _undo(msg):
    try:
        bpy.ops.ed.undo_push(message=msg)
    except Exception:
        pass

def _wood():
    m = bpy.data.materials.get(WOOD_MAT)
    if m is None:
        m = bpy.data.materials.new(WOOD_MAT); m.use_nodes = True
        b = m.node_tree.nodes.get("Principled BSDF")
        if b:
            b.inputs["Base Color"].default_value = WOOD_RGBA
        m.diffuse_color = WOOD_RGBA
    return m

def _wipe_coll(c):
    """Koleksiyonu objeleri ve ALT koleksiyonlarıyla birlikte siler (öksüz mesh bırakmaz)."""
    for ch in list(c.children):
        _wipe_coll(ch)
    for o in list(c.objects):
        me = o.data
        bpy.data.objects.remove(o, do_unlink=True)
        if me and me.users == 0:
            bpy.data.meshes.remove(me)
    bpy.data.collections.remove(c)

def _lock_obj(ob, on=True):
    """Tek objenin kilidi. hide_select asıl korumadır (transform kilitleri gizmo'yu da kapatır)."""
    ob.hide_select = on
    ob.lock_location = (on,) * 3
    ob.lock_rotation = (on,) * 3
    ob.lock_scale = (on,) * 3
    return ob

def _lock_coll(c, on=True, recursive=True):
    """Koleksiyon + içindeki her şey. Koleksiyon seviyesi Outliner'daki tek düğmedir."""
    c.hide_select = on
    for o in c.objects:
        _lock_obj(o, on)
    if recursive:
        for ch in c.children:
            _lock_coll(ch, on, True)
    return c

def _coll(name, fresh=False, parent=None):
    """Koleksiyon getir/yarat. parent verilirse onun altına, yoksa sahne köküne bağlanır.
    LOCK_BUILT açıkken her çağrıda kilit yeniden dayatılır — rebuild sonrası da kilitli kalsın."""
    c = bpy.data.collections.get(name)
    if c and fresh:
        _wipe_coll(c); c = None
    if c is None:
        c = bpy.data.collections.new(name)
        (parent or bpy.context.scene.collection).children.link(c)
    if LOCK_BUILT:
        c.hide_select = True          # objeler _box()'ta kilitleniyor, burada yalnız kap
    return c

def _box(coll, mat, name, x0, x1, y0, y1, z0, z1):
    """Eksen hizalı kutu (mm cinsinden sınırlarla). Panel = ince bir kutu."""
    vs = [(x0,y0,z0),(x1,y0,z0),(x1,y1,z0),(x0,y1,z0),
          (x0,y0,z1),(x1,y0,z1),(x1,y1,z1),(x0,y1,z1)]
    vs = [(x*MM, y*MM, z*MM) for (x, y, z) in vs]
    fs = [(0,1,2,3),(4,5,6,7),(0,1,5,4),(1,2,6,5),(2,3,7,6),(3,0,4,7)]
    me = bpy.data.meshes.new(name); me.from_pydata(vs, [], fs); me.update()
    ob = bpy.data.objects.new(name, me); ob.data.materials.append(mat)
    coll.objects.link(ob)
    if LOCK_BUILT:
        _lock_obj(ob)
    return ob

def _dims_mm(o):
    """Objenin kenarlarını [kalınlık, derinlik, uzunluk] (artan) mm olarak döndür."""
    d = o.dimensions
    return sorted([d.x/MM, d.y/MM, d.z/MM])

def _flat_mat(name, rgba):
    m = bpy.data.materials.get(name)
    if m is None:
        m = bpy.data.materials.new(name); m.use_nodes = True
        b = m.node_tree.nodes.get("Principled BSDF")
        if b:
            b.inputs["Base Color"].default_value = rgba
            if "Roughness" in b.inputs:
                b.inputs["Roughness"].default_value = 0.9
        m.diffuse_color = rgba
    return m


# ================= yüksek seviye metodlar =================
def clear_scene():
    """Tüm objeleri/koleksiyonları ve öksüz veriyi siler."""
    n = len(bpy.data.objects)
    for o in list(bpy.data.objects):
        bpy.data.objects.remove(o, do_unlink=True)
    for c in list(bpy.data.collections):
        bpy.data.collections.remove(c)
    for m in list(bpy.data.meshes):
        if m.users == 0:
            bpy.data.meshes.remove(m)
    for mat in list(bpy.data.materials):
        if mat.users == 0:
            bpy.data.materials.remove(mat)
    _undo("clear_scene")
    return {"removed_objects": n}

def build_context():
    """Sabit hedef hacmi kurar (hol sağ duvarı): niş sınırı (wireframe) + arka duvar + zemin.
    TARGET_SPACE sabitinden okur; dolap bunun içine yerleşir (Y: 0 ön yüz .. D dolap arkası/duvar)."""
    T = TARGET_SPACE
    W, H, D = T["W"], T["H"], T["D"]
    wt, ft = T["wall_t"], T["floor_t"]
    coll = _coll(CONTEXT_COLL, fresh=True)

    # niş sınırı — yarı saydam yerine sağlam/versiyon-bağımsız WIREFRAME kutu
    b = _box(coll, _flat_mat("Bounds", (0.55, 0.60, 0.68, 1.0)),
             "Niche_Bounds", 0, W, 0, D, 0, H)
    b.display_type = 'WIRE'; b.hide_select = True
    # sağ duvar (dolabın arkası buna dayanır): Y = D .. D+wt
    w = _box(coll, _flat_mat("Wall", (0.88, 0.88, 0.88, 1.0)),
             "Wall_Right", 0, W, D, D + wt, 0, H); w.hide_select = True
    # zemin: dolabın önündeki geçiş alanını da kapsar
    fl = _box(coll, _flat_mat("Floor", (0.70, 0.70, 0.72, 1.0)),
              "Floor", -900, W, -900, D + wt, -ft, 0); fl.hide_select = True
    bpy.context.view_layer.update(); _undo("build_context")
    return {"target_space": T, "objects": [o.name for o in coll.objects]}

def build_plan():
    """BASİT plan bağlamı: iki uç duvar (giriş + banyo ucu) + kapı boşlukları.
    Karşı duvar (4.) yapılmaz. Konumlar PLAN sabitinden; kolayca düzeltilir."""
    T = TARGET_SPACE; P = PLAN
    W, H, D, wt = T["W"], T["H"], T["D"], T["wall_t"]
    CW = P["corridor_width"]; DH = P["door_height"]
    coll = _coll(PLAN_COLL, fresh=True)
    mat = _flat_mat("Wall", (0.88, 0.88, 0.88, 1.0))
    Ylo, Yhi = -CW, D + wt           # uç duvarın kapladığı Y aralığı
    for op in P["openings"]:
        x0, x1 = (-wt, 0) if op["wall"] == "left_end" else (W, W + wt)
        gnear = -op["gap_from_wall"]                 # boşluğun kabine yakın ucu
        gfar  = -(op["gap_from_wall"] + op["width"])  # uzak ucu
        gfar = max(Ylo, gfar); gnear = min(Yhi, gnear)
        if gfar > Ylo:                               # boşluğun uzak yanındaki duvar (tam boy)
            _box(coll, mat, op["name"] + "_A", x0, x1, Ylo, gfar, 0, H)
        if Yhi > gnear:                              # yakın yanındaki duvar (tam boy)
            _box(coll, mat, op["name"] + "_B", x0, x1, gnear, Yhi, 0, H)
        if H > DH:                                   # kapı üstü duvar (lento) — boşluğun üstü
            _box(coll, mat, op["name"] + "_Lintel", x0, x1, gfar, gnear, DH, H)
    bpy.context.view_layer.update(); _undo("build_plan")
    return {"corridor_width": CW, "walls": [o.name for o in coll.objects]}

def load_layout(path=None):
    """panel_layout.json (v2) içeriğini dict olarak döndür."""
    path = path or DEFAULT_JSON
    with open(path, "r", encoding="utf-8") as f:
        return json.load(f)

def _params(L):
    """Layout'un ortak ölçülerini çöz. Derinlik ekseni konvansiyonu:
    Y=0 ön yüz (koridor), Y=D arka duvar. Parçalar ARKADA hizalı, öne doğru uzar.
    Arkalık varsa gövdenin arka hizası back_plane'e (D - arkalık) çekilir — yoksa
    arkalık duvarın içine girerdi."""
    P = L.get("params", {})
    D = float(P.get("depth", 300.0))
    t = float(P.get("thickness", 18.0))
    bp = float(P.get("back_plane", D))                 # gövdenin arka hizası
    bt = float(P.get("back_thickness", max(0.0, D - bp)))
    return {
        "W": float(L["niche"]["W"]), "H": float(L["niche"]["H"]),
        "D": D, "t": t, "back_plane": bp, "back_t": bt,
        "frame_t": float(P.get("frame_thickness", t)),
        "outer": bool(P.get("outer_frame", True)),
        "door_t": float(P.get("door_thickness", t)),
        "door_mode": P.get("door_mode", "overlay"),
    }

_KIND_TAG  = {"verticals": "Vsep", "horizontals": "Shelf", "backs": "Back", "doors": "Door"}
_KIND_ROLE = {"verticals": "vertical", "horizontals": "horizontal",
              "backs": "back", "doors": "door"}

# Parçaların SIRASI kimliği belirler (Vsep_1, Vsep_2 …) — kesim planı bu kimlikle
# eşleştiği için sıralama tek yerden gelmeli, yoksa talep ile sahne ayrışır.
def sort_parts(items, kind):
    if kind == "verticals":
        return sorted(items, key=lambda a: a["x"])
    if kind == "horizontals":
        return sorted(items, key=lambda a: a["z"])
    return list(items)


def module_carcass(m, P):
    """Modülün KENDİ gövde panelleri (yan/alt/üst) — modül yereli koordinatta.
    Hem sahneye kurma hem kesim talebi buradan türer; bunlar da levhadan çıkan
    gerçek parçalar olduğu için tek kaynaktan gelmeleri şart."""
    if not m.get("carcass"):
        return []
    t = P["t"]; bp = P["back_plane"]
    mw = float(m["w"]); mh = float(m["h"])
    ds = [float(o.get("depth", bp)) for o in (m.get("verticals", []) + m.get("horizontals", []))]
    cd = max(ds) if ds else bp                     # gövde en derin üyeyi kapsasın
    out = []
    for tag, x0, x1, z0, z1 in (("Case_L", 0, t, 0, mh), ("Case_R", mw-t, mw, 0, mh),
                                ("Case_B", t, mw-t, 0, t), ("Case_T", t, mw-t, mh-t, mh)):
        if x1 <= x0 or z1 <= z0:
            continue
        vert = tag in ("Case_L", "Case_R")
        out.append({"tag": tag, "x0": x0, "x1": x1, "z0": z0, "z1": z1,
                    "depth": cd, "vertical": vert,
                    "len": (z1 - z0) if vert else (x1 - x0)})
    return out


def _deco_apply(deco, pid, role, mat, name):
    """İsteğe bağlı süsleme kancası: `deco(pid, role) -> (materyal, ad_eki)`.
    cut_optimizer renk kodunu ve `__<kaynak levha>` izlenebilirlik ekini buradan verir;
    böylece geometri tek builder'dan çıkar, adlandırma ayrışamaz."""
    if deco is None:
        return mat, name
    r = deco(pid, role)
    if not r:
        return mat, name
    return (r[0] or mat), (name + r[1] if r[1] else name)


def _build_parts(coll, mat, pfx, items, kind, P, ox=0.0, oz=0.0, out=None, mid="", deco=None):
    """Bir parça listesini kur. ox/oz modül origin'i (lokal → dünya koordinatı).

    Adlandırma tek kaynaktan: parça kimliği `mid + <Tag>_<i>` (modül kapsamlı, dış
    önekten bağımsız), sahne adı `pfx + kimlik`. Kesim planı bu kimliği kullanır."""
    t = P["t"]; bp = P["back_plane"]; D = P["D"]
    out = out if out is not None else []
    role = _KIND_ROLE[kind]

    def emit(i, x0, x1, y0, y1, z0, z1, length, ref, depth):
        pid = "%s%s_%d" % (mid, _KIND_TAG[kind], i)
        m2, nm = _deco_apply(deco, pid, role, mat, pfx + pid)
        _box(coll, m2, nm, x0, x1, y0, y1, z0, z1)
        out.append({"id": pid, "name": nm, "role": role, "len": length,
                    "depth": depth, "ref": ref})

    if kind == "verticals":
        for i, v in enumerate(sort_parts(items, kind), 1):
            dv = float(v.get("depth", bp))
            emit(i, ox+v["x"]-t/2, ox+v["x"]+t/2, bp-dv, bp, oz+v["z0"], oz+v["z1"],
                 float(v["z1"])-float(v["z0"]), v, dv)
    elif kind == "horizontals":
        for i, h in enumerate(sort_parts(items, kind), 1):
            dh = float(h.get("depth", bp))
            emit(i, ox+h["x0"], ox+h["x1"], bp-dh, bp, oz+h["z"]-t/2, oz+h["z"]+t/2,
                 float(h["x1"])-float(h["x0"]), h, dh)
    elif kind == "backs":
        for i, b in enumerate(items, 1):                # arkalık duvara dayanır: back_plane .. D
            emit(i, ox+b["x0"], ox+b["x1"], bp, max(D, bp+P["back_t"]),
                 oz+b["z0"], oz+b["z1"], float(b["x1"])-float(b["x0"]), b, P["back_t"])
    elif kind == "doors":
        dt = P["door_t"]
        y0, y1 = (0.0, dt) if P["door_mode"] == "inset" else (-dt, 0.0)
        for i, d in enumerate(items, 1):                # tam örtü öne taşar, gömme niş içine girer
            emit(i, ox+d["x0"], ox+d["x1"], y0, y1, oz+d["z0"], oz+d["z1"],
                 float(d["x1"])-float(d["x0"]), d, dt)
    return out

def module_id(m, idx):
    """Modülün kimliği — koleksiyon adı ve parça kimliklerinin öneki."""
    return str(m.get("name") or "M%d" % idx)


def _build_module(parent, m, P, prefix, idx, deco=None):
    """Bir modülü KENDİ alt koleksiyonunda kurar. Üye koordinatları modüle görelidir;
    origin (x,z) burada dünya koordinatına çevrilir."""
    name = module_id(m, idx)
    cname = prefix + name
    coll = _coll(cname, fresh=True, parent=parent)
    mid = name + "_"
    ox, oz = float(m.get("x", 0.0)), float(m.get("z", 0.0))
    bp = P["back_plane"]
    panels = []
    cm = _flat_mat("Case_Panel", CASE_RGBA)
    for c in module_carcass(m, P):                 # gövde panelleri de kesilen parçalar
        pid = mid + c["tag"]
        m2, nm = _deco_apply(deco, pid, "case", cm, prefix + pid)
        _box(coll, m2, nm, ox+c["x0"], ox+c["x1"], bp-c["depth"], bp, oz+c["z0"], oz+c["z1"])
        panels.append({"id": pid, "name": nm, "role": "case", "len": c["len"],
                       "depth": c["depth"], "ref": c})
    _build_parts(coll, _wood(), prefix, m.get("verticals", []), "verticals", P, ox, oz, panels, mid, deco)
    _build_parts(coll, _wood(), prefix, m.get("horizontals", []), "horizontals", P, ox, oz, panels, mid, deco)
    _build_parts(coll, _flat_mat("Back_Panel", BACK_RGBA), prefix, m.get("backs", []), "backs", P, ox, oz, panels, mid, deco)
    _build_parts(coll, _flat_mat("Door_Panel", DOOR_RGBA), prefix, m.get("doors", []), "doors", P, ox, oz, panels, mid, deco)
    return {"collection": cname, "objects": len(coll.objects), "panels": len(panels)}

def import_layout(path=None, clear=True, context=True, plan=True, data=None, dest_coll=None,
                  prefix="", deco=None):
    """JSON'dan dik dolabı kurar.
    v4: `modules[]` varsa her modül KENDİ alt koleksiyonuna kurulur (üye koordinatları
    modüle göreli, origin burada dünyaya çevrilir) — gövde, arkalık ve kapak dahil.
    v1–v3: modül yoksa üst seviyedeki düz listelerden tek koleksiyon kurulur.
    context=True hedef hacmi (Target_Space), plan=True uç duvar+kapı boşluklarını kurar.
    data verilirse dosya yerine doğrudan o dict kullanılır (canlı güncelleme için).
    dest_coll verilirse dolap ASSEMBLY_COLL yerine o koleksiyona kurulur (örn. LIVE_COLL).
    prefix verilirse obje/koleksiyon adlarının başına eklenir (adlar dosya-geneli benzersiz
    olduğundan, ASSEMBLY_COLL ile aynı isimlerin .001'e düşmesini önler)."""
    L = data if data is not None else load_layout(path)
    if clear:
        clear_scene()
    if context:
        build_context()
    if plan:
        build_plan()
    P = _params(L)
    W, H, ft = P["W"], P["H"], P["frame_t"]
    coll = _coll(dest_coll or ASSEMBLY_COLL, fresh=True)
    mat = _wood()
    panels = []
    if P["outer"]:                       # niş çerçevesi modüllerin dışında, üst koleksiyonda
        ix0, ix1 = ft, W - ft
        for n, x0, x1, z0, z1 in (("Frame_L", 0, ft, 0, H), ("Frame_R", W-ft, W, 0, H),
                                  ("Frame_B", ix0, ix1, 0, ft), ("Frame_T", ix0, ix1, H-ft, H)):
            m2, nm = _deco_apply(deco, n, "frame", mat, prefix+n)
            _box(coll, m2, nm, x0, x1, P["back_plane"]-P["D"], P["back_plane"], z0, z1)
            panels.append({"id": n, "name": nm, "role": "frame",
                           "len": max(x1-x0, z1-z0), "depth": P["D"], "ref": None})
    mods = L.get("modules") or []
    built = []
    if mods:
        for i, m in enumerate(mods, 1):
            # `hidden` yalnız tasarım aracının çizimini ilgilendirir; geometri burada
            # yine kurulur — görünürlük Blender'ın kendi koleksiyon ayarlarıyla yönetilir.
            built.append(_build_module(coll, m, P, prefix, i, deco))
    else:                                # v1–v3: düz listeler, dünya koordinatında
        for k in ("verticals", "horizontals", "backs", "doors"):
            _build_parts(coll, mat if k in ("verticals", "horizontals") else
                         _flat_mat("Back_Panel" if k == "backs" else "Door_Panel",
                                   BACK_RGBA if k == "backs" else DOOR_RGBA),
                         prefix, L.get(k, []), k, P, out=panels, deco=deco)
    bpy.context.view_layer.update(); _undo("import_layout")
    return {"source": os.path.basename(path or DEFAULT_JSON), "version": L.get("version"),
            "outer_frame": P["outer"], "back_plane": P["back_plane"],
            "modules": built, "panel_count": len(panels) + sum(b["panels"] for b in built),
            "objects": len(coll.all_objects)}


# ---- kesim planı için talep listesi -------------------------------------------------
# Sahneye kurma ile aynı sıralama/kimlik/derinlik kurallarını kullanır; ikisi
# ayrışırsa kesim planı sessizce yanlış parçayı raporlar.
def demand_list(L):
    """Layout → [{id, role, len, depth, thk, max_len, module, ref}] (mm).
    v4'te modülleri gezer (koordinat modüle göreli → `len` zaten yerel ölçü),
    v1–v3'te üst seviyedeki düz listeleri okur."""
    P = _params(L)
    t = P["t"]
    out = []

    def add(pid, role, length, depth, max_len, ref, mod=None, thk=None, min_len=0.0):
        out.append({"id": pid, "role": role, "len": float(length), "depth": float(depth),
                    "thk": float(thk if thk is not None else t), "max_len": float(max_len),
                    "min_len": float(min_len), "module": mod, "ref": ref})

    def vert_min(container, v):
        """Dikey KISALIRSA üstüne oturan raf boşta kalır. Alt sınır: o dikeyi kesen
        en yüksek rafın üst yüzü. (max_len ile birlikte iki yönlü sınır.)"""
        vx = float(v["x"]); z0 = float(v["z0"]); z1 = float(v["z1"]); top = 0.0
        for h in container.get("horizontals", []):
            if float(h["x0"]) <= vx + t/2 + 0.5 and float(h["x1"]) >= vx - t/2 - 0.5:
                z = float(h["z"]) + t/2
                if z0 - 0.5 <= z <= z1 + 0.5 and z > top:
                    top = z
        return max(0.0, top - z0)

    def scan(items, kind, mid, mh, mw, mod, container):
        role = _KIND_ROLE[kind]
        for i, o in enumerate(sort_parts(items, kind), 1):
            pid = "%s%s_%d" % (mid, _KIND_TAG[kind], i)
            if kind == "verticals":
                ln = float(o["z1"]) - float(o["z0"])
                # üst sınır MODÜLÜN yüksekliği (niş değil): dikey modülün dışına taşmasın
                add(pid, role, ln, float(o.get("depth", P["back_plane"])),
                    mh - float(o["z0"]), o, mod, min_len=vert_min(container, o))
            elif kind == "horizontals":
                ln = float(o["x1"]) - float(o["x0"])
                add(pid, role, ln, float(o.get("depth", P["back_plane"])), ln, o, mod)
            else:                                  # backs / doors — esnemez, boyu sabit
                ln = float(o["x1"]) - float(o["x0"])
                hgt = float(o["z1"]) - float(o["z0"])
                add(pid, role, max(ln, hgt), min(ln, hgt), max(ln, hgt), o, mod,
                    thk=P["back_t"] if kind == "backs" else P["door_t"])

    mods = L.get("modules") or []
    if mods:
        for idx, m in enumerate(mods, 1):
            name = module_id(m, idx); mid = name + "_"
            mw, mh = float(m["w"]), float(m["h"])
            for c in module_carcass(m, P):         # gövde panelleri de kesilir
                add(mid + c["tag"], "case", c["len"], c["depth"],
                    mh if c["vertical"] else mw, c, name)
            for k in ("verticals", "horizontals", "backs", "doors"):
                scan(m.get(k, []), k, mid, mh, mw, name, m)
    else:
        H, W = P["H"], P["W"]
        for k in ("verticals", "horizontals", "backs", "doors"):
            scan(L.get(k, []), k, "", H, W, None, L)
    return out

def flatten(gap=60.0, y0=-700.0, sort=True, clear=True):
    """Dik dolabın panellerini yere yatık, yan yana kopyalar (Cut_Layout_Flat).
    Her panel gerçek ölçüsünden (uzunluk × derinlik × kalınlık) yeniden kurulur."""
    src = bpy.data.collections.get(ASSEMBLY_COLL)
    if src is None:
        raise Exception("%s yok — önce import_layout() çağır." % ASSEMBLY_COLL)
    coll = _coll(FLAT_COLL, fresh=clear); mat = _wood()
    items = []
    for o in src.all_objects:         # all_objects → modül alt koleksiyonları da dahil
        a = _dims_mm(o)               # [kalınlık, derinlik, uzunluk]
        items.append((o.name, a[2], a[1], a[0]))
    if sort:
        items.sort(key=lambda a: -a[1])
    cur = 0.0; placed = []
    for (name, length, depth, thk) in items:
        _box(coll, mat, "Flat_" + name, cur, cur+length, y0, y0+depth, 0.0, thk)
        placed.append({"name": name, "length_mm": round(length), "depth_mm": round(depth)})
        cur += length + gap
    bpy.context.view_layer.update(); _undo("flatten")
    area = sum(p["length_mm"] * p["depth_mm"] for p in placed) * 1e-6
    return {"flat_panels": len(placed), "row_length_mm": round(cur - gap),
            "total_area_m2": round(area, 3), "pieces": placed}

def clear_flat():
    """Sadece yatık dizilimi siler, dik dolabı korur."""
    if FLAT_COLL in bpy.data.collections:
        _coll(FLAT_COLL, fresh=True)
        bpy.data.collections.remove(bpy.data.collections[FLAT_COLL])
        _undo("clear_flat")
        return {"cleared": FLAT_COLL}
    return {"cleared": None}

def rebuild(**flatten_kw):
    """En sık iterasyon: JSON'u yeniden oku, dik dolabı kur, sonra yatık dizilimi çıkar."""
    r1 = import_layout()
    r2 = flatten(**flatten_kw)
    return {"import": r1, "flatten": r2}

def summary():
    """Mevcut sahne durumunu döndürür (yıkıcı değil)."""
    def pack(c):
        out = []
        if c:
            for o in c.all_objects:          # modül alt koleksiyonları dahil
                s = _dims_mm(o)
                out.append({"name": o.name, "length_mm": round(s[2]),
                            "depth_mm": round(s[1]), "thk_mm": round(s[0])})
        return out
    a = bpy.data.collections.get(ASSEMBLY_COLL)
    f = bpy.data.collections.get(FLAT_COLL)
    ap = pack(a)
    area = sum(p["length_mm"] * p["depth_mm"] for p in ap) * 1e-6
    mods = [c.name for c in (a.children if a else [])]
    return {"assembly": {"objects": len(ap), "panels": ap, "panel_area_m2": round(area, 3),
                         "modules": mods},
            "flat_present": f is not None,
            "context_present": bpy.data.collections.get(CONTEXT_COLL) is not None,
            "target_space": TARGET_SPACE,
            "total_objects": len(bpy.data.objects)}

# ---- kilit ---------------------------------------------------------------------------
# Kit'in ürettiği koleksiyonlar. Modül alt koleksiyonları (Live_M4, M1_...) bunların
# ÇOCUĞU olduğundan ayrıca sayılmaz — _lock_coll özyinelemeli iner.
KIT_COLLS = (ASSEMBLY_COLL, LIVE_COLL, FLAT_COLL, CONTEXT_COLL, PLAN_COLL)

def lock(on=True, colls=None):
    """Kit geometrisini kilitler/açar. Argümansız: hepsini kilitle.

    Bu değişiklikten önce kurulmuş sahneleri de düzeltir (kilit yalnız yeni
    üretilene değil, halihazırda duranlara da uygulanır).
    """
    names = colls or KIT_COLLS
    touched = []
    for n in names:
        c = bpy.data.collections.get(n)
        if c is not None:
            _lock_coll(c, on)
            touched.append({"collection": n, "objects": len(c.all_objects)})
    return {"locked": bool(on), "collections": touched,
            "total_objects": sum(t["objects"] for t in touched)}

def unlock(colls=None):
    """Bilerek elle oynamak için aç. UYARI: burada yaptığın taşıma layout JSON'una
    GERİ YAZILMAZ; bir sonraki import_layout()/canlı güncelleme onu siler."""
    return lock(False, colls)

def lock_status():
    """Hangi koleksiyon kilitli, kaç obje kilit dışında kalmış — ayrışmanın tek adresi."""
    out = []
    for n in KIT_COLLS:
        c = bpy.data.collections.get(n)
        if c is None:
            continue
        loose = [o.name for o in c.all_objects if not o.hide_select]
        out.append({"collection": n, "coll_locked": c.hide_select,
                    "objects": len(c.all_objects), "unlocked_objects": loose})
    return {"lock_built": LOCK_BUILT, "collections": out}


# ================= CANLI GÜNCELLEME (yerel HTTP server) =================
# Tarayıcıdaki tasarım aracı, her değişiklikte layout JSON'unu POST /layout ile gönderir.
# bpy thread-safe olmadığından: server thread yalnız kuyruğa yazar; bir bpy.app.timers
# geri çağrısı (ANA thread) kuyruğu boşaltıp import_layout(data=..., dest_coll=LIVE_COLL) ile
# LIVE_COLL koleksiyonuna uygular — Designed_Cabinet (import_layout()/rebuild() çıktısı) korunur.
# GET / → tasarım aracını (panel_separator_designer.html) da servis eder → aynı origin, CORS yok.
# Canlı kanalın durumu modül namespace'inde DEĞİL, reload'dan sağ çıkan ortak bir
# sözlükte tutulur. Sebebi somut bir tuzak: `importlib.reload(kit)` modül global'lerini
# yeniler ama çalışan server thread'ini ve timer'ı öldürmez. Durum modülde olsaydı yeni
# örnek eski server'ı ne durdurabilir ne de görebilirdi; `allow_reuse_address` yüzünden
# ikinci server aynı porta SESSİZCE bağlanır, POST'lar hangi listener'a düşerse oraya
# gider ve ölü modülün kuyruğunda kaybolur — tarayıcı "ok" alır, Blender'a hiçbir şey
# ulaşmaz. Ortak sözlükle: kuyruk tek nesne (öksüz handler bile doğru yere yazar),
# stop_serve eski httpd/timer'ı bulup kapatır.
_STATE = bpy.app.driver_namespace.setdefault("_cabinet_kit_live", {
    "srv": {"httpd": None, "thread": None, "timer": None, "port": None},
    "inbox": [], "lock": threading.Lock(),
    "live": {"layout": None, "at": None},
})
_SRV   = _STATE["srv"]
_INBOX = _STATE["inbox"]
_LOCK  = _STATE["lock"]

# Ekrandaki tasarımın SON hali. Yalnız Live_Preview geometrisi değil, layout'un KENDİSİ
# saklanır: kesim planı "gördüğüm şeyi optimize et" diyebilsin diye. Ayrıca her uygulamada
# LIVE_JSON'a yazılır → modül reload'u, Blender yeniden başlatması ve tarayıcının kapanması
# tasarımı düşürmez. (Tarayıcıdan JSON kazımak çözüm değil: kaynak burada tek olmalı.)
_LIVE = _STATE["live"]


def live_layout(fallback=True):
    """Tasarım aracının gönderdiği son layout (bağımsız kopya) — yoksa None.
    `fallback` ile bellek boşsa LIVE_JSON disk kopyası okunur."""
    L = _LIVE["layout"]
    if L is None and fallback and os.path.exists(LIVE_JSON):
        try:
            with open(LIVE_JSON, "r", encoding="utf-8") as f:
                d = json.load(f)
            _LIVE["layout"] = d.get("layout"); _LIVE["at"] = d.get("at")
            L = _LIVE["layout"]
        except Exception as e:
            print("[cabinet_kit] live_layout okunamadı:", e)
    return None if L is None else json.loads(json.dumps(L))


def live_stamp():
    """Canlı tasarımın en son ne zaman geldiği (YYYY-mm-dd HH:MM:SS) — yoksa None."""
    if _LIVE["at"] is None:
        live_layout()
    return _LIVE["at"]


def _remember_live(payload):
    _LIVE["layout"] = payload
    _LIVE["at"] = time.strftime("%Y-%m-%d %H:%M:%S")
    try:
        with open(LIVE_JSON, "w", encoding="utf-8") as f:
            json.dump({"type": "live_layout_cache", "at": _LIVE["at"], "layout": payload},
                      f, ensure_ascii=False, indent=2)
    except Exception as e:
        print("[cabinet_kit] live_layout yazılamadı:", e)

class _DesignerHandler(http.server.BaseHTTPRequestHandler):
    def log_message(self, *a):        # sessiz
        pass
    def _cors(self):
        self.send_header("Access-Control-Allow-Origin", "*")
        self.send_header("Access-Control-Allow-Methods", "GET, POST, OPTIONS")
        self.send_header("Access-Control-Allow-Headers", "Content-Type")
    def _send(self, code, body, ctype):
        if isinstance(body, str):
            body = body.encode("utf-8")
        self.send_response(code); self._cors()
        self.send_header("Content-Type", ctype)
        self.send_header("Content-Length", str(len(body)))
        self.end_headers(); self.wfile.write(body)
    def do_OPTIONS(self):
        self.send_response(204); self._cors(); self.end_headers()
    def do_GET(self):
        if self.path.split("?")[0] in ("/", "/index.html", "/designer"):
            try:
                with open(os.path.join(PROJECT_DIR, "panel_separator_designer.html"), "rb") as f:
                    self._send(200, f.read(), "text/html; charset=utf-8")
            except Exception as e:
                self._send(500, str(e), "text/plain")
        elif self.path.split("?")[0] == "/health":
            with _LOCK:
                n = len(_INBOX)
            # `has_layout` BELLEKTEKİ hali bildirir, disk önbelleğine düşmez: tasarım
            # aracının gözcüsü tam da "Blender tarafı sıfırlandı mı" diye buna bakıyor.
            # Önbellek sayılsaydı başka bir oturumun eski tasarımı yüzünden gözcü hiç
            # tetiklenmez, ekrandaki tasarım Blender'a bir daha gitmezdi.
            self._send(200, json.dumps({"ok": True, "queued": n,
                                        "has_layout": _LIVE["layout"] is not None,
                                        "at": _LIVE["at"]}), "application/json")
        else:
            self._send(404, "not found", "text/plain")
    def do_POST(self):
        if self.path.split("?")[0] != "/layout":
            self._send(404, "not found", "text/plain"); return
        try:
            n = int(self.headers.get("Content-Length", 0))
            payload = json.loads(self.rfile.read(n).decode("utf-8"))
            with _LOCK:
                _INBOX.append(payload)
            self._send(200, json.dumps({"ok": True}), "application/json")
        except Exception as e:
            self._send(400, json.dumps({"ok": False, "error": str(e)}), "application/json")

def _drain_inbox():
    """ANA thread'de çalışır (timer). Kuyruktaki EN SON layout'u dolaba uygular."""
    payload = None
    with _LOCK:
        if _INBOX:
            payload = _INBOX[-1]; _INBOX.clear()   # ara halleri atla, son hali kur
    if payload is not None:
        try:
            import_layout(data=payload, clear=False, context=False, plan=False, dest_coll=LIVE_COLL, prefix="Live_")
            _remember_live(payload)      # geometri kuruldu → layout artık "ekrandaki tasarım"
        except Exception as e:
            print("[cabinet_kit] canlı uygulama hatası:", e)
    return 0.12   # sn — timer devam etsin

class _Server(http.server.ThreadingHTTPServer):
    # Bilerek KAPALI: açıkken, hâlâ dinleyen eski bir server varken yeni bind sessizce
    # başarılı olur ve iki listener trafiği paylaşır (yukarıdaki nota bak). Kapalıyken
    # aynı durum gürültülü bir "port kullanımda" hatası verir — teşhis edilebilir.
    allow_reuse_address = False


def _sweep_orphans(port):
    """Modülden ERİŞİLEMEYEN server/timer kalıntılarını temizle → temizlenen sayısı.

    Ortak durum sözlüğü bundan sonrası için yeterli, ama süreçte hâlâ ÖNCEKİ sürümden
    kalmış (durumu kendi global'lerinde tutan) bir server/timer olabilir; onlara referans
    yok, `stop_serve` göremez. Tek kalan yol: gc'de nesneyi bulup kapatmak. Kalıntı
    zararsız değil — porta ikinci bir dinleyici olarak oturur, POST'ların bir kısmını
    kapar ve ölü modülün kuyruğunda yutar (tarayıcı "ok" alır, Blender'a bir şey gelmez).
    Bu yüzden `serve()` her başlangıçta süpürür."""
    import gc, socketserver, types
    n = 0
    mine = _SRV.get("httpd")
    for o in gc.get_objects():
        try:
            if isinstance(o, socketserver.TCPServer) and o is not mine \
                    and getattr(o, "server_address", None) \
                    and o.server_address[1] == port:
                o.shutdown(); o.server_close(); n += 1
        except Exception:
            pass
    for o in gc.get_objects():                 # eski modül sürümlerinin timer'ları
        try:
            if isinstance(o, types.FunctionType) and o.__name__ == "_drain_inbox" \
                    and o is not _drain_inbox and bpy.app.timers.is_registered(o):
                bpy.app.timers.unregister(o); n += 1
        except Exception:
            pass
    if n:
        print("[cabinet_kit] %d öksüz server/timer temizlendi (port %d)" % (n, port))
    return n


def serve(port=9877):
    """Canlı güncelleme server'ını başlatır. Tarayıcıda http://localhost:<port>/ aç.
    MCP'nin 9876'sından ayrı bir kanaldır. Reload'dan sonra tekrar çağrılabilir:
    durum ortak sözlükte olduğu için eski server/timer önce düzgünce kapatılır."""
    stop_serve()
    _sweep_orphans(port)
    httpd = _Server(("127.0.0.1", port), _DesignerHandler)
    t = threading.Thread(target=httpd.serve_forever, daemon=True); t.start()
    _SRV.update(httpd=httpd, thread=t, port=port)
    # Timer'ın KENDİSİ saklanır: reload sonrası fonksiyon nesnesi değişir, kayıtlı olan
    # eskisidir — unregister ancak o nesneyle çalışır.
    fn = _SRV.get("timer")
    if fn is not None:
        try:
            bpy.app.timers.unregister(fn)
        except Exception:
            pass
    bpy.app.timers.register(_drain_inbox, persistent=True)
    _SRV["timer"] = _drain_inbox
    url = "http://localhost:%d/" % port
    print("[cabinet_kit] tasarım aracı servis ediliyor:", url)
    return {"url": url, "port": port}

def stop_serve():
    """Server'ı ve timer'ı durdurur (reload'dan önce çağır)."""
    if _SRV.get("httpd"):
        try:
            _SRV["httpd"].shutdown(); _SRV["httpd"].server_close()
        except Exception:
            pass
    fn = _SRV.get("timer")
    if fn is not None:
        try:
            bpy.app.timers.unregister(fn)
        except Exception:
            pass
        _SRV["timer"] = None
    _SRV.update(httpd=None, thread=None)
    return {"stopped": True}


def live_status():
    """Canlı kanalın durumu — "neden Blender'a bir şey gelmiyor" sorusunun tek adresi.
    `listeners` 1'den büyükse porta öksüz bir server oturmuştur → `serve()` süpürür."""
    import gc, socketserver
    n = 0
    for o in gc.get_objects():
        try:
            if isinstance(o, socketserver.TCPServer) and getattr(o, "server_address", None) \
                    and o.server_address[1] == (_SRV.get("port") or 0) \
                    and getattr(o, "socket", None) and o.socket.fileno() != -1:
                n += 1
        except Exception:
            pass
    return {"port": _SRV.get("port"), "serving": _SRV.get("httpd") is not None,
            "timer": _SRV.get("timer") is not None, "listeners": n, "queued": len(_INBOX),
            "live_at": _LIVE["at"], "cache": os.path.exists(LIVE_JSON),
            "modules": [m.get("name") for m in (_LIVE["layout"] or {}).get("modules", [])]}
