"""Fond et contour dans la barre d'outils, façon InDesign :
carré plein = fond, carré creux = contour, flèche = inverser, petits carrés = par défaut,
□ / T = la couleur s'applique au bloc ou au texte, et les deux boutons du bas appliquent la dernière couleur ou « aucune »."""
from PySide6.QtWidgets import QWidget, QVBoxLayout, QHBoxLayout, QToolButton, QMenu
from PySide6.QtGui import QPainter, QColor, QPen, QPainterPath, QFont, QPixmap, QIcon
from PySide6.QtCore import Qt, QRectF, QPointF, QSize
from .textflow import swatch_qcolor

W = 44
EDGE = QColor(90, 88, 84)


def _none(qp, r):
    qp.fillRect(r, Qt.white)
    qp.setPen(QPen(QColor(220, 45, 45), 2)); qp.drawLine(r.bottomLeft() + QPointF(1, -1), r.topRight() + QPointF(-1, 1))


class FillStroke(QWidget):
    def __init__(self, win):
        super().__init__(); self.win = win
        self.setFixedSize(W, 50); self.setMouseTracking(True)
        self.r_def = QRectF(3, 2, 11, 11)       # par défaut
        self.r_swap = QRectF(29, 2, 12, 12)     # inverser
        self.r_fill = QRectF(5, 14, 23, 23)
        self.r_stroke = QRectF(16, 25, 23, 23)
        self.setToolTip("Fond (carré plein) et contour (carré creux).\nClic pour choisir lequel tu modifies, double-clic pour choisir sa couleur.\n"
                        "Flèche : inverser fond et contour (Maj+X). Petits carrés : par défaut (D).")

    def colors(self):
        return self.win.fs_current()

    def _sq(self, qp, r, sid, hollow):
        col = swatch_qcolor(self.win.doc, sid) if sid else None
        if not hollow:
            if col is None: _none(qp, r)
            else: qp.fillRect(r, col)
            qp.setPen(QPen(EDGE, 1)); qp.setBrush(Qt.NoBrush); qp.drawRect(r)
        else:
            inner = r.adjusted(6, 6, -6, -6)
            path = QPainterPath(); path.addRect(r); path.addRect(inner)
            if col is None:
                qp.save(); qp.setClipPath(path); _none(qp, r); qp.restore()
            else:
                qp.fillPath(path, col)
            qp.setPen(QPen(EDGE, 1)); qp.setBrush(Qt.NoBrush); qp.drawRect(r); qp.drawRect(inner)

    def paintEvent(self, ev):
        qp = QPainter(self); qp.setRenderHint(QPainter.Antialiasing, False)
        fill, stroke = self.colors()
        # par défaut : petit fond blanc + petit contour noir
        d = self.r_def
        qp.setPen(QPen(EDGE, 1)); qp.setBrush(Qt.white); qp.drawRect(QRectF(d.x(), d.y(), 7, 7))
        qp.setBrush(Qt.NoBrush); qp.setPen(QPen(QColor(20, 20, 20), 2)); qp.drawRect(QRectF(d.x() + 4, d.y() + 4, 6, 6))
        # inverser : petite flèche courbe
        qp.setRenderHint(QPainter.Antialiasing, True)
        s = self.r_swap; qp.setPen(QPen(EDGE, 1.3))
        path = QPainterPath(QPointF(s.left() + 1, s.top() + 3)); path.quadTo(QPointF(s.right() - 2, s.top() + 2), QPointF(s.right() - 3, s.bottom() - 1))
        qp.drawPath(path)
        qp.drawLine(QPointF(s.left() + 1, s.top() + 3), QPointF(s.left() + 4, s.top()))
        qp.drawLine(QPointF(s.left() + 1, s.top() + 3), QPointF(s.left() + 4, s.top() + 6))
        qp.drawLine(QPointF(s.right() - 3, s.bottom() - 1), QPointF(s.right() - 6, s.bottom() - 4))
        qp.drawLine(QPointF(s.right() - 3, s.bottom() - 1), QPointF(s.right(), s.bottom() - 4))
        qp.setRenderHint(QPainter.Antialiasing, False)
        # le carré actif passe devant
        if self.win.fs_target == "fill":
            self._sq(qp, self.r_stroke, stroke, True); self._sq(qp, self.r_fill, fill, False)
        else:
            self._sq(qp, self.r_fill, fill, False); self._sq(qp, self.r_stroke, stroke, True)
        qp.end()

    def _hit(self, pos):
        p = QPointF(pos)
        if self.r_def.contains(p): return "default"
        if self.r_swap.contains(p): return "swap"
        front, back = (self.r_fill, self.r_stroke) if self.win.fs_target == "fill" else (self.r_stroke, self.r_fill)
        if front.contains(p): return self.win.fs_target
        if back.contains(p): return "stroke" if self.win.fs_target == "fill" else "fill"
        return None

    def mousePressEvent(self, e):
        h = self._hit(e.position())
        if h == "default": self.win.fs_default()
        elif h == "swap": self.win.fs_swap()
        elif h in ("fill", "stroke"):
            self.win.fs_set_target(h)
            if e.button() == Qt.RightButton: self.pick(e.globalPosition().toPoint())

    def mouseDoubleClickEvent(self, e):
        h = self._hit(e.position())
        if h in ("fill", "stroke"):
            self.win.fs_set_target(h); self.pick(e.globalPosition().toPoint())

    def pick(self, gpos):
        from .panels import chip
        m = QMenu(self)
        m.addAction(chip(None), "Aucune", lambda: self.win.fs_apply(None))
        for s in self.win.doc.d["swatches"]:
            m.addAction(chip(swatch_qcolor(self.win.doc, s["id"])), s["name"], lambda sid=s["id"]: self.win.fs_apply(sid))
        m.addSeparator(); m.addAction("Ouvrir le nuancier…", self.win.show_swatches)
        m.exec(gpos)


