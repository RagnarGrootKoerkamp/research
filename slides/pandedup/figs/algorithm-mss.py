"""Regenerate the MSS figure beside this script or in the current directory."""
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
prefix_order = trace[0][2]
contig_labels = {tig: label for label, tig in enumerate(prefix_order, 1)}
zero_overlap_step = 3 * (len(trace) - 2) + 2
sort_steps = {overlap: 3 * i if overlap else zero_overlap_step
              for i, (overlap, *_) in enumerate(trace)}
match_steps = {tail: sort_steps[overlap] + bool(overlap)
               for overlap, *_, links in trace for tail, _ in links}
collapse_step = zero_overlap_step + 1
output_step = collapse_step + 1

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


colors = dict(zip(prefix_order, (
    '#9c2636', '#974214', '#785900', '#236c38',
    '#08706c', '#235a9e', '#4d449d', '#803987',
), strict=True))


def tag(name, content=None, **attrs):
    fields = ' '.join(f'{k.replace("_", "-")}="{v}"' for k, v in attrs.items())
    opening = f'<{name} {fields}' if fields else f'<{name}'
    return f'{opening}/>' if content is None else f'{opening}>{content}</{name}>'


def svg_text(text, x, y, class_name, **attrs):
    return tag('text', text, x=x, y=y, **{'class': class_name}, **attrs)


def badge(i, x, y):
    return [
        tag('rect', x=x-17, y=y-13, width=34, height=26, rx=5, fill=colors[i], **{'class': 'as-box'}),
        svg_text(str(contig_labels[i]), x, y+7, 'as-badge'),
    ]


def fragment(step, contents, indent, *, current_only=False, until=None):
    """Reveal a group on one click, optionally hiding it on a later click."""
    classes = 'fragment'
    if current_only:
        classes += ' current-visible as-animation-only'
    if until is not None:
        classes += ' as-animation-only'
        contents = [
            f'<g class="fragment fade-out" data-fragment-index="{until}">',
            *('  ' + item for item in contents),
            '</g>',
        ]
    group = [f'<g class="{classes}" data-fragment-index="{step}">',
             *('  ' + item for item in contents), '</g>']
    return [indent + item for item in group]


lines = [
    '<svg xmlns="http://www.w3.org/2000/svg" width="1560" height="631" viewBox="0 50 1560 631"',
    '     role="img" aria-labelledby="as-title as-desc">',
    '  <title id="as-title">LF-based matching at overlaps of three through zero bases</title>',
    '  <desc id="as-desc">Eight simplitigs of length five through ten are listed by prefix',
    '  in rainbow order at k equals four, using forward orientations. At each shorter overlap, the suffix keys',
    '  lose their first base. Shading marks the retained bases in each already-sorted',
    '  suffix range and in the prefix column. During the merge step, lines colored',
    '  by source range connect each suffix to its next row. Gray shading marks the',
    '  input prefixes and suffixes.',
    '  Prefix keys lose their last base and keep their order. Crossed-out keys were',
    '  used at a longer overlap. Each cycle shows its original contigs with the',
    '  overlapping prefixes and suffixes highlighted. Dashed outlines mark the cut.',
    '  Each displayed cycle contig copies the case of its span in the masked output.',
    '  Cycle 1 goes from 4 to 6 to 5 and back to 4. Cutting 5 to 4 gives CTTCGgGCGTtaa.',
    '  Cycle 2 goes from 8 to 2 to 1 to 3 to 7 and back to 8. Cutting 7 to 8 gives',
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
    '    .as-used { opacity: .15; }',
    '    .as-used .as-dna { text-decoration: line-through; }',
    '    .as-match { fill: #fff0c1; }',
    '    .as-key-match { fill: #ffc107; fill-opacity: .25; }',
    '    .as-merge-range { fill-opacity: .14; stroke-opacity: .32; }',
    '    .as-merge-connection { fill: none; stroke-width: 1.5; stroke-opacity: .65; }',
    '    .as-link { fill: none; stroke: #ffc107; stroke-width: 3; stroke-linecap: round; }',
    '    .as-cut { stroke-dasharray: 5 5; }',
    '    .as-cut-end { fill: #fff8e3; stroke: #ffc107; stroke-dasharray: 3 2; }',
    '    .as-overlap { font-size: 20px; fill: #475569; }',
    '    .as-masked { fill: #475569; }',
    '    .reveal .fragment.semi-fade-out.as-trim.visible, svg:root .as-trim { opacity: .28; }',
    '    svg:root .as-animation-only { display: none; }',
    '  </style>',
    '  <g class="as-figure">',
    '    <g aria-label="Input simplitigs">',
    '      ' + svg_text(f'k={K} simplitigs', 117, 102, 'as-heading'),
]

