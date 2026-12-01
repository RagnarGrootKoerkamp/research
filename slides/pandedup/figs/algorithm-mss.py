"""Regenerate the MSS slide figure with Python's standard library."""
from heapq import merge
from itertools import groupby
from pathlib import Path

K = 4
DNA = 'ACGT'
tigs = (
    'CTTCG', 'TCGGGC', 'CATGATT', 'CAGTCACC',
    'ACCAATTCC', 'TGCATACACA', 'TCTGTTTT', 'GCGTTAA',
)


def rounds(tigs):
    max_overlap = K - 1
    left = sorted(range(len(tigs)), key=lambda i: tigs[i][-max_overlap:])
    right = sorted(range(len(tigs)), key=lambda i: tigs[i][:max_overlap])
    used_tail, used_head = set(), set()
    for overlap in range(max_overlap, -1, -1):
        prefix = {i: tigs[i][:overlap] for i in right}
        suffix = {i: tigs[i][-overlap:] if overlap else '' for i in left}
        if overlap != max_overlap:
            # Removing the first base preserves order within each bucket.
            buckets = [[i for i in left if tigs[i][-overlap-1] == base] for base in DNA]
            left = list(merge(*buckets, key=suffix.__getitem__))
        assert [suffix[i] for i in left] == sorted(suffix.values())
        assert [prefix[i] for i in right] == sorted(prefix.values())
        tails = [i for i in left if i not in used_tail]
        heads = [i for i in right if i not in used_head]
        previously_used_heads = used_head.copy()
        links = []
        for tail in tails:
            for head in heads:
                if head not in used_head and suffix[tail] == prefix[head]:
                    links.append((tail, head))
                    used_head.add(head)
                    break
        yield overlap, left, right, used_tail.copy(), previously_used_heads, links
        used_tail.update(tail for tail, head in links)


def find_cycles(trace, count):
    edges = {tail: (head, overlap) for overlap, *_, links in trace for tail, head in links}
    visited = set()
    cycles = []
    for start in range(count):
        if start in visited:
            continue
        i = start
        cycle = []
        while i not in visited:
            visited.add(i)
            b, overlap = edges[i]
            cycle.append((i, b, overlap))
            i = b
        assert i == start
        cycles.append(cycle)
    return cycles


trace = list(rounds(tigs))
cycles = find_cycles(trace, len(tigs))

stage_start = 246
stage_spacing = 354
base_colors = {
    'A': '#2c6db1',
    'C': '#07816d',
    'G': '#8e4a9d',
    'T': '#b54d2b',
}


def row_y(rank):
    return 168 + 45 * rank


colors = [
    '#2366ab', '#ab481c', '#128062', '#7b42a6', '#c03972',
    '#8a6512', '#007c91', '#b32f37',
]


def tag(name, content=None, **attrs):
    fields = ' '.join(f'{k.replace("_", "-")}="{v}"' for k, v in attrs.items())
    opening = f'<{name} {fields}' if fields else f'<{name}'
    return f'{opening}/>' if content is None else f'{opening}>{content}</{name}>'


def svg_text(text, x, y, style):
    return tag('text', text, x=x, y=y, **{'class': style})


def badge(i, x, y):
    return [
        tag('rect', x=x-17, y=y-13, width=34, height=26, rx=5, fill=colors[i], **{'class': 'as-box'}),
        svg_text(str(i+1), x, y+7, 'as-badge'),
    ]


