"""A small results table with separate display names and profile URLs."""

import pandas as pd
import streamlit as st

_RESEARCHERS = st.components.v2.component(
    "epistemap_researchers",
    html="""
        <section>
          <label for="researcher-search">Search researchers</label>
          <input id="researcher-search" type="search" placeholder="Name, affiliation, or community"
                 autocomplete="off">
          <div class="table-scroll" tabindex="0" role="region" aria-label="Researcher table">
            <table aria-label="Researchers shown on the map">
              <thead><tr></tr></thead>
              <tbody></tbody>
            </table>
          </div>
          <p class="search-status" role="status"></p>
        </section>
    """,
    css="""
        section { color: var(--st-text-color, #212121); font-size: .9375rem; }
        label { display: block; font-size: .875rem; font-weight: 600; margin-bottom: 4px; }
        input {
            box-sizing: border-box;
            width: min(100%, 22rem);
            margin-bottom: 12px;
            padding: 8px 10px;
            min-height: 38px;
            font: inherit;
            font-size: 1rem;
            color: inherit;
            background: var(--st-background-color, #fbfbfb);
            border: 1px solid var(--st-border-color, #d4d4d4);
            border-radius: var(--st-base-radius, 6px);
        }
        input::placeholder { color: #626262; }
        .table-scroll {
            max-height: 25rem;
            overflow: auto;
            border: 1px solid var(--st-border-color, #d4d4d4);
            border-radius: var(--st-base-radius, 6px);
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
            padding: 7px 10px;
            border-bottom: 1px solid var(--st-border-color-light, #e5e5e5);
            overflow-wrap: anywhere;
            vertical-align: top;
        }
        thead th {
            position: sticky;
            top: 0;
            z-index: 2;
            padding: 0;
            background: var(--st-secondary-background-color, #f1f1f1);
        }
        thead th:first-child { width: 11rem; left: 0; z-index: 3; }
        thead th:nth-child(2) { width: 12rem; }
        thead th:nth-child(3) { width: 7rem; }
        tbody th {
            position: sticky;
            left: 0;
            z-index: 1;
            font-weight: normal;
            background: var(--st-background-color, #fbfbfb);
        }
        td:nth-child(3) { text-align: right; font-variant-numeric: tabular-nums; }
        tbody tr:last-child > * { border-bottom: 0; }
        button {
            display: flex;
            align-items: center;
            justify-content: space-between;
            gap: 5px;
            width: 100%;
            min-height: 38px;
            text-align: left;
            padding: 7px 10px;
            border: none;
            background: transparent;
            color: inherit;
            font: inherit;
            font-weight: 600;
            cursor: pointer;
        }
        button:hover { background: var(--st-border-color-light, #e5e5e5); }
        button span { color: #565656; }
        button:focus-visible, .table-scroll:focus-visible {
            outline: 2px solid currentColor;
            outline-offset: -2px;
        }
        a { color: var(--st-link-color, #404040); text-underline-offset: 2px; }
        .search-status { margin: 6px 0 0; font-size: .875rem; }
        .search-status:empty { margin: 0; }
    """,
    js=r"""
        const instances = new WeakMap();
        const collator = new Intl.Collator(undefined, { sensitivity: "base", numeric: true });

        function searchKey(text) {
            return text.normalize("NFKD").replace(/\p{M}/gu, "").toLowerCase();
        }

        export default function ({ parentElement, data }) {
            const section = parentElement.querySelector("section");
            const signature = JSON.stringify(data);
            const previous = instances.get(section);
            if (previous?.signature === signature) return;

            const search = section.querySelector("input");
            const scroller = section.querySelector(".table-scroll");
            const status = section.querySelector(".search-status");
            const header = section.querySelector("thead tr");
            const body = section.querySelector("tbody");
            let sortColumn = data.columns.indexOf("Works on topics");
            let direction = -1;

            const rows = data.rows.map(({ cells, profile }) => {
                const row = document.createElement("tr");
                cells.forEach((value, i) => {
                    const cell = document.createElement(i === 0 ? "th" : "td");
                    if (i === 0) cell.scope = "row";
                    if (i === 0 && /^https:\/\/openalex\.org\/A[0-9]+$/.test(profile)) {
                        const link = document.createElement("a");
                        link.href = profile;
                        link.target = "_blank";
                        link.rel = "noopener noreferrer";
                        link.setAttribute(
                            "aria-label", value + " on OpenAlex (opens in a new tab)"
                        );
                        link.textContent = value;
                        cell.append(link);
                    } else {
                        cell.textContent = value;
                    }
                    row.append(cell);
                });
                return { cells, row, searchText: searchKey(cells.join(" ")) };
            });

            const headings = data.columns.map((label, i) => {
                const cell = document.createElement("th");
                cell.scope = "col";
                const button = document.createElement("button");
                button.type = "button";
                const arrow = document.createElement("span");
                arrow.setAttribute("aria-hidden", "true");
                button.append(label, arrow);
                button.onclick = () => {
                    direction = sortColumn === i ? -direction : 1;
                    sortColumn = i;
                    render();
                };
                cell.append(button);
                return { cell, arrow };
            });
            header.replaceChildren(...headings.map(({ cell }) => cell));
            const empty = document.createElement("tr");
            const message = empty.insertCell();
            message.colSpan = data.columns.length;
            message.textContent = "No researchers match your search.";

            function render() {
                const query = searchKey(search.value).trim();
                const terms = query ? query.split(/\s+/) : [];
                const shown = rows.filter(({ searchText }) =>
                    terms.every(term => searchText.includes(term)));
                shown.sort((a, b) => {
                    const left = a.cells[sortColumn], right = b.cells[sortColumn];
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
                status.textContent = query ?
                    shown.length + " of " + rows.length + " researchers" : "";
            }

            search.value = "";
            search.oninput = render;
            render();
            instances.set(section, { signature });
        }
    """,
)


def show_researchers(table: pd.DataFrame, profiles: pd.Series, scope: str) -> None:
    """Keep the text used to display, search, and sort independent of the link target."""
    rows = [
        {"cells": cells, "profile": profile}
        for cells, profile in zip(table.itertuples(index=False, name=None), profiles, strict=True)
    ]
    _RESEARCHERS(
        key="researcher-table",
        width="stretch",
        data={"scope": scope, "columns": list(table), "rows": rows},
    )
