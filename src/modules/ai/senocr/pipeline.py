"""Region preparation shared by OCR benchmarks and CV extraction."""

from modules.ai.senocr.fields import (
    refine_fields,
    remove_color_icons,
    trim_heading_rules,
)
from modules.ai.senocr.foreground import foreground_mask
from modules.ai.senocr.layout import detect_regions, split_tall_regions
from modules.ai.senocr.ordering import order_columns
from modules.ai.senocr.safety import filter_nontext


def prepare_regions(image):
    """Return recognition image, ordered crops and auditable preprocessing.

    No inference or reference text is used. A picture exposed by splitting a
    tall region must pass the same safety check as an original picture crop.
    """
    clean, icons = remove_color_icons(image)
    mask, mode = foreground_mask(clean)
    regions = refine_fields(
        clean,
        detect_regions(
            clean,
            foreground=mask,
            allow_sparse_gutters=mode['mode'] == 'dual_polarity_top_hat',
        ),
        foreground=mask,
    )
    tall = None
    if mode['mode'] == 'dual_polarity_top_hat':
        regions, tall = split_tall_regions(clean, regions, foreground=mask)
    regions, excluded = filter_nontext(clean, regions)
    regions, heading_rules = trim_heading_rules(clean, regions)
    regions, order = order_columns(clean, regions, foreground=mask)
    return (
        clean,
        regions,
        {
            'foreground_audit': mode,
            'tall_split_audit': tall,
            'order_audit': order,
            'excluded_regions': excluded,
            'removed_icon_boxes': icons,
            'heading_rule_audit': heading_rules,
        },
    )
