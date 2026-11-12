"""Geometry-only reading order: page header, then complete body columns.

Never consult OCR text or reference labels. Keep uncertain layouts in their
existing order rather than imposing a column split through a content block.
"""

from modules.ai.senocr.foreground import foreground_mask
from modules.ai.senocr.layout import Region, _runs


def _split_header(image, regions, foreground=None):
    width, height = image.size
    output, splits = [], []
    mask = foreground_mask(image)[0] if foreground is None else foreground
    if mask.shape != (image.height, image.width):
        raise ValueError('foreground shape must match image')
    for region in regions:
        a, b, c, d = region.bbox
        if b > height * 0.08 or d - b < height * 0.12:
            output.append(region)
            continue
        local = mask[b:d, a:c]
        rules = [
            (top, bottom)
            for top, bottom in _runs(local.mean(axis=1) > 0.8)
            if bottom - top <= 6
            and height * 0.045 < b + top < height * 0.22
            and local[:top].sum() > width * 0.1
            and local[bottom:].sum() > width * 0.1
        ]
        if not rules:
            output.append(region)
            continue
        top, bottom = rules[0]
        parts = [Region((a, b, c, b + top)), Region((a, b + bottom, c, d))]
        output.extend(parts)
        splits.append(
            {'source_bbox': list(region.bbox), 'parts': [p.bbox for p in parts]}
        )
    return output, splits


def _top_to_bottom(regions, tolerance):
    pending = sorted(regions, key=lambda r: (r.bbox[1], r.bbox[0]))
    output = []
    while pending:
        top = pending[0].bbox[1]
        row = [r for r in pending if r.bbox[1] <= top + tolerance]
        pending = [r for r in pending if r.bbox[1] > top + tolerance]
        output.extend(sorted(row, key=lambda r: r.bbox[0]))
    return output


def _header_size(image, region):
    """Rank leading name/title blocks by foreground line height, not crop fill.

    Re-evaluating local contrast prevents a solid section banner from winning
    just because its rectangle is taller than the candidate's name glyphs.
    """
    local = foreground_mask(image.crop(region.bbox))[0]
    # Leading badges/portrait fragments must not define text size. This mask
    # is used only to rank headers, never to crop or erase recognition pixels.
    local[:, : round(local.shape[1] * 0.2)] = False
    bands = _runs(local.sum(axis=1) > max(2, local.shape[1] * 0.12))
    return min(max((b - a for a, b in bands), default=0), image.height * 0.06)


def order_columns(image, regions, *, foreground=None):
    """Return ordered regions and an audit of header split/body gutter.

    At most two main body columns are handled. A horizontal rule can separate
    a name/title header from body text within the same crop. A body gutter must
    intersect no crop and have substantial content on both sides.
    """
    width, height = image.size
    parts, splits = _split_header(image, regions, foreground)
    leading = [
        r for r in parts if r.bbox[1] < height * 0.08 and r.bbox[3] < height * 0.18
    ]
    body = [r for r in parts if r not in leading]
    edges = sorted({v for r in body for v in (r.bbox[0], r.bbox[2])})
    candidates = []
    intervals = list(zip(edges, edges[1:], strict=False)) + [(x, x) for x in edges]
    for start, end in intervals:
        cut = (start + end) / 2
        if not width * 0.2 < cut < width * 0.7:
            continue
        if any(r.bbox[0] < cut < r.bbox[2] for r in body):
            continue
        left = [r for r in body if r.bbox[2] <= cut]
        right = [r for r in body if r.bbox[0] >= cut]
        support = min(
            sum(r.bbox[3] - r.bbox[1] for r in group) for group in (left, right)
        )
        if support >= height * 0.2:
            candidates.append((support, end - start, cut))
    audit = {
        'header_splits': splits,
        'body_gutter_x': None,
        'header_anchor': None,
        'header_regions': [],
        'leading_regions_kept_in_body': [],
        'fallback': None,
    }
    tolerance = max(3, height * 0.004)
    if not candidates:
        audit['fallback'] = 'no_clear_two_column_gutter; preserve_input_order'
        return parts, audit
    _, _, cut = max(candidates, key=lambda c: (c[0], c[1]))
    audit['body_gutter_x'] = cut
    # A name may sit below a portrait rather than in the first 8% of the page.
    # Inspect the first text block of each column as an additional candidate.
    for column in (
        [r for r in parts if r.bbox[2] <= cut],
        [r for r in parts if r.bbox[0] >= cut],
    ):
        if column:
            first = min(column, key=lambda r: (r.bbox[1], r.bbox[0]))
            if (
                first not in leading
                and first.bbox[1] < height * 0.35
                and first.bbox[3] - first.bbox[1] <= height * 0.18
            ):
                leading.append(first)
    body = [r for r in parts if r not in leading]
    sizes = {r: _header_size(image, r) for r in leading}
    anchor = (
        max(leading, key=lambda r: (sizes[r], r.bbox[2] - r.bbox[0]))
        if leading
        else None
    )
    headers = [anchor] if anchor else []
    if anchor:
        audit['header_anchor'] = list(anchor.bbox)
        for region in leading:
            if region == anchor:
                continue
            a, b, c, d = region.bbox
            overlaps_anchor = b < anchor.bbox[3] and d > anchor.bbox[1]
            if not overlaps_anchor:
                continue
            if a < cut < c:
                headers.append(region)
                continue
            # A column already containing body text within the anchor band
            # keeps its early section/company/date blocks in the body. A
            # detached contact panel with body beginning below it may join header.
            continues_body = any(
                (r.bbox[2] <= cut if c <= cut else r.bbox[0] >= cut)
                and r.bbox[1] < anchor.bbox[3] + tolerance
                and r.bbox[3] > anchor.bbox[1]
                for r in body
            )
            column_leading = [
                r
                for r in leading
                if r != anchor and (r.bbox[2] <= cut if c <= cut else r.bbox[0] >= cut)
            ]
            column_body = [
                r for r in body if (r.bbox[2] <= cut if c <= cut else r.bbox[0] >= cut)
            ]
            if column_leading and column_body:
                last_leading = max(r.bbox[3] for r in column_leading)
                line_height = max(sizes[r] for r in column_leading)
                first_body = min(r.bbox[1] for r in column_body)
                continues_body |= first_body <= last_leading + line_height * 1.5
            if not continues_body:
                headers.append(region)
    body = [r for r in parts if r not in headers]
    left = [r for r in body if r.bbox[2] <= cut]
    right = [r for r in body if r.bbox[0] >= cut]
    if len(left) + len(right) != len(body):
        audit['fallback'] = 'ambiguous_spanning_body; preserve_input_order'
        return parts, audit
    audit['header_regions'] = [list(r.bbox) for r in headers]
    audit['leading_regions_kept_in_body'] = [
        list(r.bbox) for r in leading if r not in headers
    ]
    return (
        (
            [anchor] + _top_to_bottom([r for r in headers if r != anchor], tolerance)
            if anchor
            else []
        )
        + _top_to_bottom(left, tolerance)
        + _top_to_bottom(right, tolerance),
        audit,
    )
