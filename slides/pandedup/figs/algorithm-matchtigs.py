"""Draw the Matchtigs search as one progressively annotated schematic."""
from contextlib import contextmanager
from math import inf
from pathlib import Path

K = 4
TAILS = {"A": "left_top", "B": "left_bottom"}
HEADS = {"X": "right_top", "Y": "right_bottom"}
JUNCTIONS = {
    "left_top": (240, 205), "left_bottom": (240, 425),
    "upper_branch": (552, 66), "middle_top": (552, 282), "middle_bottom": (552, 425),
    "right_top": (864, 205), "right_bottom": (864, 425),
}
PORTS = {"A": (72, 205), "B": (72, 425), "X": (1038, 205), "Y": (1038, 425)}
END_SEQUENCES = {"A": "AAGG", "B": "AACG", "X": "GGGA", "Y": "GACA"}
# Each unitig spells a path of k-mers between two (k-1)-mer junctions.
SPELLINGS = (
    ("left_top", "right_top", "AGGG"),
    ("left_top", "upper_branch", "AGGT"),
    ("left_top", "middle_top", "AGGCGG"),
    ("left_bottom", "middle_top", "ACGG"),
    ("left_bottom", "middle_bottom", "ACGA"),
    ("upper_branch", "right_top", "GGTGGG"),
    ("middle_top", "right_top", "CGGG"),
    ("middle_top", "right_bottom", "CGGAC"),
    ("middle_bottom", "right_bottom", "CGAC"),
)
UNITIGS = tuple((a, b, len(seq) - (K - 1)) for a, b, seq in SPELLINGS)
TRAVERSAL_COST = {(a, b): cost for a, b, cost in UNITIGS}
JUNCTION_LABELS = {}
for a, b, seq in SPELLINGS:
    for junction, key in ((a, seq[:K-1]), (b, seq[-(K-1):])):
        assert JUNCTION_LABELS.setdefault(junction, key) == key

kmers = [seq[i:i+K] for _, _, seq in SPELLINGS for i in range(len(seq)-K+1)]
internal_keys = [seq[i:i+K-1] for _, _, seq in SPELLINGS for i in range(1, len(seq)-K+1)]
assert len(set(kmers)) == len(kmers)
assert len(set(internal_keys + list(JUNCTION_LABELS.values()))) == len(internal_keys) + len(JUNCTIONS)
ZERO_EDGES = (*TAILS.items(), *((junction, end) for end, junction in HEADS.items()))


SEQUENCES = {(a, b): seq for a, b, seq in SPELLINGS}
for a, b in ZERO_EDGES:
    SEQUENCES[a, b] = END_SEQUENCES[a if a in TAILS else b]
POINTS = JUNCTIONS | PORTS
LINKS = [(u, v) for u in SEQUENCES for v in SEQUENCES if u[1] == v[0]]
assert set(LINKS) == {
    (u, v) for u, seq in SEQUENCES.items() for v, other in SEQUENCES.items()
    if seq[-(K-1):] == other[:K-1]
}


def distance_field(sources, receivers):
    forward = {j: (inf, "") for j in JUNCTIONS}
    reverse = forward.copy()
    for source in sources:
        forward[TAILS[source]] = (0, source)
    for head in receivers:
        reverse[HEADS[head]] = (0, head)
    for a, b, weight in UNITIGS:
        cost, source = forward[a]
        if cost + weight < forward[b][0]:
            forward[b] = (cost + weight, source)
    for a, b, weight in reversed(UNITIGS):
        cost, head = reverse[b]
        if cost + weight < reverse[a][0]:
            reverse[a] = (cost + weight, head)
    return forward, reverse


def bridges(field, layer):
    forward, reverse = field
    candidates = {}
    for a, b, weight in UNITIGS:
        left, tail = forward[a]
        right, head = reverse[b]
        cost = left + weight + right
        if max(left, right) <= layer and cost < K - 1:
            pair = tail + "→" + head
            candidates.setdefault(cost, []).append((SEQUENCES[a, b], pair))
    return candidates


def search_tree_edges(field, layer):
    forward, reverse = field
    forward_edges, reverse_edges = {}, {}
    for u, v in LINKS:
        if v in TRAVERSAL_COST:
            distance, source = forward[v[0]]
            if u in TRAVERSAL_COST:
                previous, origin = forward[u[0]]
                arrival = (previous + TRAVERSAL_COST[u], origin)
            else:
                arrival = (0, u[0])
            if distance <= layer and arrival == (distance, source):
                forward_edges.setdefault(v, (u, v))
        if u in TRAVERSAL_COST:
            distance, source = reverse[u[1]]
            if v in TRAVERSAL_COST:
                previous, origin = reverse[v[1]]
                arrival = (previous + TRAVERSAL_COST[v], origin)
            else:
                arrival = (0, v[1])
            if distance <= layer and arrival == (distance, source):
                reverse_edges.setdefault(u, (u, v))
    return set(forward_edges.values()), set(reverse_edges.values())


