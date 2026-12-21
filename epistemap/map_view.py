"""Browser-only navigation and rendering for a small, precomputed researcher network."""

import networkx as nx
import streamlit as st

from epistemap import network as nw

_MAP = st.components.v2.component(
    "epistemap_network",
    html="""
        <section class="network" aria-label="Researcher network">
          <div class="toolbar">
            <span class="hint"></span>
            <div class="controls" role="group" aria-label="Map controls">
              <button type="button" data-zoom="out" aria-label="Zoom out"
                      title="Zoom out (−)">−</button>
              <button type="button" data-zoom="in" aria-label="Zoom in"
                      title="Zoom in (+)">+</button>
              <button type="button" data-zoom="reset"
                      title="Fit the network to the view (0)">Fit</button>
            </div>
          </div>
          <div class="plot">
            <svg width="100%" height="100%" role="group" tabindex="0"
                 aria-label="Network of researchers linked by similar research interests.
                 Press Tab to reach the researchers, then use the arrow keys to move between
                 them and Enter to open a profile. With the map itself focused, the arrow keys
                 pan, and plus, minus and zero zoom. The Researchers and Links tabs hold the
                 same information as tables.">
              <g class="layout">
                <g class="edges" aria-hidden="true"></g>
                <path class="group-edges" aria-hidden="true" vector-effect="non-scaling-stroke"/>
                <path class="neighbors" aria-hidden="true" vector-effect="non-scaling-stroke"/>
                <g class="nodes"></g>
              </g>
            </svg>
            <div class="tooltip" hidden aria-hidden="true">
              <strong></strong><span></span>
            </div>
          </div>
          <div class="legend">
            <div class="legend-heading" id="legend-heading">
              Research communities <span>Select one to highlight it.</span>
            </div>
            <ul aria-labelledby="legend-heading"></ul>
          </div>
        </section>
    """,
    css="""
        .network {
            --ink: var(--st-text-color, #141414);
            --paper: var(--st-background-color, #ffffff);
            --muted: color-mix(in srgb, var(--ink) 68%, var(--paper));
            --rule: var(--st-border-color, #d6d6d6);
            color: var(--ink);
            background: var(--paper);
            border: 1px solid var(--rule);
            border-radius: var(--st-base-radius, 4px);
            font-family: var(--st-font, inherit);
        }
        .toolbar {
            display: flex;
            align-items: center;
            justify-content: space-between;
            flex-wrap: wrap;
            gap: 8px 16px;
            padding: 10px 12px 10px 16px;
            border-bottom: 1px solid var(--rule);
            font-size: .8125rem;
            color: var(--muted);
        }
        .controls { display: flex; gap: 4px; }
        .controls button {
            min-width: 40px;
            min-height: 36px;
            padding: 0 10px;
            border: 1px solid var(--rule);
            border-radius: var(--st-button-radius, 4px);
            background: var(--paper);
            color: var(--ink);
            font: inherit;
            font-weight: 600;
            cursor: pointer;
        }
        .controls button:not([data-zoom="reset"]) { font-size: 1.125rem; }
        .controls button:hover { background: var(--st-secondary-background-color, #f4f4f4); }
        .controls button:disabled { opacity: .46; cursor: default; }
        button:focus-visible, svg:focus-visible {
            outline: 2px solid var(--ink);
            outline-offset: -3px;
        }
        .plot { position: relative; height: clamp(340px, 64dvh, 680px); overflow: hidden; }
        svg { display: block; cursor: grab; touch-action: pan-y pinch-zoom; user-select: none; }
        svg.dragging, svg.dragging a { cursor: grabbing; }
        .edges, .group-edges, .neighbors { fill: none; pointer-events: none; }
        .edges { stroke: color-mix(in srgb, var(--ink) 28%, var(--paper)); opacity: .8; }
        .group-edges { stroke: var(--muted); stroke-width: 1px; }
        .neighbors { stroke: var(--ink); stroke-width: 1.5px; }
        .nodes a { cursor: pointer; outline: none; }
        .node-hit { fill: transparent; r: calc(max(12px, var(--radius)) / var(--scale)); }
        .node-dot {
            r: calc((var(--radius) + 1px) / var(--scale));
            stroke: var(--paper);
            stroke-width: 2px;
            vector-effect: non-scaling-stroke;
        }
        .nodes a:hover .node-dot, .nodes a:focus-visible .node-dot, .nodes a.active .node-dot {
            stroke: var(--ink);
        }
        .nodes a:focus-visible .node-dot { stroke-width: 3px; }
        .lit .edges { opacity: .25; }
        .lit .nodes a.dim { opacity: .16; }
        .tooltip {
            position: absolute;
            max-width: min(280px, calc(100% - 16px));
            padding: 8px 10px;
            border-radius: var(--st-base-radius, 4px);
            background: var(--ink);
            color: var(--paper);
            pointer-events: none;
            overflow-wrap: anywhere;
            font-size: .8125rem;
            line-height: 1.4;
        }
        .tooltip span { display: block; margin-top: 2px; font-size: .75rem; white-space: pre-line; }
        .legend { padding: 12px 16px 14px; border-top: 1px solid var(--rule); font-size: .8125rem; }
        .legend-heading { font-weight: 600; margin-bottom: 6px; }
        .legend-heading span { font-weight: 400; color: var(--muted); margin-left: 6px; }
        .legend ul {
            display: flex; flex-wrap: wrap; gap: 2px 8px; margin: 0 -8px; padding: 0;
            list-style: none;
        }
        .legend li { min-width: 0; }
        .legend button {
            display: flex;
            align-items: baseline;
            gap: 8px;
            min-height: 28px;
            padding: 4px 8px;
            border: 0;
            border-radius: var(--st-base-radius, 4px);
            background: none;
            color: inherit;
            font: inherit;
            text-align: left;
            cursor: pointer;
        }
        .legend button:hover { background: var(--st-secondary-background-color, #f4f4f4); }
        .legend button[aria-pressed="true"] {
            background: var(--st-secondary-background-color, #f4f4f4);
            box-shadow: inset 0 0 0 1px var(--ink);
        }
        .legend button span:last-child { overflow-wrap: anywhere; }
        .swatch { display: inline-block; flex: 0 0 10px; height: 10px; border-radius: 50%; }
        @media (max-width: 600px) {
            .plot { height: clamp(320px, 95vw, 480px); }
            .toolbar { padding-block: 8px; }
            .legend-heading span { display: block; margin: 2px 0 0; }
        }
    """,
    js=r"""
        const instances = new WeakMap();
        const svgNS = "http://www.w3.org/2000/svg";
        const clamp = (n, low, high) => Math.min(high, Math.max(low, n));

        function svgElement(tag, attributes = {}) {
            const element = document.createElementNS(svgNS, tag);
            for (const [name, value] of Object.entries(attributes)) {
                element.setAttribute(name, value);
            }
            return element;
        }

        export default function ({ parentElement, data }) {
            const svg = parentElement.querySelector("svg");
            const signature = JSON.stringify(data);
            const previous = instances.get(svg);
            if (previous?.signature === signature) return previous.dispose;
            previous?.dispose();

            const layout = svg.querySelector(".layout");
            const edges = svg.querySelector(".edges");
            const nodes = svg.querySelector(".nodes");
            const neighbors = svg.querySelector(".neighbors");
            const tip = parentElement.querySelector(".tooltip");
            const tipTitle = tip.querySelector("strong");
            const tipDetails = tip.querySelector("span");
            const legend = parentElement.querySelector(".legend ul");
            const controls = [...parentElement.querySelectorAll("[data-zoom]")];
            const groupEdges = svg.querySelector(".group-edges");
            parentElement.querySelector(".hint").textContent = matchMedia("(hover: none)").matches
                ? "Tap a dot or a line for details. Tap a dot again to open its OpenAlex profile."
                : "Hover over a dot or a line for details. Select a dot to open its OpenAlex "
                    + "profile.";
            const records = new Map(data.nodes.map(node => [node.id, { ...node, lines: [] }]));
            const paths = new Map();
            const segments = [];
            for (const [source, target, weight, summary] of data.edges) {
                const a = records.get(source);
                const b = records.get(target);
                const shared = data.edge_labels[summary];
                const line = `M${a.x},${a.y}L${b.x},${b.y}`;
                // Keep hit testing separate from the batched SVG paths.
                const vx = b.x - a.x, vy = b.y - a.y;
                segments.push({ a, b, weight, shared, line, vx, vy, length2: vx * vx + vy * vy });
                // Batch edges of similar strength into a single path.
                const width = Math.round((0.55 + weight * 0.8) * 4) / 4;
                if (!paths.has(width)) paths.set(width, []);
                paths.get(width).push(line);
                a.lines.push(line);
                b.lines.push(line);
            }
            edges.replaceChildren(...Array.from(paths, ([width, lines]) =>
                svgElement("path", {
                    d: lines.join(" "), "stroke-width": width,
                    "vector-effect": "non-scaling-stroke",
                })
            ));

            let lit = null;  // the colour of the highlighted community, if any
            const keys = data.legend.map(({ color, label }) => {
                const item = document.createElement("li");
                const button = document.createElement("button");
                button.type = "button";
                button.setAttribute("aria-pressed", "false");
                const swatch = document.createElement("span");
                swatch.className = "swatch";
                swatch.style.backgroundColor = color;
                const text = document.createElement("span");
                text.textContent = label;
                button.append(swatch, text);
                button.onclick = () => highlight(lit === color ? null : color);
                item.append(button);
                return { item, button, color };
            });
            legend.replaceChildren(...keys.map(({ item }) => item));

            function highlight(color) {
                lit = color;
                svg.classList.toggle("lit", lit !== null);
                for (const key of keys) {
                    key.button.setAttribute("aria-pressed", String(key.color === lit));
                }
                for (const node of records.values()) {
                    node.link.classList.toggle("dim", lit !== null && node.color !== lit);
                }
                const inside = segments.filter(({ a, b }) => a.color === lit && b.color === lit);
                if (inside.length) groupEdges.setAttribute("d", inside.map(e => e.line).join(" "));
                else groupEdges.removeAttribute("d");
            }

            const xs = data.nodes.map(({ x }) => x);
            const ys = data.nodes.map(({ y }) => y);
            const xMin = Math.min(...xs), xMax = Math.max(...xs);
            const yMin = Math.min(...ys), yMax = Math.max(...ys);
            const centerX = (xMin + xMax) / 2, centerY = (yMin + yMax) / 2;
            const maxSpan = Math.max(xMax - xMin, yMax - yMin, 1);
            let width = 0, height = 0, fitScale = 1, zoom = 1, dx = 0, dy = 0;
            let pointer = null, dragged = false, activeNode = null, activeEdge = null;
            let current = null;  // the one researcher that Tab reaches
            let hoverFrame = 0;

            function locate(node) {
                return [
                    width / 2 + dx + (node.x - centerX) * fitScale * zoom,
                    height / 2 + dy + (node.y - centerY) * fitScale * zoom,
                ];
            }

            function hideTip() {
                activeNode?.link.classList.remove("active");
                activeNode = activeEdge = null;
                tip.hidden = true;
                neighbors.removeAttribute("d");
            }

            function positionTip(x, y, radius = 0) {
                if (x < 0 || x > width || y < 0 || y > height) {
                    hideTip();
                    return;
                }
                const tipX = clamp(x - tip.offsetWidth / 2, 8, width - tip.offsetWidth - 8);
                const above = y - radius - tip.offsetHeight - 8;
                const below = y + radius + 8;
                const tipY = clamp(above >= 8 ? above : below, 8, height - tip.offsetHeight - 8);
                tip.style.left = `${Math.round(tipX)}px`;
                tip.style.top = `${Math.round(tipY)}px`;
            }

            function showTip(node) {
                if (dragged && pointer) return;
                hideTip();
                activeNode = node;
                node.link.classList.add("active");
                tipTitle.textContent = node.name;
                const works = node.works === 1 ? "work" : "works";
                tipDetails.textContent = [
                    node.affiliations,
                    `${node.works} ${works} on selected topics`,
                    `Community: ${node.community}`,
                ].filter(Boolean).join("\n");
                neighbors.setAttribute("d", node.lines.join(" "));
                tip.hidden = false;
                positionTip(...locate(node), node.radius);
            }

            function hoverEdge(clientX, clientY) {
                if (activeNode) return;
                const rect = svg.getBoundingClientRect();
                const x = clientX - rect.left, y = clientY - rect.top;
                const scale = fitScale * zoom;
                const gx = centerX + (x - width / 2 - dx) / scale;
                const gy = centerY + (y - height / 2 - dy) / scale;
                let nearest = null, best = (6 / scale) ** 2;
                for (const edge of segments) {
                    const px = gx - edge.a.x, py = gy - edge.a.y;
                    const t = clamp((px * edge.vx + py * edge.vy) / (edge.length2 || 1), 0, 1);
                    const distance = (px - t * edge.vx) ** 2 + (py - t * edge.vy) ** 2;
                    if (distance < best) {
                        nearest = edge;
                        best = distance;
                    }
                }
                if (!nearest) {
                    if (activeEdge) hideTip();
                    return;
                }
                if (activeEdge !== nearest) {
                    activeEdge = nearest;
                    tipTitle.textContent = `${nearest.a.name} ↔ ${nearest.b.name}`;
                    const score = `Topic similarity ${nearest.weight.toFixed(2)} out of 1`;
                    tipDetails.textContent = nearest.shared ? `${nearest.shared}\n${score}` : score;
                    neighbors.setAttribute("d", nearest.line);
                    tip.hidden = false;
                }
                positionTip(x, y);
            }

            nodes.replaceChildren(...Array.from(records.values(), node => {
                const works = node.works === 1 ? "work" : "works";
                const links = node.lines.length === 1 ? "link" : "links";
                const link = svgElement("a", {
                    "aria-label": [
                        node.affiliations ? `${node.name}, ${node.affiliations}` : node.name,
                        `${node.works} ${works} on the selected topics`,
                        `Community: ${node.community}`,
                        `${node.lines.length} ${links}`,
                        "Opens the OpenAlex profile in a new tab",
                    ].join(". "),
                    target: "_blank",
                    rel: "noopener noreferrer",
                    tabindex: "-1",
                });
                node.link = link;
                if (/^A[0-9]+$/.test(node.id)) {
                    link.setAttribute("href", `https://openalex.org/${node.id}`);
                }
                link.style.setProperty("--radius", `${node.radius}px`);
                link.append(
                    svgElement("circle", { cx: node.x, cy: node.y, class: "node-hit" }),
                    svgElement("circle", {
                        cx: node.x, cy: node.y, class: "node-dot", fill: node.color,
                    }),
                );
                link.onpointerenter = event => {
                    if (event.pointerType !== "touch") showTip(node);
                };
                link.onpointerleave = event => {
                    // A lifted finger also "leaves"; its tooltip stays for the second tap.
                    if (event.pointerType !== "touch" && activeNode === node) hideTip();
                };
                link.onclick = event => {
                    // A finger cannot hover: the first tap names the dot, the second opens it.
                    if (event.pointerType === "touch" && activeNode !== node) {
                        event.preventDefault();
                        showTip(node);
                    }
                };
                link.onfocus = () => {
                    reach(node);
                    if (link.matches(":focus-visible")) {
                        const [x, y] = locate(node);
                        if (x < 0 || x > width || y < 0 || y > height) {
                            dx += width / 2 - x;
                            dy += height / 2 - y;
                            paint();
                        }
                        showTip(node);
                    }
                };
                link.onblur = () => {
                    if (activeNode === node) hideTip();
                };
                return link;
            }));

            function reach(node) {
                current?.link.setAttribute("tabindex", "-1");
                current = node;
                node.link.setAttribute("tabindex", "0");
            }
            reach(records.values().next().value);

            // The nearest researcher in the direction of an arrow key.
            function neighbour(from, [ux, uy]) {
                const [fx, fy] = locate(from);
                let best = null, least = Infinity;
                for (const node of records.values()) {
                    if (node === from || node.link.classList.contains("dim")) continue;
                    const [x, y] = locate(node);
                    const along = (x - fx) * ux + (y - fy) * uy;
                    if (along <= 0) continue;
                    const across = Math.abs((x - fx) * uy - (y - fy) * ux);
                    const cost = along + 2.5 * across;
                    if (cost < least) {
                        best = node;
                        least = cost;
                    }
                }
                return best;
            }

            function paint() {
                const scale = fitScale * zoom;
                layout.style.setProperty("--scale", scale);
                layout.setAttribute("transform", `translate(${width / 2 + dx},${height / 2 + dy}) `
                    + `scale(${scale}) translate(${-centerX},${-centerY})`);
                if (activeNode) positionTip(...locate(activeNode), activeNode.radius);
                else if (activeEdge) hideTip();
            }

            // Zoom about a point given from the centre of the plot; the centre by default.
            function zoomTo(next, px = 0, py = 0) {
                const ratio = next / zoom;
                dx = px - (px - dx) * ratio;
                dy = py - (py - dy) * ratio;
                zoom = next;
                for (const control of controls) {
                    control.disabled = (control.dataset.zoom === "in" && zoom === 8)
                        || (control.dataset.zoom === "out" && zoom === 0.5);
                }
                hideTip();
                paint();
            }

            function fit() {
                dx = dy = 0;
                zoomTo(1);
            }

            const observer = new ResizeObserver(([entry]) => {
                ({ width, height } = entry.contentRect);
                if (!width || !height) return;
                fitScale = Math.min(
                    Math.max(1, width - 48) / Math.max(xMax - xMin, maxSpan * 0.06),
                    Math.max(1, height - 44) / Math.max(yMax - yMin, maxSpan * 0.06),
                );
                paint();
            });
            observer.observe(svg);
            const events = new AbortController();
            const options = { signal: events.signal };
            const bind = (element, type, listener) => {
                element.addEventListener(type, listener, options);
            };
            for (const button of controls) {
                bind(button, "click", () => {
                    if (button.dataset.zoom === "reset") fit();
                    else step(button.dataset.zoom === "in" ? 1.35 : 1 / 1.35);
                });
            }
            function step(factor, px, py) {
                zoomTo(clamp(zoom * factor, 0.5, 8), px, py);
            }
            // Ctrl or ⌘ with the wheel (a trackpad pinch) zooms; a plain wheel scrolls the page.
            svg.addEventListener("wheel", event => {
                if (!event.ctrlKey && !event.metaKey) return;
                event.preventDefault();
                const rect = svg.getBoundingClientRect();
                step(Math.exp(-event.deltaY * (event.deltaMode ? 0.05 : 0.01)),
                    event.clientX - rect.left - width / 2, event.clientY - rect.top - height / 2);
            }, { signal: events.signal, passive: false });
            bind(svg, "pointerdown", event => {
                if (!event.isPrimary || event.button !== 0) return;
                cancelAnimationFrame(hoverFrame);
                dragged = false;
                pointer = { id: event.pointerId, x: event.clientX, y: event.clientY, dx, dy };
            });
            bind(svg, "pointermove", event => {
                if (!pointer) {
                    cancelAnimationFrame(hoverFrame);
                    if (!event.buttons && event.pointerType !== "touch"
                        && !event.target.closest(".nodes a")) {
                        const { clientX, clientY } = event;
                        hoverFrame = requestAnimationFrame(() => hoverEdge(clientX, clientY));
                    }
                    return;
                }
                if (event.pointerId !== pointer?.id) return;
                const x = event.clientX - pointer.x, y = event.clientY - pointer.y;
                if (!dragged && Math.hypot(x, y) < 5) return;
                if (!dragged) {
                    dragged = true;
                    svg.setPointerCapture(event.pointerId);
                    svg.classList.add("dragging");
                    hideTip();
                }
                dx = pointer.dx + x;
                dy = pointer.dy + y;
                paint();
            });
            const release = event => {
                if (event.pointerId !== pointer?.id) return;
                pointer = null;
                svg.classList.remove("dragging");
            };
            bind(svg, "pointerup", release);
            bind(svg, "pointercancel", release);
            bind(svg, "pointerleave", event => {
                cancelAnimationFrame(hoverFrame);
                if (activeEdge) hideTip();
                if (!dragged) release(event);
            });
            bind(svg, "dragstart", event => event.preventDefault());
            bind(svg, "click", event => {
                if (dragged && event.detail) event.preventDefault();
                else if (event.pointerType === "touch" && !event.target.closest(".nodes a")) {
                    hideTip();
                    hoverEdge(event.clientX, event.clientY);
                }
            });
            bind(svg, "keydown", event => {
                if (event.ctrlKey || event.metaKey || event.altKey) return;
                const { key } = event;
                const zooms = { "+": 1.35, "=": 1.35, "-": 1 / 1.35, "_": 1 / 1.35 };
                const arrow = { ArrowLeft: [-1, 0], ArrowRight: [1, 0],
                    ArrowUp: [0, -1], ArrowDown: [0, 1] }[key];
                const onNode = event.target.closest(".nodes a");
                if (zooms[key] || key === "0") {
                    event.preventDefault();
                    if (key === "0") fit();
                    else step(zooms[key]);
                    if (onNode) showTip(current);
                } else if (onNode && (arrow || key === "Home" || key === "End")) {
                    event.preventDefault();
                    const all = [...records.values()];
                    const next = arrow ? neighbour(current, arrow)
                        : all.at(key === "Home" ? 0 : -1);
                    next?.link.focus();
                } else if (arrow) {  // the map itself has the focus: move it under the viewer
                    event.preventDefault();
                    dx -= arrow[0] * 40;
                    dy -= arrow[1] * 40;
                    hideTip();
                    paint();
                }
            });
            fit();
            const dispose = () => {
                cancelAnimationFrame(hoverFrame);
                observer.disconnect();
                events.abort();
                instances.delete(svg);
            };
            instances.set(svg, { signature, dispose });
            return dispose;
        }
    """,
)


