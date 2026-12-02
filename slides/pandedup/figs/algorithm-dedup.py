"""Draw the schematic for the forward-reference deduplication pass."""

from contextlib import contextmanager
from itertools import pairwise
from pathlib import Path
from random import Random

DNA = "ACGT"
# This seed gives a short example with shifted anchors.
REFERENCE = "".join(Random(1064).choices(DNA, k=120))
MINIMIZER_K = 4
K = 15
OVERLAP = K - 1
WINDOW = 25
LEFT = 255
BASE_WIDTH = 9.6


def mutate(sequence, substitutions):
    bases = list(sequence)
    for pos, base in substitutions.items():
        assert bases[pos] != base
        bases[pos] = base
    return "".join(bases)


QUERY_A = mutate(REFERENCE, {53: "A", 73: "T"})
mutation_rng = Random(2026)
mutation_pos = mutation_rng.randrange(40, 100)
mutation_base = mutation_rng.choice(DNA.replace(REFERENCE[mutation_pos], ""))
QUERY_B = mutate(REFERENCE, {mutation_pos: mutation_base})


def minimizers(sequence):
    kmers = [
        sequence[i : i + MINIMIZER_K] for i in range(len(sequence) - MINIMIZER_K + 1)
    ]
    # min returns the leftmost minimum when keys tie.
    return list(
        dict.fromkeys(
            min(range(i, i + WINDOW), key=kmers.__getitem__)
            for i in range(len(kmers) - WINDOW + 1)
        )
    )


def phrases(sequence, anchors):
    if not anchors:
        return [(0, len(sequence))]
    intervals = [(p, min(q + OVERLAP, len(sequence))) for p, q in pairwise(anchors)]
    if anchors[0] > 0:
        intervals.insert(0, (0, min(anchors[0] + OVERLAP, len(sequence))))
    if anchors[-1] + OVERLAP < len(sequence):
        intervals.append((anchors[-1], len(sequence)))
    return intervals


ref_anchors, query_a_anchors = map(minimizers, (REFERENCE, QUERY_A))
ref_phrases = phrases(REFERENCE, ref_anchors)
query_a_phrases = phrases(QUERY_A, query_a_anchors)
reference_keys = {REFERENCE[p:q] for p, q in ref_phrases}
assert query_a_anchors != ref_anchors
assert QUERY_A[slice(*query_a_phrases[0])] == REFERENCE[slice(*ref_phrases[0])]


def x(pos):
    return LEFT + BASE_WIDTH * pos


svg = [
    """<svg xmlns="http://www.w3.org/2000/svg" width="1450" height="533" viewBox="0 0 1450 533"
     role="img" aria-labelledby="ad-title ad-desc">
  <title id="ad-title">Deduplicating overlapping minimizer phrases</title>
  <desc id="ad-desc">An example of the optional forward-reference pass. Lexicographic four-base minimizers
  anchor phrases with 14-base overlaps. Underlines show phrase spans.
  Assembly 2 has a seeded random substitution. Assembly 3 shares its first phrase with the
  reference. Two substitutions change its anchors and phrases, with non-emitted bases dimmed.
  Dashed underlines mark greedily matched phrases. Separate threads process Assemblies 2
  and 3. The hash set schematic shows one colored dot per stored phrase hash and a lock
  for each illustrated shard. Dot colors identify the assembly that supplied the phrase.</desc>
  <style>
    .ad-text { font: 25px Arial, Helvetica, sans-serif; fill: #182738; }
    .ad-small { font-size: 22px; fill: #475569; }
    .ad-label { font-size: 30px; font-weight: 600; }
    .ad-dna { font: 16px "DejaVu Sans Mono", monospace; }
    .ad-mut { fill: #ff2424; font-weight: 700; }
    .ad-dimmed { opacity: .28; }
  </style>
  <g class="ad-text">"""
]


def label(text, x, y):
    return f'    <text x="{x}" y="{y}" class="ad-small">{text}</text>'


@contextmanager
def reveal(step):
    if step is not None:
        svg.append(f'    <g class="fragment" data-fragment-index="{step}">')
    yield
    if step is not None:
        svg.append("    </g>")


def track(title, y, sequence, anchors, intervals, kinds, *, dimmed=(), accent=None, stage_reference=False):
    if title:
        title_color = f' fill="{accent}"' if accent else ""
        svg.append(
            f'    <text class="ad-label" x="28" y="{y}"{title_color}>{title}</text>'
        )
    with reveal(0 if stage_reference else None):
        for pos in anchors:
            center = x(pos + 0.5)
            color = "#ffc107" if pos in ref_anchors else "#ff2424"
            svg.append(
                f'    <path fill="{color}" d="M{center-4.5:.1f} {y-30}h9l-4.5 8z"'
                f' aria-label="Anchor at {pos}: {sequence[pos:pos+MINIMIZER_K]}"/>'
            )
            svg.append(
                f'    <rect x="{x(pos):.1f}" y="{y-16}" width="{x(MINIMIZER_K)-LEFT:.1f}"'
                ' height="20" rx="2" fill="#ffc107" fill-opacity=".25"/>'
            )

    coords = " ".join(f"{x(pos):.1f}" for pos in range(len(sequence)))
    letters = "".join(
        (
            f'<tspan class="ad-mut">{base}</tspan>'
            if base != REFERENCE[pos]
            else f'<tspan class="ad-dimmed">{base}</tspan>' if pos in dimmed else base
        )
        for pos, base in enumerate(sequence)
    )
    for pos, base in enumerate(sequence):
        if base != REFERENCE[pos]:
            svg.append(
                f'    <rect x="{x(pos):.1f}" y="{y-16}" width="{BASE_WIDTH}"'
                f' height="20" fill="{accent or "#a34b10"}" fill-opacity=".25"/>'
            )
    svg.append(f'    <text x="{coords}" y="{y}" class="ad-dna">{letters}</text>')

    with reveal(1 if stage_reference else None):
        lane_ends = []
        for (left, right), kind in zip(intervals, kinds, strict=True):
            lane = next(
                (i for i, end in enumerate(lane_ends) if end <= left), len(lane_ends)
            )
            if lane == len(lane_ends):
                lane_ends.append(right)
            else:
                lane_ends[lane] = right
            stroke, dash = {
                "hash": ("#64748b", ""),
                "reused": ("#64748b", ' opacity=".28"'),
                "skipped": ("#64748b", ' opacity=".28" stroke-dasharray="6 5"'),
                "new": (accent or "#d6a20c", ""),
            }[kind]
            svg.append(
                f'    <path d="M{x(left):.1f} {y+15+11*lane}H{x(right):.1f}"'
                f' stroke="{stroke}" stroke-width="3" stroke-linecap="round"{dash}/>'
            )

