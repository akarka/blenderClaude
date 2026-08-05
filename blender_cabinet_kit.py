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
import bpy, json, os, threading, http.server

# ---- sabitler ----
PROJECT_DIR = os.path.dirname(__file__) if "__file__" in globals() \
    else r"C:/Users/ONCUOGLU/Documents/Kadir/projects/blenderClaude"
DEFAULT_JSON = os.path.join(PROJECT_DIR, "panel_layout.json")

ASSEMBLY_COLL = "Designed_Cabinet"     # dik kurulan dolap
FLAT_COLL     = "Cut_Layout_Flat"      # yere yatık dizilim
CONTEXT_COLL  = "Target_Space"         # sabit hedef hacim (hol sağ duvarı)
WOOD_MAT      = "Wood_Panel"
WOOD_RGBA     = (0.55, 0.33, 0.17, 1.0)
MM = 0.001                              # mm -> m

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

def _coll(name, fresh=False):
    c = bpy.data.collections.get(name)
    if c and fresh:
        for o in list(c.objects):
            me = o.data
            bpy.data.objects.remove(o, do_unlink=True)
            if me and me.users == 0:
                bpy.data.meshes.remove(me)
        bpy.data.collections.remove(c); c = None
    if c is None:
        c = bpy.data.collections.new(name)
        bpy.context.scene.collection.children.link(c)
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
    return ob

def back_range(D, depth, into_wall=False):
    """TEK derinlik konvansiyonu — Y aralığı hesabı için buradan başka yerde
    elle `D - x` / `D + x` yazma. Her yeni parça (ayna, kapı, arkalık, ...)
    bunu çağırır; işaret hatası (duvarın içine taşma, Target_Space ile
    çakışma) tek bir yerde önlenmiş olur.

    varsayılan (into_wall=False): parça arkaya yaslı, İÇERİ (öne, -Y) doğru
      genişler → (D-depth, D). Diğer tüm iç parçalarla aynı taraf; asla
      Target_Space'in duvarına (Y=D..D+wall_t) taşmaz.
    into_wall=True: gerçekten duvarın/dışarının içine taşması gereken nadir
      durum (örn. niş dışına taşan bir sınır işareti) için — (D, D+depth)."""
    return (D - depth, D) if not into_wall else (D, D + depth)


def front_range(depth, into_corridor=True):
    """`back_range`'in ön yüz karşılığı: Y=0 = montaj cephesi (koridor tarafı).
    into_corridor=True (varsayılan, örn. kapı): cepheden koridora taşan overlay
      → (-depth, 0). into_corridor=False: cephenin GERİSİNDE (dolabın kendi iç
      hacminde, Y=0..depth) — nadiren gerekir, çoğu iç parça zaten back_range kullanır."""
    return (-depth, 0.0) if into_corridor else (0.0, depth)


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


def compartments(L=None):
    """Layout'tan GERÇEKTEN kapalı bölmeleri türet (kapı/panel monte etmeden önce
    buraya bak — dikeyin z0/z1'ine bakmadan sadece x0/x1 kesişen yatayları toplamak
    yanıltıcıdır: bir dikey belli bir yükseklikte bitiyorsa üstü açık kalır, kapalı
    bir kutu değildir).

    Bir bölme şu şartla "kapalı" sayılır: iki komşu dikey arasında, ikisi de o
    z-bandını (z0..z1) fiilen kapsıyorsa. Dikey kısa kalıyorsa (örn. z1=1746 iken
    üstteki bant z=2000'e çıkıyorsa) o bant o kolonda AÇIK sayılır ve atlanır —
    onun yerine üstteki daha geniş, dikeysiz bölge (varsa) ayrı bir bölme olarak
    raporlanır.

    Döner: [{"x0","x1","z0","z1","w","h","left_full","right_full"}, ...]
    `left_full`/`right_full`: o kenarı sınırlayan dikey var mı (yoksa niş duvarı/açık kenar)."""
    L = L or load_layout()
    W = float(L["niche"]["W"]); H = float(L["niche"]["H"])
    vs = sorted(L["verticals"], key=lambda v: v["x"])
    xs = [0.0] + [float(v["x"]) for v in vs] + [W]
    out = []
    for i in range(len(xs) - 1):
        x0, x1 = xs[i], xs[i + 1]
        if x1 - x0 < 1:
            continue
        left = vs[i - 1] if i > 0 else None
        right = vs[i] if i < len(vs) else None
        # bu kolonu kesen yataylardan z-sınırları
        zs = {0.0, H}
        for h in L["horizontals"]:
            if h["x0"] <= x0 + 1 and h["x1"] >= x1 - 1:
                zs.add(float(h["z"]))
        for v in (left, right):
            if v:
                zs.add(float(v["z0"])); zs.add(float(v["z1"]))
        zs = sorted(zs)
        for j in range(len(zs) - 1):
            z0, z1 = zs[j], zs[j + 1]
            if z1 - z0 < 1:
                continue
            lf = (left is None) or (float(left["z0"]) <= z0 + 1 and float(left["z1"]) >= z1 - 1)
            rf = (right is None) or (float(right["z0"]) <= z0 + 1 and float(right["z1"]) >= z1 - 1)
            if not (lf and rf):
                continue                       # bu bantta bir kenar kapalı değil → gerçek kutu yok
            out.append({"x0": x0, "x1": x1, "z0": z0, "z1": z1,
                        "w": round(x1 - x0, 1), "h": round(z1 - z0, 1),
                        "left_full": left is not None, "right_full": right is not None})
    return out