for rank, i in enumerate(prefix_order):
    tig = tigs[i]
    y = row_y(rank)
    base_width = 15
    end_width = (K - 1) * base_width
    sequence_x = 65
    suffix_x = sequence_x + (len(tig) - (K - 1)) * base_width
    lines.extend('      ' + s for s in badge(i, 36, y))
    lines.append('      ' + tag('rect', x=sequence_x, y=y-15, width=end_width, height=30,
                                 rx=2, fill='#a1adbb', fill_opacity='.30'))
    lines.append('      ' + tag('rect', x=suffix_x, y=y-15, width=end_width, height=30,
                                 rx=2, fill='#a1adbb', fill_opacity='.40'))
    lines.append('      ' + svg_text(tig, 66, y+8, 'as-dna', style='text-anchor:start'))

lines.append('    </g>')
lines.extend(fragment(0, ['<path d="M230 82V485" fill="none" stroke="#dce5eb" stroke-width="2"/>'], '    '))
for i, (overlap, left, right, used_tail, used_head, links) in enumerate(trace):
    x = stage_start + i * stage_spacing
    sort_step = sort_steps[overlap]
    match_step = sort_step + bool(overlap)
    lines.append(f'    <g transform="translate({x} 0)" aria-label="Overlap {overlap}" '
                 f'class="fragment" data-fragment-index="{sort_step}">')
    lines.append('      ' + svg_text(f'Overlap {overlap}', 106, 102, 'as-heading'))
    lines.append('      ' + svg_text('Suffixes', 55, 132, 'as-label'))
    lines.append('      ' + svg_text('Prefixes', 157, 132, 'as-label'))
    if overlap > 1:
        base_width = 15  # DejaVu Sans Mono advance at 25 px, rounded for the diagram.
        retained_width = base_width * (overlap - 1)
        box_width = retained_width + 2
        suffix_x = 55 - base_width * overlap / 2 + base_width - 1
        prefix_x = 157 - base_width * overlap / 2 - 1
        next_left = trace[i + 1][1]
        merge_view = [
            svg_text('Merge-sort', 279, 116, 'as-note'),
            '<g aria-label="Suffix positions before and after merging">',
        ]
        # Run below the current row's text, then bend through the inter-table gap.
        source_x = suffix_x + box_width - 3
        for rank, tig in enumerate(left):
            start_y = row_y(rank)
            target_y = row_y(next_left.index(tig))
            lane_y = start_y + 21
            path = (f'M{source_x:g} {start_y+13} Q{source_x:g} {lane_y} {source_x+8:g} {lane_y} '
                    f'H220 C270 {lane_y} 306 {target_y} {stage_spacing-5} {target_y}')
            merge_view.append('  ' + tag('path', d=path, stroke=base_colors[tigs[tig][-overlap]],
                                         aria_label=f'Simplitig {contig_labels[tig]}',
                                         **{'class': 'as-merge-connection'}))
        merge_view.append('</g>')
        lines.extend(fragment(sort_step + 3, merge_view, '      ', current_only=True))
        ranges = ['<g aria-label="Sorted suffix ranges by first base">']
        rank = 0
        for base, group in groupby(left, key=lambda tig: tigs[tig][-overlap]):
            count = len(list(group))
            top = row_y(rank) - 18
            height = row_y(rank + count - 1) + 18 - top
            color = base_colors[base]
            ranges.append('  ' + tag('rect', x=suffix_x, y=top, width=box_width, height=height,
                                     rx=2, fill=color, stroke=color, aria_label=base,
                                     **{'class': 'as-merge-range'}))
            rank += count
        ranges.append('</g>')
        ranges.append(tag('rect', x=prefix_x, y=row_y(0)-18, width=box_width,
                          height=row_y(len(right)-1)-row_y(0)+36, rx=2, fill='#64748b',
                          stroke='#64748b', aria_label='Retained prefix bases',
                          **{'class': 'as-merge-range'}))
        next_match_step = match_step + 3
        lines.extend(fragment(sort_step + 2, ranges, '      ', until=next_match_step))
    connections = ['<g aria-label="Links from free suffixes to equal free prefixes" class="as-link">']
    for tail, head in links:
        y0, y1 = (row_y(left.index(tail)), row_y(right.index(head)))
        connections.append(f'  <path d="M84 {y0} C101 {y0} 111 {y1} 128 {y1}"/>')
    connections.append('</g>')
    lines.extend(fragment(match_step, connections, '      '))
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
                highlight = tag('rect', x=key_x-26, y=y-13, width=52, height=26,
                                rx=5, **{'class': 'as-key-match'})
                lines.extend(fragment(match_step, [highlight], '          '))
            lines.append('          ' + svg_text(value, key_x, y+8, 'as-dna'))
            lines.append('        </g>')
        lines.append('      </g>')
    lines.append('    </g>')

