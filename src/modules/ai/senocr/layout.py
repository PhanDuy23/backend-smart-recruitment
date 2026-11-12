"""OCR-free whitespace segmentation; no text, labels or CV-specific coordinates.

Produces reading-order crops for local SenOCR experiments. Photos, colored
backgrounds, tables and touching columns can defeat the heuristic.
"""

from dataclasses import dataclass

from modules.ai.senocr.foreground import foreground_mask


@dataclass(frozen=True)
class Region:
    bbox: tuple[int, int, int, int]


def _runs(values):
    start = None
    result = []
    for i, value in enumerate(values):
        if value and start is None:
            start = i
        elif not value and start is not None:
            result.append((start, i))
            start = None
    if start is not None:
        result.append((start, len(values)))
    return result


def detect_regions(
    image, *, max_regions: int = 24, foreground=None, allow_sparse_gutters=False
) -> list[Region]:
    """Split strong gutters first, then large horizontal whitespace gaps.

    Original pixels remain unchanged. Thresholds scale with the page and its
    estimated text-line height; references/model output never enter this step.
    """
    import numpy as np

    if max_regions < 1:
        raise ValueError('max_regions must be positive')
    mask = foreground_mask(image)[0] if foreground is None else foreground.copy()
    if mask.shape != (image.height, image.width):
        raise ValueError('foreground shape must match image')
    h, w = mask.shape
    # Ignore thin straight rules in the segmentation mask only, not in OCR crops.
    for y, row in enumerate(mask):
        if any(b - a > 0.65 * w for a, b in _runs(row)):
            if sum(mask[max(0, y - 2) : min(h, y + 3), :].sum(axis=1) > w * 0.65) <= 3:
                mask[y, :] = False
    for x in range(w):
        if any(b - a > 0.4 * h for a, b in _runs(mask[:, x])):
            if sum(mask[:, max(0, x - 2) : min(w, x + 3)].sum(axis=0) > h * 0.4) <= 3:
                mask[:, x] = False
    bands = [b - a for a, b in _runs(mask.any(axis=1)) if 3 <= b - a <= h * 0.045]
    line_height = (
        min(float(np.median(bands)), max(8, h * 0.012)) if bands else max(8, h * 0.01)
    )
    minimum_y_gap = max(10, line_height * 0.9)
    leaves = []
    sparse_cuts = []

    def visit(box, depth=0, budget=max_regions):
        x0, y0, x1, y1 = box
        sub = mask[y0:y1, x0:x1]
        ys, xs = np.nonzero(sub)
        if not len(xs):
            return
        x0, x1 = x0 + int(xs.min()), x0 + int(xs.max()) + 1
        y0, y1 = y0 + int(ys.min()), y0 + int(ys.max()) + 1
        sub = mask[y0:y1, x0:x1]
        if y1 - y0 < 4 or x1 - x0 < 4:
            return
        if depth >= 10 or budget <= 1:
            leaves.append((x0, y0, x1, y1))
            return
        vertical = []
        sparse = False
        for a, b in _runs(~sub.any(axis=0)):
            if b - a < max(12, w * 0.012):
                continue
            left, right = sub[:, :a], sub[:, b:]
            if min(a, sub.shape[1] - b) < w * 0.12:
                continue
            if min(left.any(axis=1).sum(), right.any(axis=1).sum()) < line_height * 5:
                continue
            vertical.append((b - a, (a + b) // 2))
        header_gap = y0 < h * 0.08 and any(
            b - a >= max(minimum_y_gap, h * 0.015) and y0 + (a + b) / 2 < h * 0.3
            for a, b in _runs(~sub.any(axis=1))
        )
        if (
            allow_sparse_gutters
            and not vertical
            and sub.shape[0] >= h * 0.35
            and not header_gap
        ):
            # Sparse JPEG/rule noise must not close a genuine narrow gutter.
            # Both sides still need several text lines and substantial width.
            for a, b in _runs(sub.sum(axis=0) <= max(1, sub.shape[0] * 0.01)):
                if b - a < max(3, w * 0.002):
                    continue
                if min(a, sub.shape[1] - b) < w * 0.12:
                    continue
                left, right = sub[:, :a], sub[:, b:]
                if (
                    min(left.any(axis=1).sum(), right.any(axis=1).sum())
                    < line_height * 5
                ):
                    continue
                vertical.append((b - a, (a + b) // 2))
                sparse = True
        if vertical:
            _, cut = max(vertical)
            if sparse:
                sparse_cuts.append((x0 + cut, y0, y1))
            first = max(1, min(budget - 1, round(budget * cut / sub.shape[1])))
            visit((x0, y0, x0 + cut, y1), depth + 1, first)
            visit((x0 + cut, y0, x1, y1), depth + 1, budget - first)
            return
        gaps = [
            (b - a, (a + b) // 2)
            for a, b in _runs(~sub.any(axis=1))
            if b - a >= minimum_y_gap
        ]
        if gaps:
            _, cut = max(gaps)
            first = max(1, min(budget - 1, round(budget * cut / sub.shape[0])))
            visit((x0, y0, x1, y0 + cut), depth + 1, first)
            visit((x0, y0 + cut, x1, y1), depth + 1, budget - first)
            return
        leaves.append((x0, y0, x1, y1))

    visit((0, 0, w, h))
    # Small source-pixel padding protects strokes at tight ink bounds.
    output = []
    for a, b, c, d in leaves:
        left, right = max(0, a - 2), min(w, c + 2)
        for cut, top, bottom in sparse_cuts:
            if top <= b and d <= bottom:
                if c <= cut:
                    right = min(right, cut)
                elif a >= cut:
                    left = max(left, cut)
        output.append(Region((left, max(0, b - 2), right, min(h, d + 2))))
    return output


def split_tall_regions(image, regions, *, foreground, max_regions=48):
    """Bound tall adaptive-page crops using actual low-ink row gaps.

    Do not cut through a text line to satisfy the height target. Return any
    unbounded crop explicitly for audit; callers still enforce generation limits.
    """
    if foreground.shape != (image.height, image.width):
        raise ValueError('foreground shape must match image')
    if max_regions < len(regions):
        raise ValueError('max_regions must accommodate input regions')
    maximum_height = max(96, round(image.height * 0.22))
    pending, output, splits = list(regions), [], []
    while pending:
        region = pending.pop(0)
        a, b, c, d = region.bbox
        local = foreground[b:d, a:c]
        if d - b <= maximum_height or len(output) + len(pending) + 1 >= max_regions:
            output.append(region)
            continue
        candidates = []
        for start, end in _runs(local.sum(axis=1) <= max(1, (c - a) * 0.002)):
            start = max(start, round((d - b) * 0.2))
            end = min(end, round((d - b) * 0.8))
            if end - start >= 3:
                candidates.append(
                    (
                        end - start,
                        -abs((start + end) / 2 - (d - b) / 2),
                        (start + end) // 2,
                    )
                )
        if not candidates:
            output.append(region)
            continue
        _, _, cut = max(candidates)
        parts = []
        for top, bottom in ((b, b + cut), (b + cut, d)):
            ys, xs = foreground[top:bottom, a:c].nonzero()
            if len(xs):
                parts.append(
                    Region(
                        (
                            max(a, a + int(xs.min()) - 2),
                            max(top, top + int(ys.min()) - 2),
                            min(c, a + int(xs.max()) + 3),
                            min(bottom, top + int(ys.max()) + 3),
                        )
                    )
                )
        splits.append(
            {'source_bbox': list(region.bbox), 'parts': [p.bbox for p in parts]}
        )
        pending[0:0] = parts
    return output, {
        'maximum_height': maximum_height,
        'splits': splits,
        'unsplit_tall_regions': [
            list(r.bbox) for r in output if r.bbox[3] - r.bbox[1] > maximum_height
        ],
    }