with reveal(0):
    svg.append(
        f'    <text x="{x(ref_anchors[0]+0.5)+8:.1f}" y="56" font-size="18" text-anchor="middle">'
        f"(k'={MINIMIZER_K}, w={WINDOW})-minimizers</text>"
    )

track("Reference", 93, REFERENCE, ref_anchors, ref_phrases,
      ["hash"] * len(ref_phrases), stage_reference=True)
with reveal(1):
    svg.append('    <text x="707" y="35">Parse for k=15</text>')
    next_anchor = ref_anchors[3]
    svg.append(label("phrase", 177, 135))
    svg.append(
        '    <path d="M244 128l9-17" fill="none" stroke="#64748b" stroke-width="1.5"/>'
    )
    svg.append(
        f'    <path d="M{x(next_anchor):.1f} 128v4h{OVERLAP*BASE_WIDTH:.1f}v-4"'
        ' fill="none" stroke="#64748b" stroke-width="1.5"/>'
    )
    overlap_center = x(next_anchor + OVERLAP / 2)
    svg.append(
        f'    <text x="{overlap_center:.1f}" y="150" text-anchor="middle"'
        f' font-size="17" fill="#475569">k-1=14 overlap</text>'
    )

stored_hashes = dict.fromkeys((REFERENCE[p:q] for p, q in ref_phrases), ("#64748b", None))


def assembly_track(title, y, sequence, anchors, intervals, *, accent, step):
    kinds = []
    previous_matched = False
    for p, q in intervals:
        matched = sequence[p:q] in reference_keys
        if matched:
            kinds.append("skipped" if previous_matched else "reused")
        else:
            kinds.append("new")
            stored_hashes.setdefault(sequence[p:q], (accent, step))
        previous_matched = matched
    emitted = {
        pos
        for (p, q), kind in zip(intervals, kinds, strict=True)
        if kind == "new"
        for pos in range(p, q)
    }
    track(
        title,
        y,
        sequence,
        anchors,
        intervals,
        kinds,
        dimmed=set(range(len(sequence))) - emitted,
        accent=accent,
    )


query_b_anchors = minimizers(QUERY_B)
with reveal(3):
    assembly_track(
        "Assembly 2",
        226,
        QUERY_B,
        query_b_anchors,
        phrases(QUERY_B, query_b_anchors),
        accent="#a67508",
        step=3,
    )
    svg.append(label("Thread 1", 28, 256))
    svg.append(
        f'    <text x="{x(len(QUERY_B)):.1f}" y="284" text-anchor="end"'
        ' font-size="18" fill="#475569">Greedily matched</text>'
    )

with reveal(4):
    assembly_track(
        "Assembly 3", 358, QUERY_A, query_a_anchors, query_a_phrases, accent="#7748ae", step=4
    )
    svg.append(label("Thread 2", 28, 388))

with reveal(2):
    svg.append('    <g transform="translate(0 48)" aria-label="Shared hash set with one lock per shard">')
    svg.append(label("Sharded set of", 28, 432))
    svg.append(label("phrase hashes", 28, 459))
    dot_colors = list(stored_hashes.values())
    # Distribute the example entries across four schematic shards, without assigning shard IDs.
    for shard, x_pos in enumerate((LEFT, 448, 641, 834)):
        svg.append(
            f'      <g transform="translate({x_pos} 0)" aria-label="Illustrated shard with its own lock">'
        )
        svg.append(
            '        <rect y="420" width="176" height="35" rx="5" fill="#e7edf2" stroke="#94a3b8"/>'
        )
        for slot, (color, step) in enumerate(dot_colors[shard::4]):
            with reveal(step):
                svg.append(f'        <circle cx="{18+18*slot}" cy="438" r="6" fill="{color}"/>')
        svg.append(
            '        <path d="M146 435v-4a6 6 0 0 1 12 0v4M152 440v5" fill="none" stroke="#475569" stroke-width="2"/>'
        )
        svg.append(
            '        <rect x="143" y="435" width="18" height="14" rx="2" fill="none" stroke="#475569" stroke-width="2"/>'
        )
        svg.append("      </g>")
    svg.append("    </g>")

svg.extend(["  </g>", "</svg>", ""])

output = Path(globals().get("__file__") or "algorithm-dedup.py").with_suffix(".svg")
output.write_text("\n".join(svg), encoding="utf-8")
