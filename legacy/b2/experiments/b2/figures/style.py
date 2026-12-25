"""Vector-first typography and accessible replicated studies. No estimation work lives here."""

import os, hashlib, json
from pathlib import Path
from contextlib import contextmanager
from datetime import datetime, timezone

ROOT = Path(__file__).resolve().parents[1]
TMP = ROOT / "tmp" / "mpl"
os.environ.setdefault("MPLCONFIGDIR", str(TMP))
import matplotlib

matplotlib.use("Agg")
import matplotlib as mpl
from matplotlib import pyplot as plt, font_manager as fm
from matplotlib.colors import LinearSegmentedColormap
from matplotlib.lines import Line2D
from matplotlib.patches import Rectangle
from fontTools.ttLib import TTFont
from fontTools.varLib.instancer import instantiateVariableFont
from PIL import Image
from pypdf import PdfReader
from functools import lru_cache

INK = "#172B3D"
DARK = "#0C273C"
SLATE = "#435C6A"
MUTED = "#536C77"
SEA = "#006D73"
BLUE = "#205E9A"
RED = "#AC421B"
GOLD = "#F0AC38"
PLUM = "#714089"
CLOUD = "#EFF5F7"
LINE = "#CCD8DC"
LIME = "#E2F3EF"
BG = "white"
WIDTH = 7.10
AMBITION = LinearSegmentedColormap.from_list(
    "adoption", ["#FCFCFA", "#CDE4E4", "#85C7C0", "#439F9F", "#16797D", "#155567", "#12344D"]
)
RANK = LinearSegmentedColormap.from_list(
    "order", ["#10576C", "#287F8B", "#A3D2CD", "#E7F3EE", "#F7F7F2", "#F6E4D1", "#EAC4A1"]
)
FILENAME = "NotoSansSC.ttf"
HASH = "a3041811a78c361b1de50f953c805e0244951c21c5bd412f7232ef0d899af0da"


def signature(p):
    return hashlib.sha256(Path(p).read_bytes()).hexdigest()


@lru_cache
def face(bold=False):
    kind = "Bold" if bold else "Regular"
    weight = 700 if bold else 400
    src = Path(__file__).parent / "fonts" / FILENAME
    assert signature(src) == HASH
    p = TMP / (HASH[:10] + "-sc-" + str(weight) + ".ttf")
    if not p.exists():
        p.parent.mkdir(parents=True, exist_ok=True)
        font = TTFont(src)
        instantiateVariableFont(font, {"wght": weight}, inplace=True)
        font.recalcTimestamp = False
        # Clear cached variable axis style names from the working copy.
        for k, label in (
            (1, "TM Sans SC"),
            (2, kind),
            (4, "TM Sans SC " + kind),
            (6, "TMSansSC-" + kind),
            (16, "TM Sans SC"),
            (17, kind),
        ):
            font["name"].removeNames(nameID=k)
            font["name"].setName(label, k, 3, 1, 0x409)
        tmp = p.with_suffix(".%d.tmp" % os.getpid())
        font.save(tmp)
        tmp.replace(p)
    fm.fontManager.addfont(str(p))
    return fm.FontProperties(fname=str(p)).get_name()


@contextmanager
def context():
    face(True)
    with mpl.rc_context(
        {
            "font.family": ["DejaVu Sans", face()],
            "font.size": 8.2,
            "axes.labelsize": 8.2,
            "axes.labelcolor": INK,
            "text.color": INK,
            "xtick.color": SLATE,
            "ytick.color": SLATE,
            "axes.spines.top": False,
            "axes.spines.right": False,
            "axes.spines.left": False,
            "axes.spines.bottom": False,
            "axes.edgecolor": LINE,
            "axes.linewidth": 0.55,
            "axes.titlelocation": "left",
            "xtick.major.size": 0,
            "ytick.major.size": 0,
            "xtick.labelsize": 7.4,
            "ytick.labelsize": 7.4,
            "xtick.major.pad": 3,
            "ytick.major.pad": 2.5,
            "lines.solid_capstyle": "round",
            "figure.facecolor": BG,
            "axes.facecolor": BG,
            "axes.unicode_minus": True,
            "path.simplify": False,
            "savefig.transparent": False,
            "savefig.facecolor": BG,
            "svg.fonttype": "path",
            "pdf.fonttype": 42,
            "ps.fonttype": 42,
            "pdf.compression": 8,
        }
    ):
        yield


def label(f, x, y, s, sz=8.2, col=INK, b=False, ha="left", va="center", **kw):
    return f.text(x, y, s, ha=ha, va=va, color=col, fontsize=sz, weight="bold" if b else "normal", **kw)


def rule(f, x1, y1, x2, y2, c=LINE, lw=0.6):
    a = Line2D([x1, x2], [y1, y2], transform=f.transFigure, color=c, linewidth=lw)
    f.add_artist(a)
    return a


def rect(f, x, y, w, h, col, ec="none", **kw):
    q = Rectangle((x, y), w, h, transform=f.transFigure, facecolor=col, edgecolor=ec, **kw)
    f.add_artist(q)
    return q


