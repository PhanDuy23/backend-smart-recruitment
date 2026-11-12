"""Polarity-independent foreground for pages with large dark panels.

Only the segmentation mask changes. Recognition crops retain source colors.
No OCR output, reference text, learned weights or document coordinates are used.
"""


def _extreme(array, size, *, maximum):
    import numpy as np

    radius = size // 2
    for axis in (0, 1):
        padding = [(0, 0), (0, 0)]
        padding[axis] = (radius, radius)
        padded = np.pad(array, padding, mode='edge')
        windows = np.lib.stride_tricks.sliding_window_view(padded, size, axis=axis)
        array = windows.max(axis=-1) if maximum else windows.min(axis=-1)
    return array


def foreground_mask(image):
    """Return a fresh bool mask and audit metadata, with a bright-page fallback.

    Large, uniform dark tiles enable grayscale opening/closing top-hat masks.
    These extract both light strokes on dark panels and dark strokes on paper,
    while suppressing solid background panels and decorative flat rectangles.
    """
    import numpy as np

    gray = np.asarray(image.convert('L'))
    height, width = gray.shape
    if not height or not width:
        raise ValueError('image must not be empty')
    tile = 64
    padded = np.pad(gray, ((0, (-height) % tile), (0, (-width) % tile)), mode='edge')
    tiles = (
        padded.reshape(padded.shape[0] // tile, tile, padded.shape[1] // tile, tile)
        .transpose(0, 2, 1, 3)
        .reshape(-1, tile * tile)
    )
    q25, median, q75 = np.percentile(tiles, [25, 50, 75], axis=1)
    dark_fraction = float(((median < 170) & (q75 - q25 < 16)).mean())
    audit = {
        'mode': 'legacy_bright_page',
        'flat_dark_tile_fraction': round(dark_fraction, 6),
        'source_pixels_modified': False,
    }
    if dark_fraction < 0.05:
        return gray < 170, audit
    size = max(9, min(41, round(min(width, height) * 0.025))) | 1
    opening = _extreme(_extreme(gray, size, maximum=False), size, maximum=True)
    closing = _extreme(_extreme(gray, size, maximum=True), size, maximum=False)
    pixels = gray.astype('int16')
    background = np.repeat(
        np.repeat(
            median.reshape(padded.shape[0] // tile, padded.shape[1] // tile),
            tile,
            axis=0,
        ),
        tile,
        axis=1,
    )[:height, :width]
    # Opposite-polarity top-hats can fill gaps between letters/lines. Require
    # strokes to differ from the local background as well, not just morphology.
    mask = ((closing.astype('int16') - pixels > 30) & (background - pixels > 30)) | (
        (pixels - opening.astype('int16') > 30) & (pixels - background > 30)
    )

    def long_run(values, threshold):
        changes = np.flatnonzero(np.diff(np.r_[False, values, False]))
        return bool(len(changes) and (changes[1::2] - changes[::2]).max() > threshold)

    edge_rules = []
    for y in (0, height - 1):
        if long_run(mask[y], width * 0.25):
            mask[y] = False
            edge_rules.append({'axis': 'row', 'index': y})
    for x in (0, width - 1):
        if long_run(mask[:, x], height * 0.25):
            mask[:, x] = False
            edge_rules.append({'axis': 'column', 'index': x})
    audit.update(
        mode='dual_polarity_top_hat',
        window=size,
        minimum_contrast=30,
        edge_rules_removed=edge_rules,
    )
    return mask, audit