def find_compartment(w, h, L=None, tol_w=40.0, tol_h=40.0):
    """Verilen (w,h)'ye en yakın kapalı bölmeyi bul (kapı/panel montajı için).
    Sığma şartı: bölme parçadan biraz büyük olmalı (± tol); en yakın (en az boşluk
    bırakan) bölme döner. Uymayan çıktıysa None."""
    cands = [c for c in compartments(L)
             if c["w"] >= w - tol_w and c["h"] >= h - tol_h
             and c["w"] <= w + tol_w * 6 and c["h"] <= h + tol_h * 6]
    if not cands:
        return None
    return min(cands, key=lambda c: (c["w"] - w) ** 2 + (c["h"] - h) ** 2)

def import_layout(path=None, clear=True, context=True, plan=True, data=None):
    """JSON'dan dik dolabı kurar. verticals {x,z0,z1}, horizontals {z,x0,x1},
    params.outer_frame ve trim edilmiş uç ölçülerini kullanır.
    context=True hedef hacmi (Target_Space), plan=True uç duvar+kapı boşluklarını kurar.
    data verilirse dosya yerine doğrudan o dict kullanılır (canlı güncelleme için)."""
    L = data if data is not None else load_layout(path)
    if clear:
        clear_scene()
    if context:
        build_context()
    if plan:
        build_plan()
    W = float(L["niche"]["W"]); H = float(L["niche"]["H"])
    D = float(L["params"]["depth"]); t = float(L["params"]["thickness"])
    outer = bool(L["params"].get("outer_frame", True))
    coll = _coll(ASSEMBLY_COLL, fresh=True); mat = _wood()
    ix0 = t if outer else 0.0
    ix1 = W - t if outer else W
    panels = []
    if outer:
        _box(coll, mat, "Frame_L", 0, t, 0, D, 0, H);         panels.append(("Frame_L", H))
        _box(coll, mat, "Frame_R", W-t, W, 0, D, 0, H);       panels.append(("Frame_R", H))
        _box(coll, mat, "Frame_B", ix0, ix1, 0, D, 0, t);     panels.append(("Frame_B", ix1-ix0))
        _box(coll, mat, "Frame_T", ix0, ix1, 0, D, H-t, H);   panels.append(("Frame_T", ix1-ix0))
    # Derinlik referansı ARKA duvar (Y=D). Parçalar arkada hizalı, öne doğru uzar:
    #   Y aralığı = (D - derinlik) .. D  → derin panel koridora (ön) taşar, sığ panel içeride kalır.
    for i, v in enumerate(sorted(L["verticals"], key=lambda a: a["x"]), 1):
        dv = float(v.get("depth", D))       # parça derinliği (yoksa global D)
        _box(coll, mat, "Vsep_%d" % i, v["x"]-t/2, v["x"]+t/2, D-dv, D, v["z0"], v["z1"])
        panels.append(("Vsep_%d" % i, v["z1"]-v["z0"]))
    for i, h in enumerate(sorted(L["horizontals"], key=lambda a: a["z"]), 1):
        dh = float(h.get("depth", D))       # parça derinliği (yoksa global D)
        _box(coll, mat, "Shelf_%d" % i, h["x0"], h["x1"], D-dh, D, h["z"]-t/2, h["z"]+t/2)
        panels.append(("Shelf_%d" % i, h["x1"]-h["x0"]))
    bpy.context.view_layer.update(); _undo("import_layout")
    return {"source": os.path.basename(path or DEFAULT_JSON), "outer_frame": outer,
            "panel_count": len(panels), "objects": len(coll.objects)}

def flatten(gap=60.0, y0=-700.0, sort=True, clear=True):
    """Dik dolabın panellerini yere yatık, yan yana kopyalar (Cut_Layout_Flat).
    Her panel gerçek ölçüsünden (uzunluk × derinlik × kalınlık) yeniden kurulur."""
    src = bpy.data.collections.get(ASSEMBLY_COLL)
    if src is None:
        raise Exception("%s yok — önce import_layout() çağır." % ASSEMBLY_COLL)
    coll = _coll(FLAT_COLL, fresh=clear); mat = _wood()
    items = []
    for o in src.objects:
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

