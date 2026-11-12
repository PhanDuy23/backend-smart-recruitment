"""Visual-only refinement of short panels and right-aligned text fields.

No date regex, label lookup, spelling repair or text deduplication is used.
"""

from modules.ai.senocr.foreground import foreground_mask
from modules.ai.senocr.layout import Region, _runs


def remove_color_icons(image):
    """Remove isolated filled colored badges; preserve source and text glyphs.

    Conservative color-component geometry, not a semantic icon classifier.
    Returned boxes are explicit so any removed content can be audited.
    """
    import numpy as np

    array = np.asarray(image.convert('RGB')).copy()
    width = array.shape[1]
    color = (array.max(axis=2).astype(int) - array.min(axis=2) > 70) & (
        array.min(axis=2) < 160
    )
    parents, pieces = [], []

    def find(i):
        while parents[i] != i:
            parents[i] = parents[parents[i]]
            i = parents[i]
        return i

    previous = []
    for y, row in enumerate(color):
        current = []
        for a, b in _runs(row):
            index = len(parents)
            parents.append(index)
            pieces.append((a, y, b, y + 1, b - a))
            for c, d, old in previous:
                if c <= b and d >= a:
                    parents[find(index)] = find(old)
            current.append((a, b, index))
        previous = current
    groups = {}
    for i, (a, b, c, d, area) in enumerate(pieces):
        key = find(i)
        if key not in groups:
            groups[key] = [a, b, c, d, area]
        else:
            old = groups[key]
            groups[key] = [
                min(a, old[0]),
                min(b, old[1]),
                max(c, old[2]),
                max(d, old[3]),
                area + old[4],
            ]
    boxes = []
    for a, b, c, d, area in groups.values():
        w, h = c - a, d - b
        if not (width * 0.018 <= w <= width * 0.085 and 0.65 <= w / h <= 1.6):
            continue
        if area / (w * h) < 0.65:
            continue
        patch = array[b:d, a:c]
        white_fraction = (
            (patch.min(axis=2) > 220) & (patch.max(axis=2) - patch.min(axis=2) < 40)
        ).mean()
        if white_fraction < 0.05:
            continue
        boxes.append((a, b, c, d))
        array[b:d, a:c] = 255
    from PIL import Image

    return Image.fromarray(array), boxes


