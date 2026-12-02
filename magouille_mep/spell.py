"""Correcteur orthographique (français), hors ligne.

Le dictionnaire vient du paquet libre pyspellchecker (licence MIT). Les mots que
l'utilisateur ajoute sont rangés dans un petit fichier texte, à côté de la session.
"""
import os, re
from functools import lru_cache
from PySide6.QtCore import QStandardPaths, QSettings

LETTRES = "A-Za-zÀ-ÖØ-öø-ÿŒœÆæ"
# un mot : des lettres (et des césures invisibles), éventuellement reliées par des traits d'union
MOT = re.compile(rf"[{LETTRES}­]+(?:-[{LETTRES}­]+)*")
APOS = "'’"

# vocabulaire du graphisme et de la reliure, souvent absent des dictionnaires courants
METIER = set("""intertitre intertitres garalde garaldes linéale linéales didone didones mécane mécanes réale réales humane humanes
incise incises gabarit gabarits folio folios foliotage colophon colophons grammage grammages zine zines fanzine fanzines
microédition autoédition autoéditer maquettiste maquettistes empagement interlignage crénage approche bas-de-casse
ligature ligatures veuve veuves orpheline orphelines massicot massicoter rogne rognage imposition imposer imposé imposés
piqûre dos-carré-collé cahier cahiers signature signatures reliure reliures relieur relieuse pelliculage typographe
typographie typographique typo typos serif sans-serif sérif empattement empattements graisse graisses italique
risographie riso sérigraphie offset prépresse quadrichromie cmjn rvb pantone fond-perdu""".split())

_checker = None
_perso = None
_ignores = set()


def _settings():
    return QSettings("Magouille", "Magouille met en page")


_on = None


def enabled():
    global _on
    if _on is None:
        _on = _settings().value("orthographe", True, type=bool)
    return _on


def set_enabled(on):
    global _on
    _on = bool(on); _settings().setValue("orthographe", _on)


def _perso_path():
    d = QStandardPaths.writableLocation(QStandardPaths.AppDataLocation)
    os.makedirs(d, exist_ok=True)
    return os.path.join(d, "dictionnaire-perso.txt")


def _load():
    global _checker, _perso
    if _checker is None:
        try:
            from spellchecker import SpellChecker
            _checker = SpellChecker(language="fr", distance=2)
        except Exception:
            _checker = False          # pas de dictionnaire : on ne souligne rien
    if _perso is None:
        _perso = set()
        try:
            with open(_perso_path(), encoding="utf-8") as f:
                _perso = {l.strip().lower() for l in f if l.strip()}
        except OSError:
            pass
    return _checker


def available():
    return bool(_load())


@lru_cache(maxsize=20000)
def _known(w):
    c = _load()
    if not c: return True
    lw = w.lower()
    if lw in _perso or lw in _ignores: return True
    if lw in c or lw in METIER: return True
    alt = lw.replace("œ", "oe").replace("æ", "ae")
    if alt != lw and alt in c: return True
    if "-" in lw:   # peut-être, c'est-à-dire... sinon chaque morceau
        return all(_known(p) for p in lw.split("-") if p)
    return False


def word_ok(w):
    w = w.replace("­", "")
    if len(w) < 2 or w.isupper():   # lettres seules et sigles : on laisse tranquille
        return True
    return _known(w)


@lru_cache(maxsize=4000)
def misspelled(text):
    """Plages (début, fin) des mots inconnus dans text."""
    if not _load(): return ()
    out = []
    for tok in re.finditer(r"\S+", text):
        s = tok.group(0)
        if any(ch.isdigit() for ch in s) or "@" in s or "/" in s or "{" in s or s.lower().startswith("www"):
            continue
        for m in MOT.finditer(s):
            a, b = m.start(), m.end()
            if b < len(s) and s[b] in APOS:     # l', qu', jusqu'...
                continue
            if not word_ok(m.group(0).strip("-")):
                out.append((tok.start() + a, tok.start() + b))
    return tuple(out)


def word_at(text, o):
    """(début, fin) du mot inconnu qui touche la position o, ou None."""
    for a, b in misspelled(text):
        if a <= o <= b:
            return a, b
    return None


def suggest(word, n=6):
    c = _load()
    if not c: return []
    w = word.replace("­", "")
    cands = c.candidates(w.lower()) or set()
    cands = sorted(cands, key=lambda x: -c.word_usage_frequency(x))[:n]
    if w[:1].isupper():
        cands = [x[:1].upper() + x[1:] for x in cands]
    return cands


def _reset():
    _known.cache_clear(); misspelled.cache_clear()


def add_word(word):
    _load()
    w = word.replace("­", "").strip().lower()
    if not w: return
    _perso.add(w)
    try:
        with open(_perso_path(), "a", encoding="utf-8") as f:
            f.write(w + "\n")
    except OSError:
        pass
    _reset()


def ignore(word):
    _ignores.add(word.replace("­", "").lower()); _reset()