before = distance_field("AB", "XY")
after = distance_field("B", "Y")
first_queue = bridges(before, 1)
second_queue = bridges(after, 1)
assert min(first_queue) == 1 and {pair for _, pair in first_queue[1]} == {"A→X"}
assert min(second_queue) == 2 and {pair for _, pair in second_queue[2]} == {"B→Y"}
assert set(second_queue[2]).issubset(first_queue[2])

svg = ['''<svg xmlns="http://www.w3.org/2000/svg" width="1290" height="477" viewBox="0 0 1290 477"
     role="img" aria-labelledby="am-title am-desc">
  <title id="am-title">Matchtigs search with free connections and weighted unitig traversals</title>
  <desc id="am-desc">DNA labels identify every unitig. A directed edge connects two
  unitigs with a three-base overlap, at zero cost. Crossing a unitig costs its length
  minus three. When both ends of a unitig have settled distances, their sum plus the
  crossing cost gives the bridge cost. The first match consumes its two free ends. The repaired distances
  yield a second match.</desc>
  <defs>
    <marker id="am-arrow" viewBox="0 0 10 10" refX="8" refY="5"
            markerWidth="7" markerHeight="7" orient="auto">
      <path d="M1 1L8 5L1 9" fill="none" stroke="#c5ced8" stroke-width="1.4"/>
    </marker>
    <marker id="am-bfs-forward" viewBox="0 0 10 10" refX="8" refY="5"
            markerWidth="7" markerHeight="7" orient="auto">
      <path d="M1 1L8 5L1 9" fill="none" stroke="#245b9c" stroke-width="1.4"/>
    </marker>
    <marker id="am-bfs-reverse" viewBox="0 0 10 10" refX="8" refY="5"
            markerWidth="7" markerHeight="7" orient="auto">
      <path d="M1 1L8 5L1 9" fill="none" stroke="#7748ae" stroke-width="1.4"/>
    </marker>
  </defs>
  <style>
    .am-figure { font: 24px Arial, Helvetica, sans-serif; fill: #182738; }
    .am-heading { font-size: 32px; font-weight: 600; }
    .am-label { font-size: 23px; font-weight: 600; fill: #475569; }
    .am-badge { font-size: 19px; font-weight: 700; }
    .am-small { font-size: 18px; fill: #475569; }
    .am-traversal { font-size: 16px; fill: #475569; }
    .am-edge { fill: none; stroke: #c5ced8; stroke-width: 2; marker-end: url(#am-arrow); }
    .am-forward { fill: #245b9c; }
    .am-reverse { fill: #7748ae; }
    .am-distance { font-size: 18px; font-weight: 700; }
    .am-bridge { font-size: 14px; font-weight: 700; fill: #805617; }
    .am-stale { text-decoration: line-through; opacity: .15; }
    .am-dna { font: 19px "DejaVu Sans Mono", monospace; }
    svg:root .am-animation-only { display: none; }
  </style>
  <g class="am-figure" transform="translate(90 0)">''']


@contextmanager
def reveal(step, *, current_only=False):
    classes = 'fragment current-visible am-animation-only' if current_only else 'fragment'
    svg.append(f'<g class="{classes}" data-fragment-index="{step}">')
    yield
    svg.append('</g>')


def text(value, x, y, style='', anchor='start'):
    svg.append(f'<text x="{x}" y="{y}" class="{style}" text-anchor="{anchor}">{value}</text>')


def position(node):
    a, b = node
    if a in PORTS:
        return PORTS[a]
    if b in PORTS:
        return PORTS[b]
    x1, y1 = POINTS[a]
    x2, y2 = POINTS[b]
    return (x1+x2)/2, (y1+y2)/2


def width(node):
    return 10 * len(SEQUENCES[node]) + 20


def edge(u, v, *, selected=None, search_direction=None):
    x1, y1 = position(u)
    x2, y2 = position(v)
    start, end = x1 + width(u)/2, x2 - width(v)/2 - 3
    bend = (end-start)*.49
    path = f'M{start:g} {y1:g}C{start+bend:g} {y1:g} {end-bend:g} {y2:g} {end:g} {y2:g}'
    if search_direction:
        color = '#245b9c' if search_direction == 'forward' else '#7748ae'
        svg.append(f'<path d="{path}" fill="none" stroke="{color}" stroke-width="2" '
                   f'marker-end="url(#am-bfs-{search_direction})"/>')
    elif selected:
        svg.append(f'<path d="{path}" fill="none" stroke="{selected}" stroke-width="3" stroke-linecap="round"/>')
    else:
        svg.append(f'<path d="{path}" class="am-edge"/>')


def highlight_search_edges(tree):
    forward, reverse = tree
    for u, v in sorted(forward | reverse):
        direction = 'forward' if (u, v) in forward else 'reverse'
        edge(u, v, search_direction=direction)


