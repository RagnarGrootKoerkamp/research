"""Render the HPRCv2 benchmark graph with measured TSV labels and captions."""

import argparse
import csv
from collections import Counter
from html import escape
from math import floor, hypot, log10
from pathlib import Path
import re
import subprocess
from xml.etree import ElementTree as ET

SVG = "http://www.w3.org/2000/svg"
XLINK = "http://www.w3.org/1999/xlink"
SOURCE = "https://curiouscoding.nl/posts/tigs/"
ET.register_namespace("", SVG)
ET.register_namespace("xlink", XLINK)

FIGURE_NODE = re.compile(
    r'^(    \w+) \[label="([^"]+)", figure="([^"]+)"\];$', re.MULTILINE
)
SVG_POINT = re.compile(r"(-?[\d.]+),(-?[\d.]+)")
DOT_LABEL = re.compile(r'^    (\w+(?: -> \w+)?) \[label="([^"]*)"', re.MULTILINE)
TIMING_LINE = re.compile(r"^(\d+(?:\.\d+)? [msh])(?= /)")
THROUGHPUT_LINE = re.compile(r"\d+(?:\.\d+)? patterns/s")


def dot_labels(source):
    labels = {}
    for name, label in DOT_LABEL.findall(source):
        labels.setdefault(name.replace(" -> ", "->"), []).append(label.split(r"\n"))
    return labels


def read_results(path):
    with path.open(newline="") as stream:
        return list(csv.DictReader(stream, delimiter="\t"))


def result_row(rows, source, **criteria):
    matches = [
        row for row in rows
        if row["source_tsv"].endswith(source)
        and all(row.get(key) == str(value) for key, value in criteria.items())
    ]
    if len(matches) != 1:
        raise ValueError(f"Expected one result for {source} {criteria}, found {len(matches)}")
    return matches[0]


def size_row(rows, k, edge=None, file=None):
    source = f"pipeline-k{k}-hellman-sizes.tsv"
    matches = [
        row for row in rows
        if row["source_tsv"].endswith(source)
        and (edge is None or row.get("edge") == edge)
        and (file is None or row.get("file") == file)
    ]
    if len(matches) != 1:
        return None
    return matches[0]


def significant(value, digits=2):
    value = float(value)
    if value == 0:
        return "0"
    places = max(0, digits - 1 - floor(log10(abs(value))))
    return f"{value:.{places}f}"


def elapsed(seconds):
    seconds = float(seconds)
    if seconds >= 3600:
        return f"{significant(seconds / 3600)} h"
    if seconds >= 60:
        return f"{significant(seconds / 60)} m"
    return f"{significant(seconds)} s"


def edge_metrics(tool, row):
    wall = float(row["wall_s"])
    cpu = float(row["cpu_s"])
    rss = float(row.get("peak_rss_kib") or row.get("max_rss_KiB") or 0)
    cpu_count = cpu / wall
    memory_gib = rss / (1024 ** 2)
    return f"{tool}\\n{elapsed(wall)} / {cpu_count:.1f}x / {memory_gib:.1f} GiB"


def set_dot_label(source, name, label, first_line=None):
    pattern = re.compile(rf'^(    {re.escape(name)} \[label=")([^"]*)(".*)$', re.MULTILINE)
    replaced = False

    def replace(match):
        nonlocal replaced
        if first_line is not None and not match.group(2).split(r"\n", 1)[0].startswith(first_line):
            return match.group(0)
        if replaced:
            return match.group(0)
        replaced = True
        return match.group(1) + r"\n".join(label.split("\n")) + match.group(3)

    updated = pattern.sub(replace, source)
    if not replaced:
        raise ValueError(f"Could not update DOT label for {name} ({first_line})")
    return updated


