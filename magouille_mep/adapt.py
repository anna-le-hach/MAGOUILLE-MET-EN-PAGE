"""Adapter la mise en page quand on change de format (par exemple A4 vers A5).

Chaque axe est recalé morceau par morceau : fond perdu, marge, zone de texte, marge, fond perdu.
Un bloc collé à une marge reste collé à la marge, un aplat qui déborde dans le fond perdu continue
à déborder, et ce qui est au milieu suit proportionnellement."""
from .model import MM


def _axis(old_len, old_a, old_b, old_bleed, new_len, new_a, new_b, new_bleed):
    """Fonction mm -> mm pour un axe. a, b : marges de début et de fin."""
    xs = [-old_bleed, 0, old_a, old_len - old_b, old_len, old_len + old_bleed]
    ys = [-new_bleed, 0, new_a, new_len - new_b, new_len, new_len + new_bleed]
    k = new_len / old_len if old_len else 1

    def f(v):
        if v <= xs[0]: return ys[0] + (v - xs[0]) * k
        if v >= xs[-1]: return ys[-1] + (v - xs[-1]) * k
        for i in range(len(xs) - 1):
            a, b = xs[i], xs[i + 1]
            if a <= v <= b:
                if b - a < 1e-9: return ys[i]
                return ys[i] + (v - a) * (ys[i + 1] - ys[i]) / (b - a)
        return v * k
    return f


def _margins(m, side, facing):
    """Marges gauche/droite/haut/bas d'une page (gauche ou droite)."""
    if facing and side == "L": return m["o"], m["i"], m["t"], m["b"]
    return m["i"], m["o"], m["t"], m["b"]


def factors(old, new):
    fx, fy = new["w"] / old["w"], new["h"] / old["h"]
    return fx, fy, min(fx, fy)


def scaled_margins(old, new):
    fx, fy, _ = factors(old, new)
    m = old["margins"]
    return {"t": round(m["t"] * fy, 1), "b": round(m["b"] * fy, 1), "i": round(m["i"] * fx, 1), "o": round(m["o"] * fx, 1)}


def adapt(doc, new, scale_text=True):
    """Applique le nouveau format `new` (w, h, margins, bleed, facing...) au document en recalant tout."""
    d = doc.d
    old = {k: d[k] for k in ("w", "h", "bleed", "facing")}; old["margins"] = dict(d["margins"])
    fx, fy, f = factors(old, new)
    nm, facing = new["margins"], new.get("facing", old["facing"])
    sides = {p["id"]: doc.page_side(i) for i, p in enumerate(d["pages"])}

    maps = {}
    def axes(side):
        if side not in maps:
            ol, orr, ot, ob = _margins(old["margins"], side, old["facing"])
            nl, nr, nt, nb = _margins(nm, side, facing)
            maps[side] = (_axis(old["w"], ol, orr, old["bleed"], new["w"], nl, nr, new["bleed"]),
                          _axis(old["h"], ot, ob, old["bleed"], new["h"], nt, nb, new["bleed"]))
        return maps[side]

    def side_of(on):
        return on.get("s") if "m" in on else sides.get(on.get("p"), "R")

    r2 = lambda v: round(v * 100) / 100
    for it in d["items"]:
        mx, my = axes(side_of(it["on"]))
        if it.get("rot"):
            cx, cy = mx(it["x"] + it["w"] / 2), my(it["y"] + it["h"] / 2)
            w, h = it["w"] * fx, it["h"] * fy
            it["x"], it["y"], it["w"], it["h"] = r2(cx - w / 2), r2(cy - h / 2), r2(w), r2(h)
        else:
            x1, x2 = mx(it["x"]), mx(it["x"] + it["w"])
            y1, y2 = my(it["y"]), my(it["y"] + it["h"])
            it["x"], it["y"], it["w"], it["h"] = r2(x1), r2(y1), r2(max(1, x2 - x1)), r2(max(1, y2 - y1))
        if scale_text:
            if it.get("sw"): it["sw"] = r2(it["sw"] * f)
            if it.get("inset"): it["inset"] = r2(it["inset"] * f)

    for g in d.get("guides", []):
        mx, my = axes(side_of(g["on"]))
        g["pos"] = r2(my(g["pos"]) if g["o"] == "h" else mx(g["pos"]))

    if scale_text:
        for s in d["styles"]:
            for k in ("size", "lead"):
                s[k] = round(s[k] * f * 10) / 10
            for k in ("sb", "sa", "ind"):
                s[k] = r2(s.get(k, 0) * f)
        for c in d.get("charStyles", []):
            if c.get("size"): c["size"] = round(c["size"] * f * 10) / 10
        g = d.get("grid")
        if g:
            g["base"] = round(g.get("base", 14) * f * 10) / 10
            g["step"] = r2(g.get("step", 5) * f)
    if d.get("grid"):
        _, my = axes("R")
        d["grid"]["start"] = r2(my(d["grid"].get("start", old["margins"]["t"])))

    for k in ("w", "h", "bleed", "facing", "margins", "cols", "gutter", "name"):
        if k in new: d[k] = new[k]
    return fx, fy, f
