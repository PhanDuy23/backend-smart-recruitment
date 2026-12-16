# ruff: noqa: T201
"""Compare session scoring report to ground truth TSV (one-off eval)."""

from __future__ import annotations

import re
import sys
import unicodedata
from pathlib import Path

PROJECT_ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(PROJECT_ROOT / 'src'))

from modules.scoring.evaluation.ranking_metrics import (  # noqa: E402
    kendall_tau,
    mean_reciprocal_rank,
    ndcg_at_k,
    spearman_rank_correlation,
)


def norm_name(s: str) -> str:
    s = s.strip().lower()
    s = unicodedata.normalize('NFD', s)
    s = ''.join(c for c in s if unicodedata.category(c) != 'Mn')
    s = re.sub(r'\s+', ' ', s)
    return s


def _out(lines: list[str], msg: str) -> None:
    lines.append(msg)
    print(msg.encode('ascii', 'replace').decode('ascii'))


def main() -> int:
    log: list[str] = []
    gt_path = PROJECT_ROOT / 'docs' / 'socring' / 'reports' / 'ground truth.md'
    session_path = (
        PROJECT_ROOT
        / 'docs'
        / 'socring'
        / 'reports'
        / 'session-78d2000a-d94e-44f3-a097-840dca6986b3.md'
    )
    rows_gt: list[dict] = []
    for line in gt_path.read_text(encoding='utf-8').strip().splitlines()[1:]:
        parts = line.split('\t')
        if len(parts) < 6:
            continue
        fname = parts[1]
        cv_token = fname.replace('.pdf', '').replace('.PDF', '')
        rows_gt.append({
            'stt': int(parts[0]),
            'filename': fname,
            'cv_token': cv_token,
            'candidate': parts[2],
            'pct': int(parts[4]),
            'rel': int(parts[5]),
        })

    text = session_path.read_text(encoding='utf-8')
    sys_by_name: dict[str, dict] = {}
    for line in text.splitlines():
        if not line.startswith('|') or '---' in line or '| # |' in line:
            continue
        parts = [p.strip() for p in line.split('|')[1:-1]]
        if len(parts) != 8 or not parts[0].isdigit():
            continue
        score_s = parts[3]
        sys_by_name[norm_name(parts[1])] = {
            'rank': int(parts[0]),
            'score': float(score_s) if score_s != '—' else None,
            'proc': parts[7],
            'display': parts[1],
        }

    matched: list[dict] = []
    unmatched: list[dict] = []
    for g in rows_gt:
        sys = sys_by_name.get(norm_name(g['candidate']))
        if not sys:
            # Failed extracts often keep synthetic title CV_NN_pct_...
            prefix = '_'.join(g['cv_token'].split('_')[:3])  # CV_10_80pct
            for key, row in sys_by_name.items():
                if key.startswith(norm_name(prefix)):
                    sys = row
                    break
        if not sys:
            unmatched.append(g)
            continue
        matched.append({**g, **sys})

    _out(log, f'GT {len(rows_gt)} matched {len(matched)} unmatched {len(unmatched)}')
    for row in unmatched:
        _out(log, f"  unmatched stt {row['stt']} {row['cv_token']}")

    sys_scores = [m['score'] if m['score'] is not None else -1.0 for m in matched]
    expert_pct = [m['pct'] for m in matched]
    expert_rel = [float(m['rel']) for m in matched]

    by_sys = sorted(matched, key=lambda x: (-(x['score'] or -1), x['stt']))
    rel_order = [m['rel'] for m in by_sys]

    sp_pct = spearman_rank_correlation(sys_scores, expert_pct)
    sp_rel = spearman_rank_correlation(sys_scores, expert_rel)
    tau_pct = kendall_tau(sys_scores, expert_pct)
    _out(log, '')
    _out(log, f'Spearman(final_score, gt_pct): {round(sp_pct, 4) if sp_pct else None}')
    _out(log, f'Spearman(final_score, relevance): {round(sp_rel, 4) if sp_rel else None}')
    _out(log, f'Kendall(final_score, gt_pct): {round(tau_pct, 4) if tau_pct else None}')
    _out(
        log,
        'NDCG@5/10/20: '
        f'{round(ndcg_at_k(rel_order, expert_rel, 5), 4)} '
        f'{round(ndcg_at_k(rel_order, expert_rel, 10), 4)} '
        f'{round(ndcg_at_k(rel_order, expert_rel, 20), 4)}',
    )
    _out(
        log,
        f'MRR (first rel>=2): {round(mean_reciprocal_rank(rel_order, positive_threshold=2.0), 4)}',
    )

    scored = [m for m in matched if m['score'] is not None]
    if len(scored) >= 2:
        ss = [m['score'] for m in scored]
        ep = [m['pct'] for m in scored]
        _out(
            log,
            f'Scored-only N= {len(scored)} Spearman: '
            f'{round(spearman_rank_correlation(ss, ep) or 0, 4)}',
        )

    _out(log, '')
    _out(log, '--- Top-10 expert (pct) vs system rank ---')
    for g in sorted(matched, key=lambda x: -x['pct'])[:10]:
        _out(
            log,
            f"GT#{g['stt']:2d} pct={g['pct']:3d} | sys #{g['rank']:2} "
            f"score={g['score']} | {g['candidate']}",
        )

    _out(log, '')
    _out(log, '--- Top-10 system ---')
    for g in sorted(scored, key=lambda x: -x['score'])[:10]:
        _out(
            log,
            f"sys #{g['rank']:2} score={g['score']:5.2f} | GT#{g['stt']:2d} "
            f"pct={g['pct']:3d} | {g['candidate']}",
        )

    _out(log, '')
    _out(log, '--- Expert top-15 (stt) but system rank > 12 ---')
    for g in sorted(matched, key=lambda x: x['stt'])[:15]:
        if g['rank'] > 12:
            _out(log, f"GT #{g['stt']} {g['candidate']}: sys rank {g['rank']} score {g['score']}")

    _out(log, '')
    _out(log, '--- System top-12 but expert stt > 15 ---')
    for g in scored:
        if g['rank'] <= 12 and g['stt'] > 15:
            _out(log, f"sys #{g['rank']} GT #{g['stt']} pct={g['pct']} {g['candidate']}")

    failed = [m for m in matched if m['score'] is None]
    _out(log, '')
    _out(log, f'Failed extract (GT): {len(failed)}')
    for f in failed:
        _out(log, f"  GT#{f['stt']} pct={f['pct']} {f['candidate']}")

    out = PROJECT_ROOT / 'docs' / 'socring' / 'reports' / 'eval-78d2000a-vs-ground-truth.txt'
    out.write_text('\n'.join(log), encoding='utf-8')
    return 0


if __name__ == '__main__':
    raise SystemExit(main())