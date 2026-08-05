"""nesting — bir ham levha içindeki 2B parça yerleşiminin muhasebesi.

**bpy bağımsızdır** — Blender olmadan çalışır ve test edilebilir. Kesim koordinatları
tek kaynaktan gelsin diye ayrıldı: aynı sayılar hem Blender overlay'ine, hem rapora,
hem (ileride) SVG/DXF kesim planına gider.

Model — bir levha "şerit" (strip) mantığıyla işlenir (guillotine, iki aşamalı):
  1. **Yarma (rip):** levha, parça derinliği kadar genişlikte şeritlere bölünür.
     Şerit boyu levhanın bir kenarı (`axis`), şeritler diğer kenar boyunca dizilir.
  2. **Ebatlama (cross):** her şerit, uzunluğu boyunca parçalara bölünür.

Koordinatlar levha yereli, mm:
  * `u` — şerit boyu yönü (parçanın uzunluğu bu eksende)
  * `v` — şeritlerin dizildiği yön (parçanın derinliği bu eksende)
`axis="w"` ise u = levhanın w kenarı, v = h kenarı; `axis="h"` ise tersi.
`rects()` bu ikisini çözüp doğrudan (w,h) eksenine oturmuş dikdörtgen döndürür.

Kullanım:
    sh = SheetNesting("group_8", w=2025, h=935, t=20, kerf=4)
    st = sh.open_strip(300, min_len=1746)   # 300 mm'lik şerit aç
    sh.place(st, "Vsep_1", 1746)            # ya da full=True → şeridin tamamı
    sh.rects(); sh.stats()
"""

EPS = 0.5          # mm — ölçü karşılaştırma toleransı


class Strip(object):
    """Bir yarma şeridi: `length` boyunda, `width` genişliğinde bant."""

    __slots__ = ("idx", "length", "width", "v0", "u", "pieces", "full")

    def __init__(self, idx, length, width, v0):
        self.idx = idx          # levha içindeki şerit sırası (0'dan)
        self.length = length    # şerit boyu (u ekseni)
        self.width = width      # şerit genişliği (v ekseni) = parça derinliği
        self.v0 = v0            # şeridin v eksenindeki başlangıcı
        self.u = 0.0            # u ekseninde dolu olan kısmın sonu
        self.pieces = []        # [{part, u0, length}]
        self.full = False       # tam boy kullanıldı mı (ebatlama kesimi yok)

    @property
    def left(self):
        """Şeritte kalan boy (mm)."""
        return 0.0 if self.full else self.length - self.u

    def fits(self, length, kerf):
        """`length` boyunda parça sığar mı (gerekiyorsa testere payıyla)?"""
        need = length + (kerf if self.pieces else 0.0)
        return not self.full and self.left + EPS >= need

    def __repr__(self):
        return "<Strip #%d %.0fx%.0f %d parça, kalan %.0f>" % (
            self.idx, self.length, self.width, len(self.pieces), self.left)


