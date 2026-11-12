"""Auditable visual exclusions and bounded decoding for offline OCR."""

from modules.ai.senocr.foreground import foreground_mask
from modules.ai.senocr.layout import Region, _runs


def _wide_picture_core(image, region):
    """Find a compact textured picture surrounded only by flat side padding.

    Keep ambiguous crops: any foreground outside the core (apart from four
    pixels at crop edges) may be text and prevents this shortcut.
    """
    import numpy as np

    a, b, c, d = region.bbox
    w, h = c - a, d - b
    if not (h >= 80 and 1.5 < w / h <= 4 and w <= image.width * 0.65):
        return None
    crop = image.crop(region.bbox)
    gray = np.asarray(crop.convert('L'))
    histogram = np.array([np.bincount(col // 4, minlength=64) for col in gray.T])
    probabilities = histogram / histogram.sum(axis=1, keepdims=True)
    entropy = -(probabilities * np.log2(np.maximum(probabilities, 1e-12))).sum(axis=1)
    columns = np.flatnonzero(entropy > 3)
    if not len(columns):
        return None
    left, right = max(0, int(columns.min()) - 10), min(w, int(columns.max()) + 11)
    if not (80 <= right - left and 0.65 <= (right - left) / h <= 1.5):
        return None
    outside = foreground_mask(crop)[0].copy()
    outside[:, left:right] = False
    outside[:, :4] = False
    outside[:, -4:] = False
    if outside.any():
        return None
    return Region((a + left, b, a + right, d))


def _picture_caption(image, region):
    """Preserve detached text bands around a large picture-shaped ink block.

    Return None when unsure: the caller keeps the original mixed crop rather
    than deleting possible identity text. No recognized text enters this step.
    """
    import numpy as np

    a, b, c, d = region.bbox
    crop = image.crop(region.bbox)
    mask = foreground_mask(crop)[0]
    h, w = mask.shape
    bands = _runs(mask.sum(axis=1) > max(2, w * 0.05))
    luminance = np.asarray(crop.convert('L'))
    histogram = np.array([np.bincount(row // 4, minlength=64) for row in luminance])
    probabilities = histogram / histogram.sum(axis=1, keepdims=True)
    entropy = -(probabilities * np.log2(np.maximum(probabilities, 1e-12))).sum(axis=1)
    texture_bands = []
    for top, bottom in _runs(entropy > 3):
        if texture_bands and top - texture_bands[-1][1] <= max(2, h * 0.01):
            texture_bands[-1] = (texture_bands[-1][0], bottom)
        else:
            texture_bands.append((top, bottom))
    large = [(top, bottom) for top, bottom in texture_bands if bottom - top >= h * 0.55]
    if not large:
        large = [(top, bottom) for top, bottom in bands if bottom - top >= h * 0.55]
    if len(large) != 1:
        text_rows = [
            (top, bottom)
            for top, bottom in bands
            if 6 <= bottom - top <= h * 0.2
            and mask[top:bottom].any(axis=0).sum() >= w * 0.25
            and mask[top:bottom].mean() < 0.65
            and len(_runs(mask[top:bottom].any(axis=0))) >= 3
        ]
        return None if len(text_rows) >= 2 else []
    top, bottom = large[0]
    captions = [
        (start, end)
        for start, end in bands
        if 6 <= end - start <= h * 0.2
        and (end + max(4, h * 0.015) < top or start > bottom + max(4, h * 0.015))
        and mask[start:end].any(axis=0).sum() >= w * 0.25
        and mask[start:end].mean() < 0.65
        and len(_runs(mask[start:end].any(axis=0))) >= 3
    ]
    if not captions:
        return []
    # Retain all ink outside the picture band, including small punctuation.
    output = []
    for y0, y1 in ((0, top), (bottom, h)):
        nearby = [(start, end) for start, end in captions if start >= y0 and end <= y1]
        if not nearby:
            continue
        # Short detached caption lines can be recognized separately: a large
        # name must not cause a smaller title to disappear during generation.
        separate = 2 <= len(nearby) <= 3 and all(
            right[0] - left[1]
            >= max(8, min(left[1] - left[0], right[1] - right[0]) * 0.3)
            for left, right in zip(nearby, nearby[1:], strict=False)
        )
        groups = nearby if separate else [(nearby[0][0], nearby[-1][1])]
        for start, end in groups:
            row0, row1 = max(y0, start - 4), min(y1, end + 4)
            local = mask[row0:row1].copy()
            # A page separator must not expand the caption's horizontal bounds.
            local[:, local.sum(axis=0) > max(8, (row1 - row0) * 0.85)] = False
            ys, xs = np.nonzero(local)
            if len(xs):
                output.append(
                    Region(
                        (
                            max(a, a + int(xs.min()) - 2),
                            max(b + row0, b + row0 + int(ys.min()) - 2),
                            min(c, a + int(xs.max()) + 3),
                            min(b + row1, b + row0 + int(ys.max()) + 3),
                        )
                    )
                )
    above = [end for start, end in captions if end < top]
    below = [start for start, end in captions if start > bottom]
    picture_top = max(above) + 4 if above else 0
    picture_bottom = min(below) - 4 if below else h
    return (output, (a, b + picture_top, c, b + picture_bottom)) if output else None


def filter_nontext(image, regions):
    """Exclude thin rules or isolated continuous-tone picture candidates.

    This is a heuristic, not a face detector. Return reasons and boxes for audit;
    never mutate the source image or infer exclusions from recognized text.
    """
    import numpy as np

    kept, excluded = [], []
    page_width = image.width
    for region in regions:
        core = _wide_picture_core(image, region)
        analysis_region = core or region
        patch = np.asarray(image.crop(analysis_region.bbox).convert('RGB'))
        h, w = patch.shape[:2]
        reason = None
        features = None
        if min(h, w) <= 10 and max(h, w) / min(h, w) >= 15:
            reason = 'thin_rule'
        elif min(h, w) <= page_width * 0.02 and max(h, w) / min(h, w) >= 15:
            # Padding can make a two-pixel separator's crop wider than 10 px.
            # Require virtually all ink to lie on continuous full-length lines;
            # narrow text with broken strokes must remain available to OCR.
            ink = foreground_mask(image.crop(region.bbox))[0]
            line_axis = 0 if h >= w else 1
            continuous = ink.mean(axis=line_axis) >= 0.95
            residual = ink.copy()
            if line_axis == 0:
                residual[:, continuous] = False
            else:
                residual[continuous, :] = False
            if continuous.any() and residual.sum() <= max(2, ink.sum() * 0.01):
                reason = 'continuous_rule_with_padding'
                features = {
                    'continuous_ink_fraction': round(
                        1 - residual.sum() / max(1, ink.sum()), 6
                    )
                }
        elif min(h, w) >= 80 and 0.65 <= w / h <= 1.5 and max(h, w) <= page_width * 0.4:
            gray = patch.mean(axis=2)
            midtones = (gray > 40) & (gray < 210)
            dx = np.abs(gray[:, 1:] - gray[:, :-1])
            dy = np.abs(gray[1:, :] - gray[:-1, :])
            smooth = (dx[:-1, :] < 12) & (dy[:, :-1] < 12)
            smooth_midtones = float((smooth & midtones[:-1, :-1]).mean())
            histogram = np.bincount((gray.astype(int) // 4).ravel(), minlength=64)
            probabilities = histogram[histogram > 0] / histogram.sum()
            entropy = float(-(probabilities * np.log2(probabilities)).sum())
            features = {
                'smooth_midtone_fraction': round(smooth_midtones, 6),
                'gray_entropy_bits': round(entropy, 6),
            }
            if core:
                features['analysis_bbox'] = list(core.bbox)
            # Smooth intermediate tones + varied shades distinguish a photo
            # from antialiased letters or a flat colored panel. Restrict to
            # isolated, compact crops, independently of page length/position.
            # A mixed picture/text crop may still defeat this heuristic.
            if smooth_midtones > 0.08 and entropy >= 4:
                caption = _picture_caption(image, analysis_region)
                if caption is None:
                    kept.append(region)
                    continue
                if caption:
                    retained, picture_box = caption
                    kept.extend(retained)
                    excluded.append(
                        {
                            'bbox': list(picture_box),
                            'source_bbox': list(region.bbox),
                            'retained_text_boxes': [list(r.bbox) for r in retained],
                            'reason': 'picture_with_detached_text_preserved',
                            'features': features,
                        }
                    )
                    continue
                reason = (
                    'picture_with_flat_side_padding'
                    if core
                    else 'smooth_continuous_tone_picture_candidate'
                )
        if reason:
            entry = {'bbox': list(region.bbox), 'reason': reason}
            if features is not None:
                entry['features'] = features
            excluded.append(entry)
        else:
            kept.append(region)
    return kept, excluded


def repeated_suffix(tokens, *, repeats=8, max_period=8):
    """Detect a repeated token suffix; a stopped result is NOT complete OCR."""
    for period in range(1, max_period + 1):
        length = period * repeats
        if len(tokens) >= length:
            tail = tokens[-length:]
            if tail == tail[-period:] * repeats:
                return True
    return False