def show_network(graph: nx.Graph, scope: str) -> None:
    """Send only coordinates, links, and the labels the graph actually displays."""
    nodes = []
    legend = {}
    for author_id, node in graph.nodes(data=True):
        nodes.append(
            {
                "id": author_id,
                "name": node["label"],
                "x": round(node["x"], 4),
                "y": round(-node["y"], 4),
                "radius": round(3 + 0.55 * node["size"], 2),
                "color": node["color"],
                "community": node["community_label"],
                "affiliations": node["affiliations"],
                "works": node["works_on_theme"],
            }
        )
        label = "Other communities" if node["color"] == nw.OTHER_COLOR else node["community_label"]
        legend[node["color"]] = (node["community"], label)
    colors = [
        {"color": color, "label": label}
        for color, (_, label) in sorted(legend.items(), key=lambda entry: entry[1][0])
    ]
    edge_labels: dict[str, int] = {}
    edges = []
    for source, target, edge in graph.edges(data=True):
        label = edge["shared"].replace("; ", " · ")
        label_index = edge_labels.setdefault(label, len(edge_labels))
        edges.append((source, target, edge["weight"], label_index))
    _MAP(
        key="researcher-network",
        width="stretch",
        data={
            "scope": scope,
            "nodes": nodes,
            "edges": edges,
            "edge_labels": list(edge_labels),
            "legend": colors,
        },
    )
