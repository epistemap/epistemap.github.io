"""Browser-only navigation and rendering for a small, precomputed researcher network."""

import networkx as nx
import streamlit as st

from epistemap import network as nw

_MAP = st.components.v2.component(
    "epistemap_network",
    html="""
        <section class="network" aria-label="Researcher network">
          <div class="toolbar">
            <div class="finder">
              <label for="find">Find a researcher</label>
              <div class="find-field">
                <input id="find" type="text" role="combobox" aria-autocomplete="list"
                       aria-expanded="false" aria-controls="found" autocomplete="off"
                       autocapitalize="off" spellcheck="false" placeholder="Type a name">
                <button type="button" class="wipe" aria-label="Clear the search"
                        hidden>×</button>
                <ul class="found" id="found" role="listbox" aria-label="Researchers on this map"
                    hidden></ul>
              </div>
            </div>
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
                 aria-label="Map of researchers connected by similar research interests.
                 Press Tab to reach the researchers, then use the arrow keys to move between
                 them and Enter to select one and list their closest matches. With the map
                 itself focused, the arrow keys move it, and plus, minus and zero zoom. The
                 Researchers and Connections tabs hold the same information as tables.">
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
          <div class="matches" hidden>
            <div class="matches-head">
              <h3 id="matches-title" tabindex="-1"></h3>
              <button type="button" class="clear">Clear</button>
            </div>
            <p class="about"></p>
            <p class="scale">Most similar first. Similarity runs from 0 (nothing in common) to 1
              (the same interests).</p>
            <ol aria-labelledby="matches-title"></ol>
          </div>
          <div class="legend">
            <div class="legend-heading" id="legend-heading">
              Groups with similar interests <span>Select one to highlight it.</span>
            </div>
            <ul aria-labelledby="legend-heading"></ul>
          </div>
          <p class="unseen status" role="status"></p>
        </section>
    """,
    css="""
        .network {
            --ink: var(--st-text-color, #141414);
            --paper: var(--st-background-color, #ffffff);
            --muted: color-mix(in srgb, var(--ink) 68%, var(--paper));
            --rule: var(--st-border-color, #d6d6d6);
            --edge: color-mix(in srgb, var(--ink) 50%, var(--paper));
            --panel: var(--st-secondary-background-color, #f4f4f4);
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
        }
        .finder {
            display: flex;
            flex: 1 1 18rem;
            flex-wrap: wrap;
            align-items: center;
            gap: 6px 10px;
            min-width: 0;
        }
        .finder label { font-weight: 600; }
        .find-field { position: relative; flex: 0 1 16rem; min-width: min(100%, 11rem); }
        .find-field input {
            box-sizing: border-box;
            width: 100%;
            height: 36px;
            padding: 0 38px 0 10px;
            border: 1px solid var(--edge);
            border-radius: var(--st-base-radius, 4px);
            background: var(--paper);
            color: var(--ink);
            font: inherit;
            font-size: 1rem;
        }
        .find-field input:focus {
            outline: 0;
            border-color: var(--ink);
            box-shadow: 0 0 0 1px var(--ink);
        }
        .find-field input::placeholder { color: var(--muted); opacity: 1; }
        .wipe {
            position: absolute;
            top: 3px;
            right: 3px;
            width: 30px;
            height: 30px;
            padding: 0;
            border: 0;
            border-radius: var(--st-base-radius, 4px);
            background: none;
            color: var(--muted);
            font: inherit;
            font-size: 1.25rem;
            line-height: 1;
            cursor: pointer;
        }
        .wipe:hover { color: var(--ink); background: var(--panel); }
        .found {
            position: absolute;
            z-index: 5;
            top: calc(100% + 4px);
            left: 0;
            box-sizing: border-box;
            width: max(100%, 19rem);
            max-width: calc(100vw - 64px);
            max-height: 19rem;
            margin: 0;
            padding: 4px;
            overflow-y: auto;
            list-style: none;
            background: var(--paper);
            border: 1px solid var(--edge);
            border-radius: var(--st-base-radius, 4px);
            box-shadow: 0 8px 24px rgb(0 0 0 / .12);
            font-size: .875rem;
            line-height: 1.35;
        }
        .found[hidden], .matches[hidden], .wipe[hidden] { display: none; }
        .found li { padding: 6px 10px; border-radius: 3px; cursor: pointer; }
        .found li[aria-selected="true"] {
            background: var(--panel);
            box-shadow: inset 2px 0 0 var(--ink);
        }
        .found li.note { color: var(--muted); cursor: default; }
        .found .detail { display: block; font-size: .8125rem; color: var(--muted); }
        .unseen {
            position: absolute;
            width: 1px;
            height: 1px;
            margin: -1px;
            overflow: hidden;
            clip-path: inset(50%);
            white-space: nowrap;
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
        .controls button:hover, .clear:hover { background: var(--panel); }
        .controls button:disabled { opacity: .46; cursor: default; }
        button:focus-visible, svg:focus-visible {
            outline: 2px solid var(--ink);
            outline-offset: -3px;
        }
        .plot { position: relative; height: clamp(340px, 64dvh, 680px); overflow: hidden; }
        svg { display: block; cursor: grab; touch-action: pan-y pinch-zoom; user-select: none; }
        svg.dragging, svg.dragging .node { cursor: grabbing; }
        .edges, .group-edges, .neighbors { fill: none; pointer-events: none; }
        .edges { stroke: color-mix(in srgb, var(--ink) 28%, var(--paper)); opacity: .8; }
        .group-edges { stroke: var(--muted); stroke-width: 1px; }
        .group-edges.strong { stroke: var(--ink); stroke-width: 1.25px; }
        .neighbors { stroke: var(--ink); stroke-width: 1.5px; }
        .node { cursor: pointer; outline: none; }
        .node-hit { fill: transparent; r: calc(max(12px, var(--radius)) / var(--scale)); }
        .node-dot {
            r: calc((var(--radius) + 1px) / var(--scale));
            stroke: var(--paper);
            stroke-width: 2px;
            vector-effect: non-scaling-stroke;
        }
        .node:hover .node-dot, .node:focus-visible .node-dot, .node.active .node-dot {
            stroke: var(--ink);
        }
        .node:focus-visible .node-dot, .node.picked .node-dot { stroke-width: 3px; }
        .node.picked .node-dot { stroke: var(--ink); }
        .lit .edges { opacity: .25; }
        .lit .node.dim { opacity: .16; }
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
        .matches { padding: 12px 16px 14px; border-top: 1px solid var(--rule); font-size: .875rem; }
        .matches-head {
            display: flex;
            align-items: center;
            justify-content: space-between;
            gap: 12px;
        }
        .matches h3 { margin: 0; font: 600 .9375rem/1.3 var(--st-font, inherit); outline: none; }
        .clear {
            flex: none;
            min-height: 30px;
            padding: 2px 12px;
            border: 1px solid var(--rule);
            border-radius: var(--st-button-radius, 4px);
            background: var(--paper);
            color: var(--ink);
            font: inherit;
            cursor: pointer;
        }
        .about, .scale { margin: 4px 0 0; color: var(--muted); overflow-wrap: anywhere; }
        .about a { color: var(--ink); text-underline-offset: .15em; }
        .matches ol { display: grid; gap: 2px; margin: 10px 0 0; padding: 0; list-style: none; }
        .matches li {
            display: grid;
            grid-template-columns: minmax(0, 15rem) 2.75rem minmax(0, 1fr);
            align-items: baseline;
            gap: 0 12px;
        }
        .where { display: block; font-size: .8125rem; color: var(--muted); }
        .matches li button {
            justify-self: start;
            min-height: 28px;
            margin-left: -6px;
            padding: 3px 6px;
            border: 0;
            border-radius: var(--st-base-radius, 4px);
            background: none;
            color: var(--ink);
            font: inherit;
            text-align: left;
            text-decoration: underline;
            text-decoration-thickness: 1px;
            text-underline-offset: .15em;
            overflow-wrap: anywhere;
            cursor: pointer;
        }
        .matches li button:hover { text-decoration-thickness: 2px; }
        .score { font-variant-numeric: tabular-nums; }
        .why { color: var(--muted); overflow-wrap: anywhere; }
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
        .legend button:hover { background: var(--panel); }
        .legend button[aria-pressed="true"] {
            background: var(--panel);
            box-shadow: inset 0 0 0 1px var(--ink);
        }
        .legend button span:last-child { overflow-wrap: anywhere; }
        .swatch { display: inline-block; flex: 0 0 10px; height: 10px; border-radius: 50%; }
        @media (max-width: 600px) {
            .plot { height: clamp(320px, 95vw, 480px); }
            .toolbar { padding-top: 8px; }
            .find-field { flex-basis: 100%; }
            .legend-heading span { display: block; margin: 2px 0 0; }
            .matches li { grid-template-columns: minmax(0, 1fr) auto; }
            .why { grid-column: 1 / -1; margin-bottom: 6px; }
        }
    """,
    js=r"""
        const instances = new WeakMap();
        const svgNS = "http://www.w3.org/2000/svg";
        const clamp = (n, low, high) => Math.min(high, Math.max(low, n));
        const byName = new Intl.Collator(undefined, { numeric: true, sensitivity: "base" });
        // "Müller" is found by "muller": compare without accents or capitals.
        const fold = text => text.normalize("NFD").replace(/[\u0300-\u036f]/g, "").toLowerCase();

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
            const records = new Map(
                data.nodes.map(node => [node.id, { ...node, lines: [], ties: [] }])
            );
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
                a.ties.push({ other: b, weight, shared });
                b.ties.push({ other: a, weight, shared });
            }
            for (const node of records.values()) {
                node.near = new Set(node.ties.map(({ other }) => other));
            }
            // Name each match's institution only where the map spans more than one.
            const mixed = new Set(data.nodes.map(node => node.affiliations)).size > 1;
            edges.replaceChildren(...Array.from(paths, ([width, lines]) =>
                svgElement("path", {
                    d: lines.join(" "), "stroke-width": width,
                    "vector-effect": "non-scaling-stroke",
                })
            ));

            let lit = null;  // the colour of the highlighted group, if any
            let person = null;  // or the one researcher picked in the search box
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
                button.onclick = () => {
                    fill("");
                    show(lit === color ? null : color, null);
                };
                item.append(button);
                return { item, button, color };
            });
            legend.replaceChildren(...keys.map(({ item }) => item));

            // Highlight one group, or one researcher with their connections, or nothing.
            function show(color, who) {
                lit = color;
                person = who;
                svg.classList.toggle("lit", lit !== null || person !== null);
                for (const key of keys) {
                    key.button.setAttribute("aria-pressed", String(key.color === lit));
                }
                for (const node of records.values()) {
                    const kept = person ? node === person || person.near.has(node)
                        : lit === null || node.color === lit;
                    node.link.classList.toggle("dim", !kept);
                    node.link.classList.toggle("picked", node === person);
                    node.link.setAttribute("aria-pressed", String(node === person));
                }
                const lines = person ? person.lines : segments
                    .filter(({ a, b }) => lit !== null && a.color === lit && b.color === lit)
                    .map(edge => edge.line);
                if (lines.length) groupEdges.setAttribute("d", lines.join(" "));
                else groupEdges.removeAttribute("d");
                groupEdges.classList.toggle("strong", person !== null);
                listMatches();
            }

            // The picked researcher's connections, most similar first, under the map.
            const panel = parentElement.querySelector(".matches");
            const panelTitle = panel.querySelector("h3");
            const about = panel.querySelector(".about");
            const matchList = panel.querySelector("ol");
            function listMatches() {
                panel.hidden = !person;
                if (!person) {
                    matchList.replaceChildren();
                    return;
                }
                panelTitle.textContent = `Closest matches for ${person.name}`;
                const count = person.works === 1 ? "publication" : "publications";
                about.replaceChildren([
                    person.affiliations,
                    `${person.works} ${count} on your topics`,
                    `Group: ${person.community}`,
                ].filter(Boolean).join(" · "));
                if (/^A[0-9]+$/.test(person.id)) {
                    const page = document.createElement("a");
                    page.href = `https://openalex.org/${person.id}`;
                    page.target = "_blank";
                    page.rel = "noopener noreferrer";
                    page.textContent = "OpenAlex page";
                    page.setAttribute(
                        "aria-label", `OpenAlex page for ${person.name} (opens in a new tab)`
                    );
                    about.append(" · ", page);
                }
                const ties = [...person.ties].sort((one, two) => two.weight - one.weight);
                matchList.replaceChildren(...ties.map(({ other, weight, shared }) => {
                    const row = document.createElement("li");
                    const name = document.createElement("button");
                    name.type = "button";
                    name.textContent = other.name;
                    name.onclick = () => {
                        choose(other);
                        panelTitle.focus();  // the list was redrawn: land on its new heading
                    };
                    const who = document.createElement("div");
                    who.append(name);
                    if (mixed && other.affiliations) {
                        const where = document.createElement("span");
                        where.className = "where";
                        where.textContent = other.affiliations;
                        who.append(where);
                    }
                    const score = document.createElement("span");
                    score.className = "score";
                    const word = document.createElement("span");
                    word.className = "unseen";
                    word.textContent = "Similarity ";
                    score.append(word, weight.toFixed(2));
                    const why = document.createElement("span");
                    why.className = "why";
                    why.textContent = shared;
                    row.append(who, score, why);
                    return row;
                }));
            }
            panel.querySelector(".clear").onclick = () => {
                clear();
                find.focus();
            };

            // Find a researcher by name among those on the map; nothing leaves the browser.
            const find = parentElement.querySelector("#find");
            const found = parentElement.querySelector(".found");
            const wipe = parentElement.querySelector(".wipe");
            const status = parentElement.querySelector(".status");
            const people = Array.from(records.values(), node => ({ node, key: fold(node.name) }));
            let hits = [], marked = -1;

            function say(text) {
                status.textContent = "";
                requestAnimationFrame(() => { status.textContent = text; });
            }

            // The box always names the highlighted researcher, or holds a search in progress.
            function fill(text) {
                find.value = text;
                wipe.hidden = !text;
            }

            // Back to the full map.
            function clear() {
                closeFound();
                fill("");
                if (person || lit !== null) {
                    show(null, null);
                    say("Highlight cleared. The full map is showing.");
                }
            }

            function closeFound() {
                found.hidden = true;
                marked = -1;
                find.setAttribute("aria-expanded", "false");
                find.removeAttribute("aria-activedescendant");
            }

            function mark(index) {
                const items = found.querySelectorAll('[role="option"]');
                marked = items.length ? (index + items.length) % items.length : -1;
                items.forEach((item, i) => {
                    item.setAttribute("aria-selected", String(i === marked));
                });
                if (items[marked]) {
                    find.setAttribute("aria-activedescendant", items[marked].id);
                    items[marked].scrollIntoView({ block: "nearest" });
                } else {
                    find.removeAttribute("aria-activedescendant");
                }
            }

            function search() {
                const terms = fold(find.value).split(/\s+/).filter(Boolean);
                if (!terms.length) {
                    closeFound();
                    return;
                }
                // Names that start with the text first, then names with a word that does.
                const rank = key => key.startsWith(terms[0]) ? 0
                    : key.split(" ").some(word => word.startsWith(terms[0])) ? 1 : 2;
                const all = people.filter(({ key }) => terms.every(term => key.includes(term)));
                hits = all
                    .sort((one, two) => rank(one.key) - rank(two.key)
                        || byName.compare(one.node.name, two.node.name))
                    .slice(0, 8)
                    .map(({ node }) => node);
                const rows = hits.map((node, i) => {
                    const row = document.createElement("li");
                    row.id = `found-${i}`;
                    row.setAttribute("role", "option");
                    const name = document.createElement("span");
                    name.textContent = node.name;
                    row.append(name);
                    if (node.affiliations) {
                        const detail = document.createElement("span");
                        detail.className = "detail";
                        detail.textContent = node.affiliations;
                        row.append(detail);
                    }
                    row.onclick = () => pick(node);
                    row.onpointermove = () => marked !== i && mark(i);
                    return row;
                });
                if (!rows.length) {
                    const note = document.createElement("li");
                    note.className = "note";
                    note.setAttribute("role", "presentation");
                    note.textContent = "No one on this map has that name.";
                    rows.push(note);
                    say(note.textContent);
                } else {
                    const more = all.length > hits.length ? ` of ${all.length}` : "";
                    say(`${hits.length}${more} ${all.length === 1 ? "match" : "matches"}`);
                }
                found.replaceChildren(...rows);
                found.scrollTop = 0;
                found.hidden = false;
                find.setAttribute("aria-expanded", "true");
                mark(hits.length ? 0 : -1);
            }

            function pick(node) {
                closeFound();
                choose(node);
            }

            function choose(node) {
                fill(node.name);
                show(null, node);
                reach(node);
                const [x, y] = locate(node);
                if (x < 24 || x > width - 24 || y < 24 || y > height - 24) {
                    dx += width / 2 - x;
                    dy += height / 2 - y;
                    paint();
                }
                const ties = node.ties.length;
                say(`${node.name} is highlighted. ${ties} ${ties === 1 ? "connection is"
                    : "connections are"} listed below the map.`);
            }

            fill("");
            closeFound();
            find.oninput = () => {
                wipe.hidden = !find.value;
                // Editing or deleting the name lets go of that researcher.
                const released = person && find.value !== person.name;
                if (released) show(null, null);
                search();
                if (released && !find.value.trim()) {
                    say("Highlight cleared. The full map is showing.");
                }
            };
            find.onblur = closeFound;
            wipe.onmousedown = event => event.preventDefault();  // keep the cursor in the box
            wipe.onclick = () => {
                clear();
                find.focus();
            };
            found.onmousedown = event => event.preventDefault();  // keep the cursor in the box
            find.onkeydown = event => {
                const { key } = event;
                if (key === "ArrowDown" || key === "ArrowUp") {
                    event.preventDefault();
                    if (found.hidden) search();
                    else mark(marked + (key === "ArrowDown" ? 1 : -1));
                } else if (key === "Enter") {
                    if (!found.hidden && hits[marked]) {
                        event.preventDefault();
                        pick(hits[marked]);
                    }
                } else if (key === "Escape") {
                    if (!found.hidden) {
                        event.stopPropagation();
                        closeFound();
                    } else if (find.value || person) {
                        clear();
                    }
                }
            };

            const xs = data.nodes.map(({ x }) => x);
            const ys = data.nodes.map(({ y }) => y);
            const xMin = Math.min(...xs), xMax = Math.max(...xs);
            const yMin = Math.min(...ys), yMax = Math.max(...ys);
            const centerX = (xMin + xMax) / 2, centerY = (yMin + yMax) / 2;
            const maxSpan = Math.max(xMax - xMin, yMax - yMin, 1);
            let width = 0, height = 0, fitScale = 1, zoom = 1, dx = 0, dy = 0;
            let pointer = null, dragged = false, activeNode = null, activeEdge = null;
            let touch = false;  // whether the last press came from a finger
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
                const count = node.works === 1 ? "publication" : "publications";
                tipDetails.textContent = [
                    node.affiliations,
                    `${node.works} ${count} on your topics`,
                    `Group: ${node.community}`,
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
                    const score = `Similarity ${nearest.weight.toFixed(2)} out of 1`;
                    tipDetails.textContent = nearest.shared ? `${nearest.shared}\n${score}` : score;
                    neighbors.setAttribute("d", nearest.line);
                    tip.hidden = false;
                }
                positionTip(x, y);
            }

            nodes.replaceChildren(...Array.from(records.values(), node => {
                const count = node.works === 1 ? "publication" : "publications";
                const ties = node.lines.length === 1 ? "connection" : "connections";
                const link = svgElement("g", {
                    class: "node",
                    role: "button",
                    "aria-pressed": "false",
                    "aria-label": [
                        node.affiliations ? `${node.name}, ${node.affiliations}` : node.name,
                        `${node.works} ${count} on your topics`,
                        `Group: ${node.community}`,
                        `${node.lines.length} ${ties}`,
                    ].join(". "),
                    tabindex: "-1",
                });
                node.link = link;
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
                    if (event.pointerType !== "touch" && activeNode === node) hideTip();
                };
                link.onclick = () => {
                    if (dragged) return;  // the end of a drag is not a choice
                    if (touch) hideTip();  // the list under the map names the dot a finger chose
                    toggle(node);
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

            // Selecting a researcher highlights them; selecting them again lets go.
            function toggle(node) {
                if (person === node) clear();
                else choose(node);
            }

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
                touch = event.pointerType === "touch";
                if (!event.isPrimary || event.button !== 0) return;
                cancelAnimationFrame(hoverFrame);
                dragged = false;
                pointer = { id: event.pointerId, x: event.clientX, y: event.clientY, dx, dy };
            });
            bind(svg, "pointermove", event => {
                if (!pointer) {
                    cancelAnimationFrame(hoverFrame);
                    if (!event.buttons && event.pointerType !== "touch"
                        && !event.target.closest(".node")) {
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
                if (dragged || event.target.closest(".node")) return;
                if (touch) {
                    hideTip();
                    hoverEdge(event.clientX, event.clientY);
                }
                // A click on empty space, not on a line, brings back the full map.
                if (!activeEdge && (person || lit !== null)) clear();
            });
            bind(svg, "keydown", event => {
                if (event.ctrlKey || event.metaKey || event.altKey) return;
                const { key } = event;
                const zooms = { "+": 1.35, "=": 1.35, "-": 1 / 1.35, "_": 1 / 1.35 };
                const arrow = { ArrowLeft: [-1, 0], ArrowRight: [1, 0],
                    ArrowUp: [0, -1], ArrowDown: [0, 1] }[key];
                const onNode = event.target.closest(".node");
                if (onNode && (key === "Enter" || key === " ")) {
                    event.preventDefault();
                    toggle(current);
                } else if (zooms[key] || key === "0") {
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
            show(null, null);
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
        label = "Other groups" if node["color"] == nw.OTHER_COLOR else node["community_label"]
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
