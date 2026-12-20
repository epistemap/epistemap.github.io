"""Browser-only navigation and rendering for a small, precomputed researcher network."""

import networkx as nx
import streamlit as st

from epistemap import network as nw

_MAP = st.components.v2.component(
    "epistemap_network",
    html="""
        <section class="network" aria-label="Researcher network">
          <div class="toolbar">
            <span>Select a dot for its profile. Hover over or tap a line for shared topics.</span>
            <div class="controls" role="group" aria-label="Map controls">
              <button type="button" data-zoom="out" aria-label="Zoom out">−</button>
              <button type="button" data-zoom="in" aria-label="Zoom in">+</button>
              <button type="button" data-zoom="reset" title="Fit network to view">Fit</button>
            </div>
          </div>
          <div class="plot">
            <svg width="100%" height="100%" role="group" tabindex="0"
                 aria-label="Researchers linked by similarity in their other research topics.
                 Tab to researcher profiles. Use the arrow keys to pan and the zoom controls
                 to change scale.">
              <g class="layout">
                <g class="edges" aria-hidden="true"></g>
                <path class="neighbors" aria-hidden="true" vector-effect="non-scaling-stroke"/>
                <g class="nodes"></g>
              </g>
            </svg>
            <div class="tooltip" hidden aria-hidden="true">
              <strong></strong><span></span>
            </div>
          </div>
          <div class="legend">
            <div class="legend-heading">Research communities</div>
            <ul aria-label="Node colors by research community"></ul>
          </div>
        </section>
    """,
    css="""
        .network {
            color: var(--st-text-color, #232323);
            background: var(--st-background-color, white);
            border: 1px solid var(--st-border-color, #d6d6d6);
            border-radius: var(--st-base-radius, 6px);
        }
        .toolbar {
            display: flex;
            align-items: center;
            justify-content: space-between;
            flex-wrap: wrap;
            gap: 8px 16px;
            padding: 10px 14px;
            font-size: .8125rem;
        }
        .controls { display: flex; gap: 4px; }
        .controls button {
            min-width: 40px;
            min-height: 36px;
            padding: 0 8px;
            border: 1px solid var(--st-border-color, #d6d6d6);
            border-radius: var(--st-button-radius, 5px);
            background: var(--st-background-color, white);
            color: inherit;
            font: inherit;
            font-weight: 600;
            cursor: pointer;
        }
        .controls button:not([data-zoom="reset"]) { font-size: 1.125rem; }
        .controls button:hover { background: var(--st-secondary-background-color, #f5f5f5); }
        .controls button:disabled { opacity: .46; cursor: default; }
        .controls button:focus-visible, svg:focus-visible {
            outline: 2px solid currentColor;
            outline-offset: -3px;
        }
        .plot { position: relative; height: clamp(320px, 60dvh, 620px); overflow: hidden; }
        svg { display: block; cursor: grab; touch-action: pan-y pinch-zoom; user-select: none; }
        svg.dragging, svg.dragging a { cursor: grabbing; }
        .edges, .neighbors { fill: none; pointer-events: none; }
        .edges { stroke: #b6b6b6; opacity: .68; }
        .neighbors { stroke: #737373; stroke-width: 1.4px; }
        .nodes a { cursor: pointer; outline: none; }
        .node-hit { fill: transparent; r: calc(max(10px, var(--radius)) / var(--scale)); }
        .node-dot {
            r: calc(var(--radius) / var(--scale));
            stroke: var(--st-background-color, white);
            stroke-width: 1.25px;
            vector-effect: non-scaling-stroke;
        }
        .nodes a:hover .node-dot, .nodes a:focus-visible .node-dot {
            stroke: var(--st-text-color, #232323);
            stroke-width: 2px;
        }
        .tooltip {
            position: absolute;
            max-width: min(250px, calc(100% - 16px));
            padding: 8px 10px;
            border-radius: 6px;
            background: var(--st-text-color, #232323);
            color: var(--st-background-color, white);
            pointer-events: none;
            overflow-wrap: anywhere;
            font-size: .8125rem;
            line-height: 1.35;
        }
        .tooltip span { display: block; margin-top: 2px; font-size: .75rem; white-space: pre-line; }
        .legend {
            padding: 12px 14px 14px;
            border-top: 1px solid var(--st-border-color-light, #e5e5e5);
            font-size: .8125rem;
        }
        .legend-heading { font-weight: 600; margin-bottom: 6px; }
        .legend ul {
            display: flex; flex-wrap: wrap; gap: 6px 20px; margin: 0; padding: 0; list-style: none;
        }
        .legend li { display: flex; align-items: baseline; gap: 7px; min-width: 0; }
        .legend li span:last-child { overflow-wrap: anywhere; }
        .swatch { display: inline-block; flex: 0 0 9px; height: 9px; border-radius: 50%; }
        @media (max-width: 600px) {
            .plot { height: clamp(310px, 95vw, 460px); }
            .toolbar { padding-block: 8px; }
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

            legend.replaceChildren(...data.legend.map(({ color, label }) => {
                const item = document.createElement("li");
                const swatch = document.createElement("span");
                swatch.className = "swatch";
                swatch.style.backgroundColor = color;
                const text = document.createElement("span");
                text.textContent = label;
                item.append(swatch, text);
                return item;
            }));

            const xs = data.nodes.map(({ x }) => x);
            const ys = data.nodes.map(({ y }) => y);
            const xMin = Math.min(...xs), xMax = Math.max(...xs);
            const yMin = Math.min(...ys), yMax = Math.max(...ys);
            const centerX = (xMin + xMax) / 2, centerY = (yMin + yMax) / 2;
            const maxSpan = Math.max(xMax - xMin, yMax - yMin, 1);
            let width = 0, height = 0, fitScale = 1, zoom = 1, dx = 0, dy = 0;
            let pointer = null, dragged = false, activeNode = null, activeEdge = null;
            let hoverFrame = 0;

            function locate(node) {
                return [
                    width / 2 + dx + (node.x - centerX) * fitScale * zoom,
                    height / 2 + dy + (node.y - centerY) * fitScale * zoom,
                ];
            }

            function hideTip() {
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
                activeEdge = null;
                activeNode = node;
                tipTitle.textContent = node.name;
                const works = node.works === 1 ? "work" : "works";
                tipDetails.textContent = `${node.works} ${works} on selected topics`;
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
                const link = svgElement("a", {
                    "aria-label": `${node.name}, ${node.community}. OpenAlex profile (new tab)`,
                    target: "_blank",
                    rel: "noopener noreferrer",
                });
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
                link.onpointerleave = () => {
                    if (activeNode === node) hideTip();
                };
                link.onfocus = () => {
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

            function paint() {
                const scale = fitScale * zoom;
                layout.style.setProperty("--scale", scale);
                layout.setAttribute("transform", `translate(${width / 2 + dx},${height / 2 + dy}) `
                    + `scale(${scale}) translate(${-centerX},${-centerY})`);
                if (activeNode) positionTip(...locate(activeNode), activeNode.radius);
                else if (activeEdge) hideTip();
            }

            function zoomTo(next) {
                const ratio = next / zoom;
                dx *= ratio;
                dy *= ratio;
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
                    if (button.dataset.zoom === "reset") {
                        fit();
                    } else {
                        const factor = button.dataset.zoom === "in" ? 1.35 : 1 / 1.35;
                        zoomTo(clamp(zoom * factor, 0.5, 8));
                    }
                });
            }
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
                    hoverEdge(event.clientX, event.clientY);
                }
            });
            bind(svg, "keydown", event => {
                const offsets = { ArrowLeft: [40, 0], ArrowRight: [-40, 0],
                    ArrowUp: [0, 40], ArrowDown: [0, -40] }[event.key];
                if (!offsets) return;
                event.preventDefault();
                dx += offsets[0];
                dy += offsets[1];
                hideTip();
                paint();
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