lines = [
    '<svg xmlns="http://www.w3.org/2000/svg" width="1560" height="631" viewBox="0 50 1560 631"',
    '     role="img" aria-labelledby="as-title as-desc">',
    '  <title id="as-title">LF-based matching at overlaps of three through zero bases</title>',
    '  <desc id="as-desc">Eight color-coded simplitigs of length five through ten are indexed in',
    '  their forward orientation at k equals four. At each shorter overlap, the suffix keys',
    '  lose their first base. Shading marks the already-sorted suffix ranges sharing',
    '  that base. Merge the ranges to get the next suffix order. Neutral shading',
    '  marks input prefixes and base-colored shading marks input suffixes.',
    '  Prefix keys lose their last base and keep their order. Crossed-out keys were',
    '  used at a longer overlap. Each cycle shows its original contigs with the',
    '  overlapping prefixes and suffixes highlighted. Dashed outlines mark the cut.',
    '  Cycle 1 goes from 1 to 2 to 8 and back to 1. Cutting 8 to 1 gives CTTCGgGCGTtaa.',
    '  Cycle 2 goes from 6 to 4 to 5 to 3 to 7 and back to 6. Cutting 7 to 6 gives',
    '  TGCATACaCAGTCACCAATtcCATGatTCTGTttt. The first cut has zero overlap and the',
    '  second has one base of overlap.',
    '  Lowercase marks excluded 4-mer starts.</desc>',
    '  <style>',
    '    .as-figure { font-family: Arial, Helvetica, sans-serif; fill: #182738; text-anchor: middle; }',
    '    .as-heading { font-size: 32px; font-weight: 600; }',
    '    .as-label { font-size: 23px; font-weight: 600; fill: #475569; }',
    '    .as-note { font-size: 18px; fill: #475569; }',
    '    .as-dna { font: 25px "DejaVu Sans Mono", monospace; }',
    '    .as-cycle-dna { font: 18px "DejaVu Sans Mono", monospace; }',
    '    .as-box { fill-opacity: .40; }',
    '    .as-badge { font-size: 19px; font-weight: 700; }',
    '    .as-used { opacity: .38; }',
    '    .as-used .as-dna { text-decoration: line-through; }',
    '    .as-match { fill: #fff0c1; }',
    '    .as-link { fill: none; stroke: #ffc107; stroke-width: 3; stroke-linecap: round; }',
    '    .as-cut { stroke-dasharray: 5 5; }',
    '    .as-cut-end { fill: #fff8e3; stroke: #ffc107; stroke-dasharray: 3 2; }',
    '    .as-overlap { font-size: 20px; fill: #475569; }',
    '    .as-masked { fill: #475569; }',
    '  </style>',
    '  <g class="as-figure">',
    '    <g aria-label="Input simplitigs">',
    '      ' + svg_text(f'k={K} simplitigs', 117, 102, 'as-heading'),
]

for i, tig in enumerate(tigs):
    y = row_y(i)
    base_width = 15
    end_width = (K - 1) * base_width
    sequence_x = 65
    suffix_x = sequence_x + (len(tig) - (K - 1)) * base_width
    lines.extend('      ' + s for s in badge(i, 36, y))
    lines.append('      ' + tag('rect', x=sequence_x, y=y-15, width=end_width, height=30,
                                 rx=2, fill='#dce5eb'))
    lines.append('      ' + tag('rect', x=suffix_x, y=y-15, width=end_width, height=30,
                                 rx=2, fill=base_colors[tig[-(K - 1)]], fill_opacity='.25'))
    lines.append(f'      <text x="66" y="{y+8}" style="text-anchor:start" class="as-dna">{tig}</text>')

lines += [
    '    </g>',
    '    <path d="M230 82V485" fill="none" stroke="#dce5eb" stroke-width="2"/>',
]
for i, (overlap, left, right, used_tail, used_head, links) in enumerate(trace):
    x = stage_start + i * stage_spacing
    lines.append(f'    <g transform="translate({x} 0)" aria-label="Overlap {overlap}">')
    lines.append('      ' + svg_text(f'Overlap {overlap}', 106, 102, 'as-heading'))
    lines.append('      ' + svg_text('Suffixes', 55, 132, 'as-label'))
    lines.append('      ' + svg_text('Prefixes', 157, 132, 'as-label'))
    if i > 0:
        lines.append('      ' + svg_text('same order', 157, 151, 'as-note'))
    if overlap:
        lines.append('      ' + svg_text('Merge-sort', 279, 106, 'as-note'))
        lines.append('      ' + svg_text('shaded ranges', 279, 127, 'as-note'))
        lines.append('      <g aria-label="Sorted suffix ranges by first base">')
        rank = 0
        for base, group in groupby(left, key=lambda tig: tigs[tig][-overlap]):
            count = len(list(group))
            top = row_y(rank) - 18
            height = row_y(rank + count - 1) + 18 - top
            lines.append('        ' + tag('rect', x=-7, y=top, width=89, height=height, rx=4,
                                         fill=base_colors[base], fill_opacity='.12', aria_label=base))
            rank += count
        lines.append('      </g>')
    lines.append('      <g aria-label="Links from free suffixes to equal free prefixes" class="as-link">')
    for tail, head in links:
        y0, y1 = (row_y(left.index(tail)), row_y(right.index(head)))
        lines.append(f'        <path d="M84 {y0} C101 {y0} 111 {y1} 128 {y1}"/>')
    lines.append('      </g>')
    for side, order, used, selected, name in (
        ('tail', left, used_tail, {t for t,h in links}, 'Sorted suffix keys'),
        ('head', right, used_head, {h for t,h in links}, 'Sorted prefix keys'),
    ):
        is_tail = side == 'tail'
        badge_x = 14 if is_tail else 198
        key_x = 55 if is_tail else 157
        lines.append(f'      <g aria-label="{name}">')
        for rank, j in enumerate(order):
            y = row_y(rank)
            value = (tigs[j][-overlap:] if is_tail else tigs[j][:overlap]) if overlap else 'ε'
            attrs = ' class="as-used"' if j in used else ''
            lines.append(f'        <g{attrs}>')
            lines.extend('          ' + s for s in badge(j, badge_x, y))
            if j in selected:
                lines.append('          ' + tag('rect', x=key_x-26, y=y-13, width=52, height=26, rx=5, **{'class': 'as-match'}))
            lines.append('          ' + svg_text(value, key_x, y+8, 'as-dna'))
            lines.append('        </g>')
        lines.append('      </g>')
    lines.append('    </g>')