def apply_results(source, rows):
    match = re.search(r"^digraph hprcv2_k(31|63)", source, re.MULTILINE)
    if not match:
        return source
    k = int(match.group(1))
    timing_file = f"pipeline-k{k}-hellman.tsv"
    timings = lambda edge: result_row(rows, timing_file, edge=edge, exit_status="0")
    sizes = lambda edge=None, file=None: size_row(rows, k, edge=edge, file=file)

    archive = size_row(rows, 31, edge="archive")
    dedup = sizes(file="dedup.fa")
    unitigs = sizes(file="unitigs.with-short.fa" if k == 31 else "unitigs.fa")
    eulertigs = sizes(file="fast-eulertigs.fa" if k == 31 else "eulertigs.fa")
    pd_greedy = sizes(file="greedytigs.pandedup.fa")
    mt_greedy = sizes(file="greedytigs.matchtigs.fa")
    pd_mss = sizes(file="mss.pandedup.fa")
    kc_mss = sizes(file="mss.kmercamel.eulertigs.fa")

    def gbp(row, places=1):
        return f"{int(row['bases']) / 1e9:.{places}f} Gbp"

    if archive:
        source = set_dot_label(source, "hprcv2", f"HPRCv2\\n466 assemblies\\n{int(archive['bases']) / 1e12:.1f} Tbp")
        source = set_dot_label(source, "agc", f"AGC archive\\n{int(archive['bases']) / 1e12:.1f} Tbp ({int(archive['bytes']) / 1e9:.1f} GB)")
    if dedup:
        source = set_dot_label(source, "dedup", f"Deduped phrases\\n{gbp(dedup)}")
    if unitigs:
        source = set_dot_label(source, "unitigs", f"Unitigs\\n{gbp(unitigs)}")
    if eulertigs:
        source = set_dot_label(source, "eulertigs", f"Eulertigs / optimal simplitigs\\n{gbp(eulertigs)}")
    if pd_greedy and mt_greedy:
        source = set_dot_label(source, "greedytigs", f"Greedy matchtigs\\nmatchtigs {gbp(mt_greedy, 2)}\\npandedup {gbp(pd_greedy, 2)}")
    if pd_mss:
        mss_lines = ["Masked superstring"]
        if kc_mss:
            mss_lines.append(f"KmerCamel {gbp(kc_mss, 2)}")
        mss_lines.append(f"pandedup {gbp(pd_mss, 2)}")
        source = set_dot_label(source, "mss", "\n".join(mss_lines))

    source = set_dot_label(source, "agc -> dedup", edge_metrics("pandedup", timings("pd-dedup")), "pandedup")
    source = set_dot_label(source, "dedup -> unitigs", edge_metrics("GGCAT", timings("ggcat-unitigs")), "GGCAT")
    source = set_dot_label(source, "dedup -> eulertigs", edge_metrics("GGCAT", timings("ggcat-fast-eulertigs")), "GGCAT")
    source = set_dot_label(source, "eulertigs -> mss", edge_metrics("pandedup", timings("pd-mss")), "pandedup")
    source = set_dot_label(source, "eulertigs -> mss", edge_metrics("KmerCamel", timings("kc-mss-eulertigs")), "KmerCamel")
    source = set_dot_label(source, "unitigs -> greedytigs", edge_metrics("pandedup", timings("pd-greedytigs")), "pandedup")
    source = set_dot_label(source, "unitigs -> greedytigs", edge_metrics("matchtigs", timings("mt-greedytigs-bcalm")), "matchtigs")
    source = set_dot_label(source, "hprcv2 -> unitigs", edge_metrics("GGCAT", timings("ggcat-source-unitigs")), "GGCAT")

    downstream = f"pipeline-downstream.tsv"
    deacon = result_row(
        rows, downstream, spectrum_k=k,
        stage="Deacon" if k == 31 else "Deacon index k=61",
    )
    deacon_label = f"Deacon index build\\n{edge_metrics('', deacon).split(r'\n', 1)[1]}"
    source = set_dot_label(source, "greedytigs -> deacon_index", deacon_label, "Deacon index build")

    cpu_row = result_row(rows, downstream, spectrum_k=k, stage="Sassy v2 CPU batch 64")
    gpu_row = result_row(rows, "pipeline-sassy-gpu.tsv", dataset_k=k, scope="full-fasta")
    cpu_patterns = float(cpu_row["patterns"]) / float(cpu_row["wall_s"])
    gpu_patterns = float(gpu_row["pattern_Gbp_s"]) / (float(gpu_row["bases"]) / 1e9)
    sassy_label = (
        f"Sassy CPU · 96x · {cpu_patterns:.1f} patterns/s\\n"
        f"Sassy GPU · RTX 3090 · {gpu_patterns:.1f} patterns/s"
    )
    source = set_dot_label(source, "greedytigs -> sassy_matches", sassy_label, "Sassy CPU")
    return source