lines.extend(fragment(1, ['<path d="M20 503H1540" fill="none" stroke="#dce5eb" stroke-width="2"/>'], '    '))
for number, cycle in enumerate(cycles, 1):
    # Open at a smallest overlap. Break ties by choosing the larger tail label.
    cut = min(range(len(cycle)), key=lambda i: (cycle[i][2], -contig_labels[cycle[i][0]]))
    cycle = cycle[cut + 1:] + cycle[:cut + 1]
    start = 780*(number-1)
    lines.append(f'    <g transform="translate({start} 24)" class="fragment" data-fragment-index="1" '
                 f'aria-label="Cycle {number} and its masked output">')
    lines.append('      ' + svg_text(f'Cycle {number}', 25, 545, 'as-label', style='text-anchor:start'))
    first = 190
    spacing = 108
    y = 537
    for i, (source, _, overlap) in enumerate(cycle):
        x = first + i*spacing
        outgoing_step = match_steps[source]
        incoming_step = match_steps[cycle[i-1][0]]
        lines.extend(fragment(min(outgoing_step, incoming_step), badge(source, x, y), '      '))
        is_cut = i == len(cycle) - 1
        arrow = f'M{x+23} {y}h{spacing-46}m-7-5 7 5-7 5'
        lines.extend(fragment(outgoing_step, [
            f'<path class="as-link" d="{arrow}"/>',
            svg_text(str(overlap), x+spacing//2, y-12, 'as-overlap'),
        ], '      ', until=collapse_step if is_cut else None))
        if is_cut:
            lines.extend(fragment(collapse_step, [
                f'<path class="as-link as-cut" d="{arrow}"/>',
                svg_text(f'{overlap} · cut', x+spacing//2, y-12, 'as-overlap'),
            ], '      '))
    closing_step = match_steps[cycle[-1][0]]
    lines.extend(fragment(closing_step, badge(cycle[0][0], first+spacing*len(cycle), y), '      '))
    lines.append('      ' + svg_text('Contigs', 25, 579, 'as-label', style='text-anchor:start'))
    base_width = 10.84  # DejaVu Sans Mono advance at 18 px.
    segments = []
    for i, (source, _, overlap) in enumerate(cycle):
        tig = tigs[source]
        piece = tig if i == len(cycle) - 1 else tig[:len(tig)-overlap]
        starts = len(tig) - (K - 1)
        segments.append(piece[:starts] + piece[starts:].lower())
    output = ''.join(segments)
    offset = 0
    for i, (source, _, overlap) in enumerate(cycle):
        tig = tigs[source]
        x = first + i*spacing
        is_cut = i == len(cycle) - 1
        outgoing_step = match_steps[source]
        incoming_step = match_steps[cycle[i-1][0]]
        prefix_overlap = cycle[i-1][2]
        if prefix_overlap:
            prefix_x = x - len(tig)/2 * base_width
            bounds = dict(x=f'{prefix_x:.2f}', y=562, width=f'{prefix_overlap*base_width:.2f}', height=23, rx=3)
            lines.extend(fragment(incoming_step, [tag('rect', **bounds, **{'class': 'as-match'})],
                                  '      ', until=collapse_step if i == 0 else None))
            if i == 0:
                lines.extend(fragment(collapse_step, [tag('rect', **bounds, **{'class': 'as-cut-end'})], '      '))
        if overlap:
            suffix_x = x + (len(tig)/2 - overlap) * base_width
            bounds = dict(x=f'{suffix_x:.2f}', y=562, width=f'{overlap*base_width:.2f}', height=23, rx=3)
            shade = {'class': 'as-match'}
            if not is_cut:
                shade = {'class': 'as-match fragment semi-fade-out as-trim', 'data_fragment_index': collapse_step}
            lines.extend(fragment(outgoing_step, [tag('rect', **bounds, **shade)],
                                  '      ', until=collapse_step if is_cut else None))
            if is_cut:
                lines.extend(fragment(collapse_step, [tag('rect', **bounds, **{'class': 'as-cut-end'})], '      '))
        # A dropped suffix is represented by the next contig's prefix in the output.
        displayed_tig = output[offset:offset + len(tig)]
        assert displayed_tig.upper() == tig
        if overlap and not is_cut:
            faded_suffix = tag(
                'tspan', displayed_tig[-overlap:],
                **{'class': 'fragment semi-fade-out as-trim', 'data_fragment_index': collapse_step},
            )
            displayed_tig = displayed_tig[:-overlap] + faded_suffix
        label = svg_text(displayed_tig, x, 579, 'as-cycle-dna')
        lines.extend(fragment(min(outgoing_step, incoming_step), [label], '      '))
        offset += len(segments[i])
    masked = ''.join(f'<tspan class="as-masked">{c}</tspan>' if c.islower() else c for c in output)
    lines.extend(fragment(output_step, [
        svg_text('Masked output', 106, 628, 'as-label'),
        f'<text x="206" y="628" style="text-anchor:start" class="as-dna">{masked}</text>',
    ], '      '))
    if number == 1:
        lines.extend(fragment(output_step, [
            svg_text('lowercase = skipped 4-mer start', 580, 628, 'as-note'),
        ], '      '))
    lines.append('    </g>')
lines += ['  </g>', '</svg>', '']
if globals().get('__name__', '__main__') == '__main__':
    output = Path(globals().get('__file__') or 'algorithm-mss.py').with_suffix('.svg')
    output.write_text('\n'.join(lines), encoding='utf-8')