class SheetNesting(object):
    """Tek bir ham levhanın yerleşimi: hangi şerit nereden yarıldı, hangi parça nerede."""

    def __init__(self, name, w, h, t, kerf=4.0, min_keep=150.0):
        self.name = name
        self.w = float(w)
        self.h = float(h)
        self.t = float(t)
        self.kerf = float(kerf)
        self.min_keep = float(min_keep)   # bundan kısa artık = fire
        self.axis = None                  # "w" | "h" — ilk yarmada sabitlenir
        self.strips = []
        self.cap = 0                      # bu yönde çıkabilecek toplam şerit sayısı

    # ---------- yarma ----------

    def plan_rip(self, width, min_len=0.0):
        """`width` genişliğinde yarma için en iyi yönü seç (levhaya henüz dokunulmadıysa).
        `min_len`'den kısa şerit veren yön elenir. → (axis, strip_len, count) | None"""
        if self.axis is not None:
            n = self._cap(self.axis, width)
            L = self.w if self.axis == "w" else self.h
            if n < 1 or L + EPS < min_len or abs(self._width() - width) > EPS:
                return None
            return (self.axis, L, n)
        best = None
        for axis in ("w", "h"):
            L = self.w if axis == "w" else self.h
            n = self._cap(axis, width)
            if n < 1 or L + EPS < min_len:
                continue
            # toplam şerit boyu en yüksek yön; eşitlikte uzun şerit kazanır
            cand = (n * L, L, axis, n)
            if best is None or cand[:2] > best[:2]:
                best = cand
        return None if best is None else (best[2], best[1], best[3])

    def open_strip(self, width, min_len=0.0):
        """Yeni bir şerit yar. Sığmazsa None. İlk çağrı levhanın yarma yönünü sabitler."""
        plan = self.plan_rip(width, min_len)
        if plan is None:
            return None
        axis, L, n = plan
        if len(self.strips) >= n:
            return None                    # bu levhada başka şerit yeri yok
        if self.axis is None:
            self.axis, self.cap = axis, n
        idx = len(self.strips)
        st = Strip(idx, L, float(width), idx * (width + self.kerf))
        self.strips.append(st)
        return st

    def _width(self):
        return self.strips[0].width if self.strips else None

    def _cap(self, axis, width):
        cross = self.h if axis == "w" else self.w
        return int((cross + self.kerf) // (width + self.kerf))

    # ---------- ebatlama ----------

    def place(self, strip, part_id, length, full=False):
        """Parçayı şeride yerleştir → (u0, v0) ya da sığmazsa None.
        `full=True`: şerit bütün olarak parçaya gider (ebatlama kesimi yok)."""
        if full:
            if strip.pieces:
                return None
            strip.full = True
            strip.u = strip.length
            strip.pieces.append({"part": part_id, "u0": 0.0, "length": strip.length})
            return (0.0, strip.v0)
        if not strip.fits(length, self.kerf):
            return None
        u0 = strip.u + (self.kerf if strip.pieces else 0.0)
        strip.pieces.append({"part": part_id, "u0": u0, "length": float(length)})
        strip.u = u0 + length
        return (u0, strip.v0)

    def open_strips(self, width):
        """Bu levhada aynı genişlikte, henüz yer kalmış şeritler."""
        return [s for s in self.strips if abs(s.width - width) <= EPS and not s.full]

    # ---------- çıktı ----------

    def rects(self):
        """Yerleşen parçalar → levha yerel (w,h) eksenine oturmuş dikdörtgenler.
        `x` w kenarı boyunca, `y` h kenarı boyunca ölçülür."""
        out = []
        for st in self.strips:
            for p in st.pieces:
                if self.axis == "w":
                    r = {"x": p["u0"], "y": st.v0, "w": p["length"], "h": st.width}
                else:
                    r = {"x": st.v0, "y": p["u0"], "w": st.width, "h": p["length"]}
                r.update(part=p["part"], sheet=self.name, strip=st.idx, t=self.t)
                out.append(r)
        return out

    def offcut_rects(self):
        """Kullanılabilir artıklar (aynı eksende) — şerit sonu ve yarılmamış alan."""
        out = []
        for st in self.strips:
            if st.left >= self.min_keep:
                u0 = st.u + (self.kerf if st.pieces else 0.0)
                if self.axis == "w":
                    out.append({"x": u0, "y": st.v0, "w": st.length - u0, "h": st.width,
                                "kind": "strip_end"})
                else:
                    out.append({"x": st.v0, "y": u0, "w": st.width, "h": st.length - u0,
                                "kind": "strip_end"})
        used = self._used_strip_count()
        if self.axis is not None and used < self.cap:
            v = used * (self._width() + self.kerf)
            span = (self.h if self.axis == "w" else self.w) - v
            if span >= self.min_keep:
                if self.axis == "w":
                    out.append({"x": 0.0, "y": v, "w": self.w, "h": span, "kind": "uncut"})
                else:
                    out.append({"x": v, "y": 0.0, "w": span, "h": self.h, "kind": "uncut"})
        return out

    def _used_strip_count(self):
        return len([s for s in self.strips if s.pieces])

    def stats(self):
        """Fiilen yapılan kesimler ve alan muhasebesi.
        Kullanılmayan şerit için yarma sayılmaz — levhanın o kısmı kesilmeden kalır."""
        used = self._used_strip_count()
        if used == 0:
            return {"sheet": self.name, "touched": False, "rip_cuts": 0, "cross_cuts": 0,
                    "part_area": 0.0, "waste_area": 0.0, "offcut_area": 0.0}
        L = self.strips[0].length
        width = self._width()
        rip = used if used < self.cap else max(0, self.cap - 1)
        cross = 0
        part_area = waste = offcut = 0.0
        for st in self.strips:
            if not st.pieces:
                continue
            for p in st.pieces:
                part_area += p["length"] * st.width
            if st.full:
                continue
            cross += len(st.pieces) if st.left >= self.kerf else max(0, len(st.pieces) - 1)
            if st.left >= self.min_keep:
                offcut += st.left * st.width
            else:
                waste += st.left * st.width
        waste += rip * self.kerf * L                      # yarma testere payı
        cross_total = cross
        if used == self.cap:                              # levha bitti → kenar artığı fire
            cross_span = self.h if self.axis == "w" else self.w
            waste += (cross_span - self.cap * width - max(0, self.cap - 1) * self.kerf) * L
        else:
            offcut += (self.cap - used) * L * width
        return {"sheet": self.name, "touched": True, "rip_cuts": rip, "cross_cuts": cross_total,
                "part_area": part_area, "waste_area": waste, "offcut_area": offcut}

    def validate(self):
        """Kendi kendini denetle: çakışma yok, levha sınırı aşılmıyor. → hata listesi."""
        errs = []
        rs = self.rects()
        for r in rs:
            if r["x"] < -EPS or r["y"] < -EPS or \
               r["x"] + r["w"] > self.w + EPS or r["y"] + r["h"] > self.h + EPS:
                errs.append("%s levha sınırını aşıyor: %s" % (r["part"], r))
        for i in range(len(rs)):
            for j in range(i + 1, len(rs)):
                a, b = rs[i], rs[j]
                if (a["x"] + a["w"] > b["x"] + EPS and b["x"] + b["w"] > a["x"] + EPS and
                        a["y"] + a["h"] > b["y"] + EPS and b["y"] + b["h"] > a["y"] + EPS):
                    errs.append("%s ile %s çakışıyor" % (a["part"], b["part"]))
        return errs

    def to_dict(self):
        return {"name": self.name, "w": self.w, "h": self.h, "t": self.t,
                "kerf": self.kerf, "axis": self.axis, "cap": self.cap,
                "strips": [{"idx": s.idx, "length": s.length, "width": s.width,
                            "v0": s.v0, "full": s.full, "pieces": s.pieces}
                           for s in self.strips]}


class NestingPlan(object):
    """Levha adı → SheetNesting. Bir tasarımın tüm stok kullanımı."""

    def __init__(self, kerf=4.0, min_keep=150.0):
        self.kerf = kerf
        self.min_keep = min_keep
        self.sheets = {}          # name -> SheetNesting
        self.order = []           # levhaların açılma sırası

    def sheet(self, name, w=None, h=None, t=None):
        """Var olan levhayı getir, yoksa (ölçü verilmişse) oluştur."""
        s = self.sheets.get(name)
        if s is None and w is not None:
            s = SheetNesting(name, w, h, t, kerf=self.kerf, min_keep=self.min_keep)
            self.sheets[name] = s
            self.order.append(name)
        return s

    def touched(self):
        """Fiilen kesilen levhalar."""
        return [self.sheets[n] for n in self.order if self.sheets[n]._used_strip_count()]

    def rects(self):
        out = []
        for s in self.touched():
            out.extend(s.rects())
        return out

    def offcut_rects(self):
        """Tüm levhaların kullanılabilir artıkları (levha adı eklenmiş)."""
        out = []
        for s in self.touched():
            for r in s.offcut_rects():
                r = dict(r); r["sheet"] = s.name
                out.append(r)
        return out

    def part_source(self):
        """parça id → levha adı."""
        return {r["part"]: r["sheet"] for r in self.rects()}

    def stats(self):
        """Tüm levhaların toplamı (mm² → m² çevrimi çağırana bırakılır)."""
        tot = {"rip_cuts": 0, "cross_cuts": 0, "part_area": 0.0,
               "waste_area": 0.0, "offcut_area": 0.0, "sheets": 0}
        for s in self.touched():
            st = s.stats()
            tot["sheets"] += 1
            for k in ("rip_cuts", "cross_cuts", "part_area", "waste_area", "offcut_area"):
                tot[k] += st[k]
        return tot

    def validate(self):
        errs = []
        for s in self.touched():
            errs.extend(s.validate())
        return errs

    def to_dict(self):
        return {"kerf": self.kerf, "min_keep": self.min_keep,
                "sheets": [self.sheets[n].to_dict() for n in self.order
                           if self.sheets[n]._used_strip_count()]}