def tr(lang, cn, en):
    return cn if lang == "zh" else en


def version(tag, lang):
    return {
        "pilot_develop": tr(lang, "开发实验 · 4 款 Qwen", "DEVELOPMENT · 4 Qwen services"),
        "b2_develop": tr(lang, "B2 · 开发组", "B2 · DEVELOPMENT"),
        "b2_confirm": tr(lang, "B2 · 既往确认组", "B2 · REUSED CONFIRMATION SET"),
    }[tag]


def heading(f, num, title, sub, tag, lang):
    h = f.get_figheight()
    label(f, 0.02, 1 - 0.155 / h, num, 10.4, SEA, True)
    label(f, 0.098, 1 - 0.155 / h, title, 11.6, DARK, True)
    label(f, 0.98, 1 - 0.155 / h, version(tag, lang), 7.2, MUTED, False, "right")
    label(f, 0.02, 1 - 0.368 / h, sub, 8.05, SLATE)
    rule(f, 0.02, 1 - 0.481 / h, 0.98, 1 - 0.481 / h)


def tint(x):
    r, g, b = x[:3]
    return "#FFFFFF" if 0.2126 * r + 0.7152 * g + 0.0722 * b < 0.56 else DARK


def checkpoint(fig, folder, name, lang, tag, sources, description, dpi=600, overwrite=False):
    folder.mkdir(parents=True, exist_ok=True)
    prefix = folder / f"{name}_{lang}"
    formats = ("pdf", "png", "svg")
    for ext in (*formats, "json"):
        if prefix.with_suffix("." + ext).exists() and not overwrite:
            raise FileExistsError(prefix)

    def tmp(ext):
        return prefix.with_suffix(".tmp." + ext)

    fig.canvas.draw()
    renderer = fig.canvas.get_renderer()
    wd, ht = fig.canvas.get_width_height()
    texts = []
    # Ticks beyond the view interval are retained by a Locator but omitted by Axis.draw.
    hidden = set()
    for ax in fig.axes:
        for part in (ax.xaxis, ax.yaxis):
            drawn = set(part._update_ticks()) if part.get_visible() else set()
            for tick in set(part.majorTicks + part.minorTicks) - drawn:
                hidden.update((id(tick.label1), id(tick.label2)))
    for t in fig.findobj(mpl.text.Text):
        if id(t) in hidden:
            continue
        if not t.get_visible() or not t.get_text().strip():
            continue
        if t.axes is not None and not t.axes.axison:
            continue
        box = t.get_window_extent(renderer)
        if box.width < 0.01 or box.height < 0.01:
            continue
        # A text object may be both the original x/y label and a hidden offset.
        if min(box.x0, box.y0, wd - box.x1, ht - box.y1) < -2:
            raise ValueError(("out of bounds", name, lang, t.get_text(), list(box.bounds), wd, ht))
        texts.append([t.get_fontsize(), t.get_text()])
    filemeta = {}
    for ext in formats:
        meta = (
            {
                "Title": description,
                "Creator": "Token Market B2 · figures",
                "CreationDate": datetime(2026, 12, 17, tzinfo=timezone.utc),
            }
            if ext == "pdf"
            else {"Date": "2026-12-17", "Description": description}
            if ext == "svg"
            else {"Description": description}
        )
        with mpl.rc_context({"svg.hashsalt": "tm-b2"}):
            fig.savefig(tmp(ext), format=ext, dpi=dpi, metadata=meta)
        if ext == "png":
            with Image.open(tmp(ext)) as im:
                assert abs(im.info["dpi"][0] - dpi) < 0.1 and im.width > 3000
                if im.mode == "RGBA":
                    assert im.getchannel("A").getextrema() == (255, 255)
                res = list(im.size)
        if ext == "pdf":
            pg = PdfReader(tmp(ext)).pages[0]
            fonts = pg["/Resources"]["/Font"].get_object()
            subs = list({str(v.get_object()["/Subtype"]) for v in fonts.values()})
            assert "/Type3" not in subs and len(pg.images) == 0
            assert abs(float(pg.mediabox.width) - fig.get_figwidth() * 72) < 0.3
        filemeta[ext] = {"bytes": tmp(ext).stat().st_size, "sha256": signature(tmp(ext))}
    for ext in formats:
        tmp(ext).replace(prefix.with_suffix("." + ext))
    record = dict(
        version=tag,
        name=name,
        language=lang,
        description=description,
        inch=list(fig.get_size_inches()),
        pixels=res,
        dpi=dpi,
        fonts=subs,
        text_min=min(t[0] for t in texts),
        sources={str(p.name): signature(p) for p in sources},
        files=filemeta,
        matplotlib=mpl.__version__,
    )
    prefix.with_suffix(".json").write_text(json.dumps(record, indent=2, ensure_ascii=False))
    print(prefix, record["pixels"], record["text_min"], flush=True)
    plt.close(fig)
    return record