def reserve_label_space(layout, companion):
    labels = dot_labels(companion)

    def replace(match):
        name, label = match.groups()
        lines = label.split(r"\n")
        other = labels[name.replace(" -> ", "->")].pop(0)
        widest = [max(i, j, key=len) for i, j in zip(lines, other)]
        widest.extend(lines[len(other):] or other[len(lines):])
        return f'    {name} [label="' + r"\n".join(widest) + '"'

    return DOT_LABEL.sub(replace, layout)


def replace_labels(svg, source):
    graph_title = svg.find(f'{{{SVG}}}g[@class="graph"]/{{{SVG}}}title')
    graph_title.text = re.search(r"^digraph (\w+)", source)[1]
    labels = dot_labels(source)
    for group in svg.findall(f'.//{{{SVG}}}g'):
        if group.get("class") not in {"node", "edge"}:
            continue
        title = group.find(f"{{{SVG}}}title").text
        title = "->".join(part.split(":")[0] for part in title.split("->"))
        if title not in labels:
            continue
        lines = labels[title].pop(0)
        entries = [(parent, text) for parent in group.iter() for text in parent.findall(f"{{{SVG}}}text")]
        assert len(lines) <= len(entries), f"Layout label for {title} is too short"
        bold_timing = group.get("class") == "edge"
        shift = 0
        if group.get("class") == "node" and len(lines) < len(entries):
            shift = (float(entries[-1][1].get("y")) - float(entries[len(lines) - 1][1].get("y"))) / 2
        for line_index, ((_, text), line) in enumerate(zip(entries, lines)):
            timing = TIMING_LINE.match(line) if bold_timing else None
            if timing:
                text.text = None
                time_text = ET.SubElement(text, f"{{{SVG}}}tspan", {"font-weight": "bold"})
                time_text.text = timing.group(1)
                rest = ET.SubElement(text, f"{{{SVG}}}tspan")
                rest.text = line[timing.end():]
            elif group.get("class") == "edge" and "patterns/s" in line:
                throughput = THROUGHPUT_LINE.search(line)
                if throughput:
                    text.text = line[:throughput.start()]
                    bold = ET.SubElement(text, f"{{{SVG}}}tspan", {"font-weight": "bold"})
                    bold.text = throughput.group()
                    bold.tail = line[throughput.end():]
                else:
                    text.text = line
            elif group.get("class") == "node" and line_index == 0:
                text.text = None
                bold = ET.SubElement(text, f"{{{SVG}}}tspan", {"font-weight": "bold"})
                bold.text = line
            elif group.get("class") == "node":
                text.text = line
            else:
                text.text = line
            if shift:
                text.set("y", f'{float(text.get("y")) + shift:.2f}')
        for parent, text in entries[len(lines):]:
            parent.remove(text)


def add_background_bands(svg):
    sections = (
        ("Input", "#f1f5f9", ("hprcv2", "agc")),
        ("SPSS", "#edf7f2", ("dedup", "unitigs", "eulertigs", "greedytigs", "mss")),
        ("Applications", "#f4f1fa", ("deacon_index", "sassy_matches")),
    )
    graph = svg.find(f'{{{SVG}}}g[@class="graph"]')
    nodes = {
        node.find(f"{{{SVG}}}title").text: node
        for node in graph.findall(f'{{{SVG}}}g[@class="node"]')
    }
    _, _, width, _ = map(float, svg.get("viewBox").split())
    footer = graph.findall(f"{{{SVG}}}text")
    horizontal_crop = 40
    viewport_top = 30
    viewport_width = width - 2 * horizontal_crop
    background_inset = 5
    background = ET.Element(f"{{{SVG}}}g", {"class": "section-backgrounds"})
    for label, color, names in sections:
        ys = []
        for name in names:
            for item in nodes[name].iter():
                for attribute in ("d", "points"):
                    ys.extend(float(y) for _, y in SVG_POINT.findall(item.get(attribute, "")))
                if item.tag == f"{{{SVG}}}image":
                    y = float(item.get("y"))
                    ys.extend((y, y + float(item.get("height").rstrip("px"))))
        top, bottom = min(ys) - 9, max(ys) + 9
        ET.SubElement(background, f"{{{SVG}}}rect", {
            "x": f"{horizontal_crop + background_inset:g}", "y": f"{top:g}",
            "width": f"{viewport_width - 2 * background_inset:g}",
            "height": f"{bottom - top:g}", "rx": "10", "fill": color,
        })
        heading = ET.SubElement(background, f"{{{SVG}}}text", {
            "x": f"{horizontal_crop + background_inset + 8:g}", "y": f"{top + 24:g}", "font-family": "DejaVu Sans",
            "font-size": "12", "font-weight": "bold", "fill": "#334155",
        })
        heading.text = label
        if label == "Applications":
            for i, line in enumerate(footer):
                line.set("x", f"{horizontal_crop + viewport_width / 2 - 4:g}")
                line.set("y", f"{bottom + 19 + 13 * i:g}")
    if footer:
        last_line = footer[-1]
        # Leave room below the baseline for the footer's descenders.
        bottom = float(last_line.get("y")) + 0.12 * float(last_line.get("font-size"))
    _, graph_y = map(float, graph.get("transform").split("translate(")[1][:-1].split())
    viewport_height = graph_y + bottom - viewport_top
    svg.set(
        "viewBox", f"{horizontal_crop:g} {viewport_top:g} {viewport_width:g} {viewport_height:g}"
    )
    svg.set("width", f"{viewport_width:g}pt")
    svg.set("height", f"{viewport_height:g}pt")
    graph.insert(1, background)