def refine_fields(image, regions, *, max_regions=48, foreground=None):
    """Split short columns and rows containing distant text on their right."""
    import numpy as np

    mask = foreground_mask(image)[0] if foreground is None else foreground.copy()
    if mask.shape != (image.height, image.width):
        raise ValueError('foreground shape must match image')
    height, width = mask.shape
    if max_regions < len(regions):
        raise ValueError('max_regions must accommodate the input regions')
    # Thin horizontal dividers must not join otherwise separated fields.
    for y, row in enumerate(mask):
        if any(b - a > width * 0.65 for a, b in _runs(row)):
            if (
                sum(mask[max(0, y - 2) : min(height, y + 3)].sum(axis=1) > width * 0.65)
                <= 3
            ):
                mask[y] = False

    def trim(box):
        a, b, c, d = box
        ys, xs = np.nonzero(mask[b:d, a:c])
        if not len(xs):
            return None
        x0, x1 = a + int(xs.min()), a + int(xs.max()) + 1
        y0, y1 = b + int(ys.min()), b + int(ys.max()) + 1
        if y1 - y0 < 4 or x1 - x0 < 4:
            return None
        # Padding limited to the proposed partition so a neighbor is not repeated.
        return Region((max(a, x0 - 2), max(b, y0 - 2), min(c, x1 + 2), min(d, y1 + 2)))

    output = []
    for index, region in enumerate(regions):
        a, b, c, d = region.bbox
        local = mask[b:d, a:c].copy()
        capacity = max_regions - len(output) - (len(regions) - index - 1)
        if d - b >= height * 0.04:
            for x in range(local.shape[1]):
                if any(v - u > (d - b) * 0.65 for u, v in _runs(local[:, x])):
                    neighbors = local[:, max(0, x - 2) : min(c - a, x + 3)].sum(axis=0)
                    if sum(neighbors > (d - b) * 0.65) <= 3:
                        local[:, x] = False
            mask[b:d, a:c] = local
        if d - b <= height * 0.065 and c - a >= width * 0.6:
            # A compact multi-field panel: read each column top-to-bottom.
            cuts = [
                (x + y) // 2
                for x, y in _runs(~local.any(axis=0))
                if y - x >= width * 0.04
                and x >= width * 0.1
                and local.shape[1] - y >= width * 0.1
            ]
            if cuts:
                edges = [0, *cuts, c - a]
                parts = [
                    trim((a + x, b, a + y, d))
                    for x, y in zip(edges, edges[1:], strict=False)
                ]
                parts = [p for p in parts if p]
                # A label plus multiple value columns is a compact panel;
                # ordinary two-column field rows retain row-wise association.
                if len(parts) >= 3 and len(parts) <= capacity:
                    output.extend(parts)
                    continue
        bands = _runs(local.sum(axis=1) > 1)
        merged = []
        for start, end in bands:
            if merged and start - merged[-1][1] <= 3:
                merged[-1] = (merged[-1][0], end)
            else:
                merged.append((start, end))
        field_rows = []
        for top, bottom in merged:
            if bottom - top > height * 0.035:
                continue
            strip = local[top:bottom]
            candidates = [
                (y - x, (x + y) // 2)
                for x, y in _runs(~strip.any(axis=0))
                if y - x >= width * 0.04
                and (
                    x > width * 0.15
                    or (
                        d - b <= height * 0.02
                        and c - a >= width * 0.5
                        and x > width * 0.03
                        and x < width * 0.1
                        and y - x > width * 0.15
                    )
                )
                and a + y > width * 0.70
                and strip.shape[1] - y > width * 0.06
            ]
            if candidates:
                _, cut = max(candidates)
                field_rows.append((b + top, b + bottom, a + cut))
        if not field_rows:
            output.append(region)
            continue
        parts = []
        cursor = b
        for top, bottom, cut in field_rows:
            parts += [
                trim((a, cursor, c, top)),
                trim((a, top, cut, bottom)),
                trim((cut, top, c, bottom)),
            ]
            cursor = bottom
        parts.append(trim((a, cursor, c, d)))
        parts = [p for p in parts if p]
        if len(parts) <= capacity:
            output.extend(parts)
        else:
            output.append(region)
    return output


def trim_heading_rules(image, regions):
    """Trim detached thin horizontal rules from compact heading crops.

    Only crop blank/rule margins; never repaint text or touch the source image.
    Keep uncertain rows or text that continues beyond the rule.
    """
    import numpy as np

    output, audit = [], []
    for region in regions:
        a, b, c, d = region.bbox
        if d - b > image.height * 0.02 or c - a < image.width * 0.4:
            output.append(region)
            continue
        mask = foreground_mask(image.crop(region.bbox))[0]
        clean = mask.copy()
        rules = []
        for y, row in enumerate(mask):
            for x0, x1 in _runs(row):
                if x1 - x0 >= (c - a) * 0.25:
                    rules.append((y, x0, x1))
        if not rules or max(y for y, _, _ in rules) - min(y for y, _, _ in rules) > 2:
            output.append(region)
            continue
        for y, x0, x1 in rules:
            clean[y, x0:x1] = False
        xs = np.flatnonzero(clean.any(axis=0))
        if not len(xs):
            output.append(region)
            continue
        x0, x1 = int(xs.min()), int(xs.max()) + 1
        # A wide whitespace gap must detach all remaining text from the rule.
        detached = all(
            start - x1 >= image.width * 0.012 or x0 - end >= image.width * 0.012
            for _, start, end in rules
        )
        if detached and x1 - x0 >= image.width * 0.04 and x1 - x0 < (c - a) * 0.8:
            trimmed = Region((max(a, a + x0 - 2), b, min(c, a + x1 + 2), d))
            output.append(trimmed)
            audit.append({'source_bbox': list(region.bbox), 'bbox': list(trimmed.bbox)})
        else:
            output.append(region)
    return output, audit