def unitig(node, *, selected=None, used=False):
    a, b = node
    x, y = position(node)
    w = width(node)
    fill = ('#f4f5f7' if used else '#edf4fb' if a in TAILS else
            '#f1eaf8' if b in HEADS else 'white')
    if not used and selected:
        fill = '#fff0c1'
    border = selected or '#94a3b8'
    svg.append(f'<rect x="{x-w/2:g}" y="{y-23:g}" width="{w}" height="46" '
               f'rx="5" fill="{fill}" stroke="{border}" stroke-width="{2 if selected else 1.5}"/>')
    endpoint = a in TAILS or b in HEADS
    text(SEQUENCES[node], f'{x:g}', f'{y+6 if endpoint else y-2:g}',
         'am-dna am-stale' if used else 'am-dna', 'middle')
    if not endpoint:
        text(f'cost {len(SEQUENCES[node])-(K-1)}', f'{x:g}', f'{y+16:g}', 'am-traversal', 'middle')


def selected_path(junctions, color):
    path = list(zip(junctions, junctions[1:]))
    for u, v in zip(path, path[1:]):
        edge(u, v, selected=color)
    for node in path:
        unitig(node, selected=color)


def labels(field, layer, *, resolved_layer=None, repaired=False, finished=False):
    forward, reverse = field
    for a, b, traversal in UNITIGS:
        x, y = position((a,b))
        half_width = width((a,b))/2
        d_left, d_right = forward[a][0], reverse[b][0]
        line_y = y - 29
        endpoints = (
            (d_left, before[0][a][0], x-half_width-15, 'am-forward', '#e8f0fa'),
            (d_right, before[1][b][0], x+half_width+15, 'am-reverse', '#f2eafb'),
        )
        for distance, old_distance, label_x, style, fill in endpoints:
            changed = repaired and distance != old_distance
            stale = finished
            if distance <= layer:
                value = distance
            elif changed and old_distance <= 1:
                value = old_distance
                stale = True
            else:
                continue
            background = '#fff0c1' if changed and not stale else fill
            shade = ' fill-opacity=".15"' if stale else ''
            svg.append(f'<rect x="{label_x-11:g}" y="{line_y-16:g}" width="22" height="21" '
                       f'rx="4" fill="{background}"{shade}/>')
            style += ' am-stale' if stale else ''
            text(value, f'{label_x:g}', f'{line_y:g}', f'am-distance {style}', 'middle')
        bridge_cost = d_left + traversal + d_right
        if resolved_layer is not None and max(d_left, d_right) <= resolved_layer and bridge_cost < K - 1:
            text(f'cost {bridge_cost} link', f'{x:g}', f'{line_y-1:g}', 'am-bridge', 'middle')


def search_state(step, field, layer, *, current_only=True, show_tree=False, **label_options):
    with reveal(step, current_only=current_only):
        if show_tree:
            highlight_search_edges(search_tree_edges(field, layer))
        labels(field, layer, **label_options)


text(f'k = {K}', 30, 43, 'am-heading')
text('Each in-between k-mer costs 1', 132, 43, 'am-small')
text('Free suffixes', 72, 168, 'am-label', 'middle')
text('Free prefixes', 1038, 168, 'am-label', 'middle')
for u, v in LINKS:
    edge(u, v)
for node in SEQUENCES:
    unitig(node)
for number, (end, color) in enumerate(zip(PORTS, ('#9c2636', '#974214', '#785900', '#236c38'), strict=True), 1):
    x, y = PORTS[end]
    badge_x = x - 52 if end in TAILS else x + 52
    svg.append(f'<rect x="{badge_x-17}" y="{y-13}" width="34" height="26" rx="5" '
               f'fill="{color}" fill-opacity=".40"/>')
    text(number, badge_x, y+7, 'am-badge', 'middle')

search_state(0, before, 0, show_tree=True)
search_state(1, before, 0, resolved_layer=0, show_tree=True)
search_state(2, before, 1, resolved_layer=0, show_tree=True)
search_state(3, before, 1, resolved_layer=1, show_tree=True)
search_state(4, before, 1, resolved_layer=1, show_tree=True)

with reveal(4):
    selected_path(('A', 'left_top', 'right_top', 'X'), '#ffc107')

search_state(5, after, 1, repaired=True, resolved_layer=1, show_tree=True)
search_state(6, after, 1, repaired=True, resolved_layer=1, show_tree=True)
search_state(7, after, 1, current_only=False, repaired=True, finished=True)
with reveal(5):
    unitig(('A', TAILS['A']), selected='#ffc107', used=True)
    unitig((HEADS['X'], 'X'), selected='#ffc107', used=True)
with reveal(6):
    selected_path(('B', 'left_bottom', 'middle_bottom', 'right_bottom', 'Y'), '#ffc107')

svg.extend(['  </g>', '</svg>', ''])
output = Path(globals().get('__file__') or 'algorithm-matchtigs.py').with_suffix('.svg')
output.write_text('\n'.join(svg), encoding='utf-8')