def center_section_gap_labels(svg):
    backgrounds = svg.find(f'.//{{{SVG}}}g[@class="section-backgrounds"]')
    sections = backgrounds.findall(f"{{{SVG}}}rect")
    input_bottom = float(sections[0].get("y")) + float(sections[0].get("height"))
    spss_top = float(sections[1].get("y"))
    spss_bottom = spss_top + float(sections[1].get("height"))
    applications_top = float(sections[2].get("y"))
    gap_centers = {
        ("agc", "dedup"): (input_bottom + spss_top) / 2,
        ("hprcv2", "unitigs"): (input_bottom + spss_top) / 2,
        ("greedytigs", "deacon_index"): (spss_bottom + applications_top) / 2,
        ("greedytigs", "sassy_matches"): (spss_bottom + applications_top) / 2,
    }
    for edge in svg.findall(f'.//{{{SVG}}}g[@class="edge"]'):
        title = edge.find(f"{{{SVG}}}title").text
        tail, head = title.split("->")
        pair = (tail.split(":")[0], head.split(":")[0])
        if pair not in gap_centers:
            continue
        labels = edge.findall(f"{{{SVG}}}text")
        if not labels:
            continue
        center = (float(labels[0].get("y")) + float(labels[-1].get("y"))) / 2 - 4
        shift = gap_centers[pair] - center
        for label in labels:
            label.set("y", f'{float(label.get("y")) + shift:.2f}')


def align_node_boxes(svg):
    nodes = {
        node.find(f"{{{SVG}}}title").text: node
        for node in svg.findall(f'.//{{{SVG}}}g[@class="node"]')
    }
    columns = (
        ("eulertigs", "mss"),
        ("unitigs", "greedytigs"),
    )

    def center(node):
        box = node.find(f".//{{{SVG}}}path")
        if box is None:
            return float(node.find(f".//{{{SVG}}}text").get("x"))
        xs = [float(x) for x, _ in SVG_POINT.findall(box.get("d", ""))]
        return (min(xs) + max(xs)) / 2

    shifts = {}
    vertical_shifts = {"agc": -20, "greedytigs": -25, "mss": -25}

    def move(name, x):
        shift = x - center(nodes[name])
        shifts[name] = shift
        y = 30 if name == "heading" else vertical_shifts.get(name, 0)
        nodes[name].set("transform", f"translate({shift:.2f} {y})")

    for anchor, *others in columns:
        x = center(nodes[anchor])
        for name in others:
            move(name, x)
    input_x = center(nodes["unitigs"])
    eulertigs_x = center(nodes["eulertigs"])
    spine_x = (input_x + eulertigs_x) / 2
    for name in ("hprcv2", "heading", "agc", "dedup"):
        move(name, spine_x)
    half_spacing = abs(input_x - eulertigs_x) / 2
    deacon_x = input_x - half_spacing
    def node_width(name):
        path = nodes[name].find(f".//{{{SVG}}}path")
        xs = [float(x) for x, _ in SVG_POINT.findall(path.get("d", ""))]
        return max(xs) - min(xs)

    app_gap = 8
    sshash_x = deacon_x + (node_width("deacon_index") + node_width("sshash")) / 2 + app_gap
    move("deacon_index", deacon_x)
    move("sshash", sshash_x)
    move("sassy_matches", sshash_x + (node_width("sshash") + node_width("sassy_matches")) / 2 + app_gap)
    bounds = {}
    for name, node in nodes.items():
        box = node.find(f".//{{{SVG}}}path")
        if box is not None:
            xs, ys = zip(*((float(x), float(y)) for x, y in SVG_POINT.findall(box.get("d"))))
            dx = shifts.get(name, 0)
            dy = vertical_shifts.get(name, 0)
            bounds[name] = (min(xs) + dx, min(ys) + dy, max(xs) + dx, max(ys) + dy)
    return bounds


