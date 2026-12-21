"""A small results table: searchable, sortable, with names that link to profiles."""

from collections.abc import Sequence

import streamlit as st

_TABLE = st.components.v2.component(
    "epistemap_table",
    html="""
        <section>
          <div class="bar">
            <div>
              <label for="search"></label>
              <input id="search" type="search" autocomplete="off" spellcheck="false">
            </div>
            <p class="count" role="status"></p>
          </div>
          <div class="table-scroll" tabindex="0" role="region">
            <table>
              <thead><tr></tr></thead>
              <tbody></tbody>
            </table>
          </div>
        </section>
    """,
    css="""
        section {
            --ink: var(--st-text-color, #141414);
            --paper: var(--st-background-color, #ffffff);
            --muted: color-mix(in srgb, var(--ink) 68%, var(--paper));
            --edge: color-mix(in srgb, var(--ink) 50%, var(--paper));
            color: var(--ink);
            font-family: var(--st-font, inherit);
            font-size: .9375rem;
        }
        .bar {
            display: flex;
            flex-wrap: wrap;
            align-items: flex-end;
            justify-content: space-between;
            gap: 8px 16px;
            margin-bottom: 12px;
        }
        .bar > div { flex: 0 1 22rem; min-width: min(100%, 14rem); }
        label { display: block; margin-bottom: 6px; font-size: .875rem; font-weight: 600; }
        input {
            box-sizing: border-box;
            width: 100%;
            height: 2.5rem;
            padding: 0 10px;
            font: inherit;
            font-size: 1rem;
            color: inherit;
            background: var(--paper);
            border: 1px solid var(--edge);
            border-radius: var(--st-base-radius, 4px);
        }
        input:focus { outline: 0; border-color: var(--ink); box-shadow: 0 0 0 1px var(--ink); }
        input::placeholder { color: var(--muted); opacity: 1; }
        .count { margin: 0 0 9px; font-size: .875rem; color: var(--muted); }
        .table-scroll {
            max-height: 30rem;
            overflow: auto;
            border: 1px solid var(--st-border-color, #d6d6d6);
            border-radius: var(--st-base-radius, 4px);
        }
        table {
            width: 100%;
            min-width: 42rem;
            table-layout: fixed;
            border-spacing: 0;
            line-height: 1.4;
            text-align: left;
        }
        th, td {
            padding: 8px 12px;
            border-bottom: 1px solid var(--st-border-color, #d6d6d6);
            overflow-wrap: anywhere;
            vertical-align: top;
        }
        thead th {
            position: sticky;
            top: 0;
            z-index: 2;
            padding: 0;
            background: var(--st-secondary-background-color, #f4f4f4);
            border-bottom-color: var(--edge);
        }
        thead th:first-child { left: 0; z-index: 3; }
        tbody th {
            position: sticky;
            left: 0;
            z-index: 1;
            font-weight: normal;
            background: var(--paper);
        }
        td.number { text-align: right; font-variant-numeric: tabular-nums; }
        td.empty { padding: 20px 12px; color: var(--muted); }
        tbody tr:last-child > * { border-bottom: 0; }
        tbody tr:hover > * { background: var(--st-secondary-background-color, #f4f4f4); }
        button {
            display: flex;
            align-items: center;
            justify-content: space-between;
            gap: 6px;
            width: 100%;
            min-height: 2.5rem;
            text-align: left;
            padding: 8px 12px;
            border: none;
            background: transparent;
            color: inherit;
            font: inherit;
            font-size: .8125rem;
            font-weight: 600;
            letter-spacing: .02em;
            cursor: pointer;
        }
        button.number { flex-direction: row-reverse; text-align: right; }
        button:hover { background: var(--st-border-color, #d6d6d6); }
        button span { color: var(--muted); }
        th[aria-sort] button span { color: var(--ink); }
        button:focus-visible, .table-scroll:focus-visible {
            outline: 2px solid var(--ink);
            outline-offset: -2px;
        }
        a { color: var(--st-link-color, #141414); text-underline-offset: 2px; }
        a:hover { text-decoration-thickness: 2px; }
        a:focus-visible { outline: 2px solid var(--ink); outline-offset: 2px; border-radius: 2px; }
    """,
    js=r"""
        const instances = new WeakMap();
        const collator = new Intl.Collator(undefined, { sensitivity: "base", numeric: true });
        const text = value => Array.isArray(value) ? value[0] : value;

        function searchKey(value) {
            return String(value).normalize("NFKD").replace(/\p{M}/gu, "").toLowerCase();
        }

        export default function ({ parentElement, data }) {
            const section = parentElement.querySelector("section");
            const signature = JSON.stringify(data);
            if (instances.get(section) === signature) return;

            const search = section.querySelector("input");
            const scroller = section.querySelector(".table-scroll");
            const count = section.querySelector(".count");
            const header = section.querySelector("thead tr");
            const body = section.querySelector("tbody");
            const { columns, noun } = data;
            const numeric = columns.map((_, i) =>
                data.rows.some(cells => typeof cells[i] === "number"));
            let sortColumn = columns.indexOf(data.sort_by);
            let direction = -1;

            section.querySelector("label").textContent = `Search ${noun}s`;
            search.placeholder = data.placeholder;
            section.querySelector("table").setAttribute("aria-label", data.caption);
            scroller.setAttribute("aria-label", `${data.caption} (scrollable)`);

            const rows = data.rows.map(cells => {
                const row = document.createElement("tr");
                cells.forEach((value, i) => {
                    const cell = document.createElement(i === 0 ? "th" : "td");
                    if (i === 0) cell.scope = "row";
                    if (numeric[i]) cell.className = "number";
                    const href = Array.isArray(value) ? value[1] : null;
                    if (href && /^https:\/\/openalex\.org\/A[0-9]+$/.test(href)) {
                        const link = document.createElement("a");
                        link.href = href;
                        link.target = "_blank";
                        link.rel = "noopener noreferrer";
                        link.setAttribute(
                            "aria-label", `${text(value)} on OpenAlex (opens in a new tab)`
                        );
                        link.textContent = text(value);
                        cell.append(link);
                    } else {
                        const places = data.decimals[i];
                        cell.textContent = typeof value === "number" && places != null
                            ? value.toFixed(places) : text(value);
                    }
                    row.append(cell);
                });
                return { cells, row, searchText: searchKey(cells.map(text).join(" ")) };
            });

            const headings = columns.map((label, i) => {
                const cell = document.createElement("th");
                cell.scope = "col";
                if (data.widths[i]) cell.style.width = data.widths[i];
                const button = document.createElement("button");
                button.type = "button";
                if (numeric[i]) button.className = "number";
                const arrow = document.createElement("span");
                arrow.setAttribute("aria-hidden", "true");
                button.append(label, arrow);
                button.onclick = () => {
                    direction = sortColumn === i ? -direction : numeric[i] ? -1 : 1;
                    sortColumn = i;
                    render();
                };
                cell.append(button);
                return { cell, arrow };
            });
            header.replaceChildren(...headings.map(({ cell }) => cell));
            const empty = document.createElement("tr");
            const message = empty.insertCell();
            message.className = "empty";
            message.colSpan = columns.length;
            message.textContent = `No ${noun}s match your search.`;

            function render() {
                const query = searchKey(search.value).trim();
                const terms = query ? query.split(/\s+/) : [];
                const shown = rows.filter(({ searchText }) =>
                    terms.every(term => searchText.includes(term)));
                shown.sort((a, b) => {
                    const left = text(a.cells[sortColumn]), right = text(b.cells[sortColumn]);
                    const order = typeof left === "number" ? left - right :
                        collator.compare(left, right);
                    return direction * order;
                });
                body.replaceChildren(...(shown.length ? shown.map(({ row }) => row) : [empty]));
                scroller.scrollTop = 0;
                headings.forEach(({ cell, arrow }, i) => {
                    if (i === sortColumn) {
                        cell.setAttribute(
                            "aria-sort", direction === 1 ? "ascending" : "descending"
                        );
                        arrow.textContent = direction === 1 ? "↑" : "↓";
                    } else {
                        cell.removeAttribute("aria-sort");
                        arrow.textContent = "↕";
                    }
                });
                const total = `${rows.length} ${noun}${rows.length === 1 ? "" : "s"}`;
                count.textContent = query ? `${shown.length} of ${total}` : total;
            }

            search.value = "";
            search.oninput = render;
            render();
            instances.set(section, signature);
        }
    """,
)

Cell = str | int | float | tuple[str, str]


def show_table(
    key: str,
    *,
    caption: str,
    noun: str,
    placeholder: str,
    columns: Sequence[str],
    widths: Sequence[str | None],
    rows: Sequence[Sequence[Cell]],
    sort_by: str,
    scope: str,
    decimals: Sequence[int | None] | None = None,
) -> None:
    """Draw a table. A cell is a value, or (text, profile URL) to make the text a link.

    The table starts sorted by the sort_by column, largest first. scope names the map the
    rows belong to, so a new map resets the search and the sort. decimals gives the places
    to show in each numeric column, where that should be fixed.
    """
    _TABLE(
        key=key,
        width="stretch",
        data={
            "scope": scope,
            "caption": caption,
            "noun": noun,
            "placeholder": placeholder,
            "columns": list(columns),
            "widths": list(widths),
            "rows": [list(row) for row in rows],
            "sort_by": sort_by,
            "decimals": list(decimals or [None] * len(columns)),
        },
    )
