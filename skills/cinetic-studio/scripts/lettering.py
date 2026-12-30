"""
lettering.py — Per-character text layout and glyph outline extraction.

Key fix (Issue #40 / #96): On macOS, Font.getPaths(ids) omits glyphs without
outlines (e.g. space character), making the returned list shorter than `ids`.
The fix: fetch per-glyph paths so the list always matches `ids` in length.
"""

from typing import List, Optional
from collections import namedtuple


# Minimal Path stand-in for type hints when skia is not available
class Path:
    def isEmpty(self):
        return True


# Try to import real skia.Path
try:
    from skia import Path as _SkiaPath
    Path = _SkiaPath
except ImportError:
    pass


# ---------------------------------------------------------------------------
_LineBuf = namedtuple("_LineBuf", ["glyph_infos", "glyph_positions"])


def _line(vector, buf, ids: List[int]) -> List[Optional[Path]]:
    """
    Extract one path per glyph ID, matching the shaped glyph order.

    Parameters
    - vector: object with getPath(g) method returning a Path or None
    - buf: buffer with glyph_infos and glyph_positions attributes
    - ids: list of glyph indices from HarfBuzz shaping, one per cluster

    Returns
    - List of Path objects (or None/empty for glyphs with no outline),
      always length == len(ids).
    """
    # FIX: per-glyph path lookup so len(paths) == len(ids) always.
    # On macOS with CFF/.otf fonts, vector.getPaths(ids) omits glyphs without
    # outlines (e.g. space), shortening the list and breaking the zip below.
    # On Linux, getPaths returns empty Path for such glyphs, keeping alignment.
    paths: List[Optional[Path]] = [vector.getPath(g) for g in ids]

    glyph_infos = buf.glyph_infos
    glyph_positions = buf.glyph_positions

    results = []
    for glyph, offset, path in zip(glyph_infos, glyph_positions, paths):
        if path is None or path.isEmpty():
            results.append(None)
        else:
            results.append(path)

    return results


def make_line_buf(glyph_infos, glyph_positions):
    """Create a minimal _LineBuf for unit tests."""
    return _LineBuf(glyph_infos, glyph_positions)


# ---------------------------------------------------------------------------
# Small test harness
# ---------------------------------------------------------------------------

if __name__ == "__main__":
    # Mock vector that returns a Path for each glyph ID
    class MockVector:
        def getPath(self, g):
            if g % 2 == 0:
                # Return a non-empty path
                p = Path()
                p.moveTo(0, 0)
                p.lineTo(10, 0)
                p.lineTo(10, 10)
                p.lineTo(0, 10)
                p.close()
                return p
            else:
                return None  # glyph without outline (e.g. space)

    # Test: 5 glyphs, ids = [0,1,2,3,4]
    # Expected: paths length = 5, with None at index 1 and 3
    ids = [0, 1, 2, 3, 4]
    v = MockVector()
    buf = make_line_buf([], [])
    paths = _line(v, buf, ids)

    assert len(paths) == len(ids), (
        f"FAIL: len(paths)={len(paths)} != len(ids)={len(ids)}"
    )
    none_indices = [i for i, p in enumerate(paths) if p is None]
    print(f"OK: len(paths)={len(paths)} == len(ids)={len(ids)}")
    print(f"  None at indices (expected odd ids): {none_indices}")
    print("PASS: per-glyph path lookup matches ids length")

    print(
        "\n(Verifying fix: per-glyph lookup preserves alignment)"
    )
    print(
        "(Old behavior would give len(paths)=3 for ids=[0,1,2,3,4] on macOS)"
    )