def center_format_labels(svg):
    nodes = {
        node.find(f"{{{SVG}}}title").text: node
        for node in svg.findall(f'.//{{{SVG}}}g[@class="node"]')
    }
    for name in ("unitigs", "eulertigs", "greedytigs", "mss"):
        node = nodes[name]
        box = node.find(f".//{{{SVG}}}path")
        xs = [float(x) for x, _ in SVG_POINT.findall(box.get("d", ""))]
        center = (min(xs) + max(xs)) / 2
        for text in node.findall(f".//{{{SVG}}}text"):
            text.set("text-anchor", "middle")
            text.set("x", f"{center:.2f}")


def straighten_arrows(svg, vertical, node_bounds):
    edges = svg.findall(f'.//{{{SVG}}}g[@class="edge"]')
    titles = [edge.find(f"{{{SVG}}}title").text for edge in edges]
    counts = Counter(titles)
    has_source_bypass = any(title.startswith("hprcv2:w->unitigs:") for title in titles)
    drawn = Counter()
    deacon_first_labels = []
    sassy_cpu_labels = []
    paired_deacon = any(
        "deacon_index" in title and count > 1 for title, count in counts.items()
    )
    for edge, title in zip(edges, titles):
        path = edge.find(f".//{{{SVG}}}path")
        arrow = edge.find(f".//{{{SVG}}}polygon")
        start_x, start_y = map(float, SVG_POINT.search(path.get("d")).groups())
        _, tip, *_ = SVG_POINT.findall(arrow.get("points"))
        tip_x, tip_y = map(float, tip)
        tail, head = (part.split(":")[0] for part in title.split("->"))
        bend = vertical and (tail, head) == ("hprcv2", "unitigs")
        offset = 10 * (drawn[title] - (counts[title] - 1) / 2)
        drawn[title] += 1
        if vertical and tail in {"unitigs", "eulertigs"}:
            offset = -offset
        if vertical:
            x1, y1, x2, y2 = node_bounds[tail]
            start_x, start_y = (x1 + x2) / 2 + offset, y2
            x1_head, tip_y, x2_head, _ = node_bounds[head]
            tip_x = (x1_head + x2_head) / 2 + offset
            if bend:
                start_x, start_y = x1, (y1 + y2) / 2
            elif tail == "dedup":
                start_x += -10 if head == "unitigs" else 10
            elif tail == "greedytigs":
                start_x += {"deacon_index": -10, "sshash": 0, "sassy_matches": 10}.get(head, 0)
            if title.startswith("agc->unitigs:"):
                tip_x += 12
            elif title.startswith("dedup->unitigs:") and (
                has_source_bypass or counts["agc->unitigs:n"]
            ):
                tip_x += 12
        else:
            start_y += offset
            tip_y += offset
            if counts["agc->unitigs:format"]:
                if title == "agc->unitigs:format":
                    tip_y += 12
                elif title == "dedup->unitigs:format":
                    tip_y -= 12
            if "deacon_index" in title:
                start_y -= 5
            elif "sassy_matches" in title:
                start_y += 5

        length = hypot(tip_x - start_x, tip_y - start_y)
        dx = (tip_x - start_x) / length
        dy = (tip_y - start_y) / length
        if bend:
            tip_x -= 12
            dx, dy = 0, 1
        base_x, base_y = tip_x - 10 * dx, tip_y - 10 * dy
        left = f"{base_x - 3.5 * dy:.2f},{base_y + 3.5 * dx:.2f}"
        right = f"{base_x + 3.5 * dy:.2f},{base_y - 3.5 * dx:.2f}"
        end = f"{base_x:.2f},{base_y:.2f}"
        if bend:
            radius = 14
            route = (
                f"H{tip_x + radius:.2f} "
                f"Q{tip_x:.2f},{start_y:.2f} {tip_x:.2f},{start_y + radius:.2f} "
                f"V{base_y:.2f}"
            )
        else:
            route = f"L{end}"
        path.set("d", f"M{start_x:.2f},{start_y:.2f} {route}")
        arrow.set("points", f"{left} {tip_x:.2f},{tip_y:.2f} {right} {left}")

        labels = edge.findall(f".//{{{SVG}}}text")
        if bend:
            half_width = max((len(label.text) for label in labels), default=0) * 2.8
            for label in labels:
                label.set("x", f"{tip_x - half_width - 12:.2f}")
        if vertical and labels and dy and not bend:
            stacked_deacon = paired_deacon and "deacon_index" in title
            if title == "hprcv2->agc" or tail in {"agc", "greedytigs"}:
                middle = start_y + (tip_y - start_y) / 2
                current_middle = (
                    float(labels[0].get("y")) + float(labels[-1].get("y"))
                ) / 2 - 4
                for label in labels:
                    label.set("y", f'{float(label.get("y")) + middle - current_middle:.2f}')
            elif "sassy_matches" in title or stacked_deacon:
                shift = -10 if offset <= 0 else (14 if stacked_deacon else 20)
                for label in labels:
                    label.set("y", f'{float(label.get("y")) + shift:.2f}')
            elif tail in {"eulertigs", "unitigs"}:
                position = 0.5
                middle = start_y + (tip_y - start_y) * position
                current_middle = (
                    float(labels[0].get("y")) + float(labels[-1].get("y"))
                ) / 2 - 4
                for label in labels:
                    y = float(label.get("y")) + middle - current_middle
                    label.set("y", f"{y:.2f}")
            elif title.startswith("dedup->unitigs:") and has_source_bypass:
                for label in labels:
                    label.set("y", f'{float(label.get("y")) + 17:.2f}')
            x = float(labels[0].get("x"))
            first_y = float(labels[0].get("y")) - 10
            last_y = float(labels[-1].get("y"))
            arrow_x = [start_x + (y - start_y) * dx / dy for y in (first_y, last_y)]
            half_width = max(len(label.text) for label in labels) * 2.8
            if title.startswith("dedup->unitigs:"):
                label_gap = -6
            elif "deacon_index" in title or "sassy_matches" in title:
                label_gap = 17
            else:
                label_gap = 9
            on_left = offset < 0 or (offset == 0 and x < sum(arrow_x) / 2)
            if title.startswith("dedup->"):
                on_left = dx < 0 and not has_source_bypass
            elif title == "agc->dedup":
                on_left = False
            elif "sassy_matches" in title:
                on_left = False
            elif stacked_deacon:
                on_left = True
            elif "deacon_index" in title:
                on_left = True
            if on_left:
                x = min(arrow_x) - half_width - label_gap
            else:
                x = max(arrow_x) + half_width + label_gap
            if "sassy_matches" in title:
                if offset < 0:
                    sassy_cpu_labels = labels
                elif sassy_cpu_labels:
                    x = max(x, float(sassy_cpu_labels[0].get("x")))
                    for label in sassy_cpu_labels:
                        label.set("x", f"{x:.2f}")
            if stacked_deacon:
                if offset < 0:
                    deacon_first_labels = labels
                elif deacon_first_labels:
                    x = min(x, float(deacon_first_labels[0].get("x")))
                    for label in deacon_first_labels:
                        label.set("x", f"{x:.2f}")
            for label in labels:
                label.set("x", f"{x:.2f}")
        if not vertical and labels and dx:
            x = float(labels[0].get("x"))
            if offset > 0 and "deacon_index" in title:
                x += 34
                for label in labels:
                    label.set("x", f"{x:.2f}")
            y = start_y + (x - start_x) * dy / dx
            width = max(len(label.text) for label in labels) * 6
            clearance = abs(width * dy / dx) / 2
            below = offset > 0 or (dy > 0 and title.startswith("dedup->eulertigs"))
            extra = 0
            if paired_deacon and "sassy_matches" in title:
                below = True
                extra = 10 if offset < 0 else 37
            if below:
                shift = max(0, y + clearance + 14 + extra - float(labels[0].get("y")))
            else:
                shift = min(0, y - clearance - 5 - float(labels[-1].get("y")))
            for label in labels:
                label.set("y", f'{float(label.get("y")) + shift:.2f}')