MIRROR_FRAME = {"vL_x": 1066, "vR_x": 1806, "z0": 214, "z1": 1743, "thickness_mm": 6.0}
BACK_T = 8.0        # mm — free standing arkalık kalınlığı

# Ham parçadan devşirilen kapak/çekmece — her biri bir kolonun ("x0,x1") ALT sınırı
# ("bottom_z", o yüksekliği tam kapatacak bir raf zaten orada olmalı — bkz. panel_layout.json)
# üzerine, kendi gerçek ölçüsüyle (w,h,t) oturur; genişlikte kolon içinde ORTALANIR.
FIXTURES = [
    {"name": "Door_1",   "source": "group_44", "x0": 534,  "x1": 1066, "bottom_z": 1208,
     "w": 376.5, "h": 369.0, "t": 15.0},
    {"name": "Door_2",   "source": "group_47", "x0": 1806, "x1": 2340, "bottom_z": 900,
     "w": 376.5, "h": 369.0, "t": 15.0},
    {"name": "Drawer_3", "source": "group_39", "x0": 534,  "x1": 1066, "bottom_z": 1041,
     "w": 263.0, "h": 149.0, "t": 20.0},
    {"name": "Door_4",   "source": "group_38", "x0": 1806, "x1": 2340, "bottom_z": 616,
     "w": 502.0, "h": 263.0, "t": 20.0},
]


def _back_heights(L=None):
    """Her kolonun GERÇEK dikey erişimine (en yüksek sınırı dikey) göre arkalık
    yüksekliği. Sabit değer değil — tasarım değişinceye kadar buradan türer."""
    L = L or load_layout()
    H = float(L["niche"]["H"])
    by_x = {}
    for v in L["verticals"]:
        by_x.setdefault(v["x"], []).append(float(v["z1"]))
    xs = sorted(by_x)
    bounds = [0.0] + xs + [float(L["niche"]["W"])]
    out = []
    for i in range(len(bounds) - 1):
        x0, x1 = bounds[i], bounds[i + 1]
        if x1 - x0 < 1:
            continue
        left = max(by_x[xs[i - 1]]) if i > 0 else None
        right = max(by_x[xs[i]]) if i < len(xs) else None
        h = max(v for v in (left, right) if v is not None) if (left or right) else H
        out.append({"x0": x0, "x1": x1, "h": h})
    return out


def build_backs(L=None, back_t=BACK_T, coll_name=None):
    """Free-standing için arka kapak: her kolonun kendi dikey erişimine kadar,
    montajın arkasına (Y=D..D+back_t) eklenen sırt paneli. Niş duvarına
    yaslanmaya gerek bırakmaz."""
    L = L or load_layout()
    D = float(L["params"]["depth"])
    coll = _coll(coll_name or ASSEMBLY_COLL)
    mat = _wood()
    made = []
    y0, y1 = back_range(D, back_t)     # içeri (öne) doğru — asla Target_Space duvarına taşmaz
    for seg in _back_heights(L):
        name = "Back_%d_%d" % (round(seg["x0"]), round(seg["x1"]))
        _box(coll, mat, name, seg["x0"], seg["x1"], y0, y1, 0.0, seg["h"])
        made.append(name)
    return made


def build_mirror(L=None, coll_name=None, back_t=BACK_T):
    """Ayna, arkalığın (Back_*) ÖN yüzüne monte edilir — çıplak D duvarına değil.
    Arkalık kalınlığı `back_t` değişirse ayna otomatik onun önünde kalır."""
    L = L or load_layout()
    D = float(L["params"]["depth"]); t = float(L["params"]["thickness"])
    F = MIRROR_FRAME
    coll = _coll(coll_name or ASSEMBLY_COLL)
    mat = bpy.data.materials.get("Mirror_Glass")
    if mat is None:
        mat = bpy.data.materials.new("Mirror_Glass"); mat.use_nodes = True
        b = mat.node_tree.nodes.get("Principled BSDF")
        b.inputs["Base Color"].default_value = (0.75, 0.82, 0.85, 1.0)
        b.inputs["Metallic"].default_value = 1.0
        b.inputs["Roughness"].default_value = 0.03
        mat.diffuse_color = (0.75, 0.82, 0.85, 1.0)
    x0, x1 = F["vL_x"] + t / 2, F["vR_x"] - t / 2
    z0, z1 = F["z0"] + t / 2, F["z1"] - t / 2
    back_face = D - back_t                       # arkalığın ön yüzü (montaj düzlemi)
    y0, y1 = back_range(back_face, F["thickness_mm"])
    ob = _box(coll, mat, "Ayna_Mirror", x0, x1, y0, y1, z0, z1)
    return ob.name