class _Mini(QToolButton):
    """Petit bouton dessiné : carré de la dernière couleur, ou « aucune »."""
    def __init__(self, win, kind):
        super().__init__(); self.win, self.kind = win, kind
        self.setFixedSize(18, 18); self.setAutoRaise(True); self.setStyleSheet("QToolButton{padding:0}")

    def paintEvent(self, ev):
        super().paintEvent(ev)
        qp = QPainter(self); r = QRectF(3, 3, 12, 12)
        if self.kind == "none": _none(qp, r)
        else:
            col = swatch_qcolor(self.win.doc, self.win.fs_last) if self.win.fs_last else None
            if col is None: _none(qp, r)
            else: qp.fillRect(r, col)
        qp.setPen(QPen(EDGE, 1)); qp.drawRect(r); qp.end()


class ColorTools(QWidget):
    """Bloc complet pour la barre d'outils."""
    def __init__(self, win):
        super().__init__(); self.win = win
        L = QVBoxLayout(self); L.setContentsMargins(0, 6, 0, 2); L.setSpacing(3)
        self.fs = FillStroke(win); L.addWidget(self.fs, 0, Qt.AlignHCenter)
        h = QHBoxLayout(); h.setSpacing(2); h.setContentsMargins(0, 0, 0, 0)
        self.b_box, self.b_txt = QToolButton(), QToolButton()
        self.b_box.setIcon(self._icon("box")); self.b_txt.setIcon(self._icon("text"))
        self.b_box.setToolTip("La couleur s'applique au bloc"); self.b_txt.setToolTip("La couleur s'applique au texte (à la sélection si tu écris, sinon à tout le texte du bloc)")
        for b, mode in ((self.b_box, "box"), (self.b_txt, "text")):
            b.setCheckable(True); b.setFixedSize(20, 18); b.setIconSize(QSize(13, 13)); b.setAutoRaise(True); b.setStyleSheet("QToolButton{padding:0;border-radius:4px} QToolButton:checked{background:#dfe6fb;border:1px solid #3a6ff0}"); b.clicked.connect(lambda _=0, mode=mode: win.fs_set_mode(mode)); h.addWidget(b)
        L.addLayout(h)
        h2 = QHBoxLayout(); h2.setSpacing(2); h2.setContentsMargins(0, 0, 0, 0)
        self.b_apply, self.b_none = _Mini(win, "last"), _Mini(win, "none")
        self.b_apply.setToolTip("Appliquer la dernière couleur utilisée (,)"); self.b_none.setToolTip("Aucune couleur (/)")
        self.b_apply.clicked.connect(lambda: win.fs_apply(win.fs_last)); self.b_none.clicked.connect(lambda: win.fs_apply(None))
        h2.addWidget(self.b_apply); h2.addWidget(self.b_none)
        L.addLayout(h2)
        self.refresh()

    @staticmethod
    def _icon(kind):
        pm = QPixmap(28, 28); pm.fill(Qt.transparent); qp = QPainter(pm); qp.setRenderHint(QPainter.Antialiasing)
        qp.setPen(QPen(EDGE, 2.4))
        if kind == "box":
            qp.drawRect(QRectF(5, 5, 18, 18))
        else:
            f = QFont("Serif"); f.setPixelSize(24); f.setBold(True); qp.setFont(f); qp.drawText(QRectF(0, 0, 28, 28), Qt.AlignCenter, "T")
        qp.end(); return QIcon(pm)

    def refresh(self):
        self.b_box.setChecked(self.win.fs_mode == "box"); self.b_txt.setChecked(self.win.fs_mode == "text")
        self.fs.update(); self.b_apply.update()