def render(dot, output, spectrum_k, results_file=None):
    if results_file is None:
        results_file = Path(__file__).with_name("hprcv2.tsv")
    rows = read_results(results_file)
    template = dot.read_text()
    display_source = apply_results(template.replace("@K@", str(spectrum_k)), rows)
    other_k = 63 if spectrum_k == 31 else 31
    companion = apply_results(template.replace("@K@", str(other_k)), rows)
    source = reserve_label_space(display_source, companion)
    vertical = "rankdir=TB" in source
    left_illustrations = {"unitigs", "greedytigs"}

    def with_caption(match):
        node, label, figure = match.groups()
        lines = "<BR/>".join(escape(line) for line in label.split(r"\n"))
        path = escape(str((dot.parent / figure).resolve()), quote=True)
        width = ' WIDTH="204"' if vertical else ""
        box = f'<TD PORT="format" BORDER="1" STYLE="ROUNDED" CELLPADDING="6"{width}>{lines}</TD>'
        caption = (
            f'<TD WIDTH="252" HEIGHT="70" FIXEDSIZE="TRUE" HREF="{SOURCE}">'
            f'<IMG SRC="{path}" SCALE="TRUE"/></TD>'
        )
        if vertical and node.strip() in left_illustrations:
            cells = caption + box
        elif vertical:
            cells = box + caption
        else:
            cells = box + "</TR><TR>" + caption
        group = ""
        if vertical:
            group = 'group="left", ' if node.strip() in left_illustrations else 'group="right", '
        cell_spacing = 16 if vertical else 0
        return (
            f'{node} [shape=plain, {group}label=<<TABLE BORDER="0" CELLBORDER="0" CELLSPACING="{cell_spacing}">'
            f'<TR>{cells}</TR></TABLE>>];'
        )

    illustrated = {match.group(1).strip() for match in FIGURE_NODE.finditer(source)}
    source = FIGURE_NODE.sub(with_caption, source)

    def route_edge(match):
        tail, head = match.groups()
        tail_port = (":format:s" if vertical else ":format") if tail in illustrated else ""
        head_port = (":format:n" if vertical else ":format") if head in illustrated else ""
        if vertical and (tail, head) == ("hprcv2", "unitigs"):
            tail_port = ":w"
        if vertical and head in {"deacon_index", "sassy_matches", "sshash"}:
            head_port = ":n"
        return f"    {tail}{tail_port} -> {head}{head_port} ["

    source = re.sub(r"^    (\w+) -> (\w+) \[", route_edge, source, flags=re.MULTILINE)
    layout = source.replace("splines=line", "splines=spline") if vertical else source
    svg = ET.fromstring(
        subprocess.check_output(["dot", "-Tsvg"], input=layout.encode())
    )
    node_bounds = align_node_boxes(svg) if vertical else {}
    if "splines=line" in source:
        straighten_arrows(svg, vertical, node_bounds)
    if vertical:
        add_background_bands(svg)
    replace_labels(svg, display_source)
    if vertical:
        center_format_labels(svg)
        center_section_gap_labels(svg)
    for parent in svg.iter():
        for image in parent.findall(f"{{{SVG}}}image"):
            figure = ET.parse(image.get(f"{{{XLINK}}}href")).getroot()
            for attribute in ("x", "y", "width", "height"):
                figure.set(attribute, image.get(attribute))
            index = list(parent).index(image)
            parent.remove(image)
            parent.insert(index, figure)
    ET.ElementTree(svg).write(output, encoding="utf-8", xml_declaration=True)


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("output", type=Path)
    parser.add_argument(
        "--dot", type=Path, default=Path(__file__).with_name("hprcv2.dot")
    )
    parser.add_argument("--k", type=int, choices=(31, 63), required=True)
    parser.add_argument("--results", type=Path)
    args = parser.parse_args()
    render(args.dot, args.output, args.k, args.results)