def build_fixtures(L=None, coll_name=None, fixtures=None):
    """FIXTURES listesindeki kapak/çekmeceleri kendi gerçek ölçüsüyle, hedef
    kolonda ORTALANMIŞ ve `bottom_z`'deki rafın üstüne oturmuş biçimde kurar.
    Cepheden koridora taşan overlay montaj (bkz. front_range)."""
    L = L or load_layout()
    t = float(L["params"]["thickness"])
    coll = _coll(coll_name or ASSEMBLY_COLL)
    mat = _wood()
    names = []
    for f in (fixtures if fixtures is not None else FIXTURES):
        slack = (f["x1"] - f["x0"]) - f["w"]
        x0 = f["x0"] + slack / 2
        x1 = x0 + f["w"]
        z0 = f["bottom_z"] + t / 2
        z1 = z0 + f["h"]
        y0, y1 = front_range(f["t"])
        ob = _box(coll, mat, "%s__%s" % (f["name"], f["source"]), x0, x1, y0, y1, z0, z1)
        names.append(ob.name)
    return names


def build_extras(L=None):
    """import_layout() ASSEMBLY_COLL'u SIFIRDAN kurar (JSON'da olmayan her şeyi siler) —
    bu yüzden ayna/kapı/arkalık gibi JSON dışı ekler her import_layout() çağrısından
    SONRA yeniden kurulmalı. Tek çağrıda üçünü de yeniden ekler (idempotent)."""
    L = L or load_layout()
    return {"backs": build_backs(L), "mirror": build_mirror(L), "fixtures": build_fixtures(L)}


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
            for o in c.objects:
                s = _dims_mm(o)
                out.append({"name": o.name, "length_mm": round(s[2]),
                            "depth_mm": round(s[1]), "thk_mm": round(s[0])})
        return out
    a = bpy.data.collections.get(ASSEMBLY_COLL)
    f = bpy.data.collections.get(FLAT_COLL)
    ap = pack(a)
    area = sum(p["length_mm"] * p["depth_mm"] for p in ap) * 1e-6
    return {"assembly": {"objects": len(ap), "panels": ap, "panel_area_m2": round(area, 3)},
            "flat_present": f is not None,
            "context_present": bpy.data.collections.get(CONTEXT_COLL) is not None,
            "target_space": TARGET_SPACE,
            "total_objects": len(bpy.data.objects)}


# ================= CANLI GÜNCELLEME (yerel HTTP server) =================
# Tarayıcıdaki tasarım aracı, her değişiklikte layout JSON'unu POST /layout ile gönderir.
# bpy thread-safe olmadığından: server thread yalnız kuyruğa yazar; bir bpy.app.timers
# geri çağrısı (ANA thread) kuyruğu boşaltıp import_layout(data=...) ile uygular.
# GET / → tasarım aracını (panel_separator_designer.html) da servis eder → aynı origin, CORS yok.
_SRV = {"httpd": None, "thread": None, "timer": False, "port": None}
_INBOX = []
_LOCK = threading.Lock()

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
            self._send(200, json.dumps({"ok": True, "queued": n}), "application/json")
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
            import_layout(data=payload, clear=False, context=False, plan=False)
        except Exception as e:
            print("[cabinet_kit] canlı uygulama hatası:", e)
    return 0.12   # sn — timer devam etsin

def serve(port=9877):
    """Canlı güncelleme server'ını başlatır. Tarayıcıda http://localhost:<port>/ aç.
    MCP'nin 9876'sından ayrı bir kanaldır."""
    stop_serve()
    httpd = http.server.ThreadingHTTPServer(("127.0.0.1", port), _DesignerHandler)
    t = threading.Thread(target=httpd.serve_forever, daemon=True); t.start()
    _SRV.update(httpd=httpd, thread=t, port=port)
    if not _SRV["timer"]:
        bpy.app.timers.register(_drain_inbox, persistent=True)
        _SRV["timer"] = True
    url = "http://localhost:%d/" % port
    print("[cabinet_kit] tasarım aracı servis ediliyor:", url)
    return {"url": url, "port": port}

def stop_serve():
    """Server'ı ve timer'ı durdurur."""
    if _SRV.get("httpd"):
        try:
            _SRV["httpd"].shutdown(); _SRV["httpd"].server_close()
        except Exception:
            pass
    if _SRV.get("timer"):
        try:
            bpy.app.timers.unregister(_drain_inbox)
        except Exception:
            pass
        _SRV["timer"] = False
    _SRV.update(httpd=None, thread=None)
    return {"stopped": True}
