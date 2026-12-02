"""Règles en millimètres autour de la table de montage. On tire un repère en glissant depuis une règle."""
from PySide6.QtWidgets import QWidget
from PySide6.QtGui import QPainter, QColor, QPen, QFont
from PySide6.QtCore import Qt, QPoint, QPointF, QRectF

SIZE = 20
BG, LINE, TXT, MARK = QColor(246, 244, 240), QColor(200, 196, 188), QColor(110, 106, 98), QColor(58, 111, 240)


class Ruler(QWidget):
    def __init__(self, win, horizontal):
        super().__init__()
        self.win, self.horiz = win, horizontal
        self.marker = None            # position de la souris sur la table (mm)
        self.dragging = False
        if horizontal:
            self.setFixedHeight(SIZE); self.setCursor(Qt.SplitVCursor)
            self.setToolTip("Glisse vers la page pour poser un repère horizontal")
        else:
            self.setFixedWidth(SIZE); self.setCursor(Qt.SplitHCursor)
            self.setToolTip("Glisse vers la page pour poser un repère vertical")

    # ---------- repère de la page sous la souris (ou au centre de la vue) ----------
    def origin(self):
        c, R = self.win.canvas, self.win.renderer
        p = None
        if c.last_board:
            p = c.pl_at(*c.last_board, False)
        if p is None:
            vp = self.win.scroll.viewport()
            ctr = c.mapFromGlobal(vp.mapToGlobal(vp.rect().center()))
            p = c.pl_at(ctr.x() / c.S(), ctr.y() / c.S(), True)
        return (p["x"], p["y"]) if p else (0, 0)

    def _offset(self):
        """Pixel (dans la règle) qui correspond à 0 mm sur la table."""
        c = self.win.canvas
        g = c.mapToGlobal(QPoint(0, 0)) - self.mapToGlobal(QPoint(0, 0))
        return g.x() if self.horiz else g.y()

    def paintEvent(self, ev):
        qp = QPainter(self)
        qp.fillRect(self.rect(), BG)
        qp.setPen(LINE)
        if self.horiz: qp.drawLine(0, SIZE - 1, self.width(), SIZE - 1)
        else: qp.drawLine(SIZE - 1, 0, SIZE - 1, self.height())
        S = self.win.canvas.S()
        if S <= 0: return
        off = self._offset()
        o = self.origin()[0 if self.horiz else 1]
        length = self.width() if self.horiz else self.height()
        # pas des graduations selon le zoom
        major = next((m for m in (5, 10, 20, 50, 100, 200, 500) if m * S >= 46), 500)
        minor = next((m for m in (1, 2, 5, 10, 20, 50) if m * S >= 6 and major % m == 0), major)
        lo, hi = (0 - off) / S - o, (length - off) / S - o
        f = QFont(self.font()); f.setPixelSize(9); qp.setFont(f)
        k = int(lo // minor) - 1
        while k * minor <= hi + minor:
            v = k * minor
            px = off + (o + v) * S
            big = abs(v / major - round(v / major)) < 1e-6
            mid = not big and abs((v * 2) / major - round((v * 2) / major)) < 1e-6
            tick = 10 if big else (6 if mid else 3)
            qp.setPen(TXT if big else LINE)
            if self.horiz:
                qp.drawLine(QPointF(px, SIZE - 1), QPointF(px, SIZE - 1 - tick))
                if big: qp.drawText(QPointF(px + 2, 9), f"{v:g}")
            else:
                qp.drawLine(QPointF(SIZE - 1, px), QPointF(SIZE - 1 - tick, px))
                if big:
                    qp.save(); qp.translate(9, px + 2); qp.rotate(-90)
                    qp.drawText(QRectF(-40, -9, 38, 10), Qt.AlignRight | Qt.AlignVCenter, f"{v:g}"); qp.restore()
            k += 1
        if self.marker is not None:
            px = off + self.marker[0 if self.horiz else 1] * S
            qp.setPen(QPen(MARK, 1))
            if self.horiz: qp.drawLine(QPointF(px, 0), QPointF(px, SIZE))
            else: qp.drawLine(QPointF(0, px), QPointF(SIZE, px))
        qp.end()

    def set_marker(self, x, y):
        self.marker = (x, y); self.update()

    # ---------- tirer un repère ----------
    def _board(self, gpos):
        c = self.win.canvas
        lp = c.mapFromGlobal(gpos)
        return lp.x() / c.S(), lp.y() / c.S()

    def _over_view(self, gpos):
        vp = self.win.scroll.viewport()
        return vp.rect().contains(vp.mapFromGlobal(gpos))

    def mousePressEvent(self, e):
        if e.button() != Qt.LeftButton: return
        if not self.win.show_guides: self.win.set_view("guides", True)
        self.dragging = True

    def mouseMoveEvent(self, e):
        if not self.dragging: return
        g = e.globalPosition().toPoint()
        x, y = self._board(g)
        self.win.canvas.guide_ghost = ("h" if self.horiz else "v", x, y) if self._over_view(g) else None
        self.win.canvas.update()
        self.win.rulers_marker(x, y)

    def mouseReleaseEvent(self, e):
        if not self.dragging: return
        self.dragging = False
        g = e.globalPosition().toPoint()
        self.win.canvas.guide_ghost = None
        if self._over_view(g):
            x, y = self._board(g)
            self.win.add_guide("h" if self.horiz else "v", x, y)
        self.win.canvas.update()


class Corner(QWidget):
    def __init__(self):
        super().__init__(); self.setFixedSize(SIZE, SIZE); self.setToolTip("Règles en millimètres, depuis le coin de la page")

    def paintEvent(self, ev):
        qp = QPainter(self); qp.fillRect(self.rect(), BG); qp.setPen(LINE)
        qp.drawLine(SIZE - 1, 0, SIZE - 1, SIZE); qp.drawLine(0, SIZE - 1, SIZE, SIZE - 1)
        f = QFont(self.font()); f.setPixelSize(8); qp.setFont(f); qp.setPen(TXT)
        qp.drawText(self.rect(), Qt.AlignCenter, "mm"); qp.end()