lines.append('    <path d="M20 503H1540" fill="none" stroke="#dce5eb" stroke-width="2"/>')
for number, cycle in enumerate(cycles, 1):
    # Open at a smallest overlap. Break ties by choosing the larger tail label.
    cut = min(range(len(cycle)), key=lambda i: (cycle[i][2], -cycle[i][0]))
    cycle = cycle[cut + 1:] + cycle[:cut + 1]
    start = 780*(number-1)
    lines.append(f'    <g transform="translate({start} 24)" aria-label="Cycle {number} and its masked output">')
    lines.append('      ' + svg_text(f'Cycle {number}', 93, 545, 'as-label'))
    first = 190
    spacing = 108
    y = 537
    for i, (source, _, overlap) in enumerate(cycle):
        x = first + i*spacing
        lines.extend('      ' + s for s in badge(source, x, y))
        is_cut = i == len(cycle) - 1
        cls = 'as-link as-cut' if is_cut else 'as-link'
        lines.append(f'      <path class="{cls}" d="M{x+23} {y}h{spacing-46}m-7-5 7 5-7 5"/>')
        label = f'{overlap} · cut' if is_cut else str(overlap)
        lines.append('      ' + svg_text(label, x+spacing//2, y-12, 'as-overlap'))
    lines.extend('      ' + s for s in badge(cycle[0][0], first+spacing*len(cycle), y))
    lines.append('      ' + svg_text('Contigs', 65, 579, 'as-label'))
    base_width = 10.84  # DejaVu Sans Mono advance at 18 px.
    segments = []
    for i, (source, _, overlap) in enumerate(cycle):
        tig = tigs[source]
        x = first + i*spacing
        is_cut = i == len(cycle) - 1
        prefix_overlap = cycle[i-1][2]
        if prefix_overlap:
            prefix_x = x - len(tig)/2 * base_width
            shade = 'as-cut-end' if i == 0 else 'as-match'
            lines.append('      ' + tag('rect', x=f'{prefix_x:.2f}', y=562,
                                         width=f'{prefix_overlap*base_width:.2f}', height=23,
                                         rx=3, **{'class': shade}))
        if overlap:
            suffix_x = x + (len(tig)/2 - overlap) * base_width
            shade = 'as-cut-end' if is_cut else 'as-match'
            lines.append('      ' + tag('rect', x=f'{suffix_x:.2f}', y=562,
                                         width=f'{overlap*base_width:.2f}', height=23,
                                         rx=3, **{'class': shade}))
        lines.append('      ' + svg_text(tig, x, 579, 'as-cycle-dna'))
        piece = tig if is_cut else tig[:len(tig)-overlap]
        starts = len(tig) - (K - 1)
        segments.append(piece[:starts] + piece[starts:].lower())
    output = ''.join(segments)
    masked = ''.join(f'<tspan class="as-masked">{c}</tspan>' if c.islower() else c for c in output)
    lines.append('      ' + svg_text('Masked output', 106, 628, 'as-label'))
    lines.append(f'      <text x="206" y="628" style="text-anchor:start" class="as-dna">{masked}</text>')
    lines.append('    </g>')
lines += ['  </g>', '</svg>', '']
if __name__ == '__main__':
    Path(__file__).with_suffix('.svg').write_text('\n'.join(lines), encoding='utf-8')
