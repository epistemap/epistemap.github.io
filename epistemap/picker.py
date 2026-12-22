"""A search field that collects several picks: type, choose a suggestion, see it as a chip.

The browser only draws. Each query goes to Python, which searches the shipped lists and
sends suggestions back, so a list of any size never travels to the browser.
"""

from __future__ import annotations

from collections.abc import Callable, Container

import streamlit as st

MAX_QUERY = 80  # characters of a query that reach the search

_PICKER = st.components.v2.component(
    "epistemap_picker",
    html="""
        <div class="picker">
          <label id="label" for="input"></label>
          <div class="field">
            <ul class="chips" hidden></ul>
            <input id="input" type="text" role="combobox" aria-autocomplete="list"
                   aria-expanded="false" aria-controls="options" aria-describedby="hint"
                   autocomplete="off" autocapitalize="off" spellcheck="false"
                   enterkeyhint="search" maxlength="80">
          </div>
          <p class="hint" id="hint"></p>
          <ul class="options" id="options" role="listbox" aria-labelledby="label" popover="manual">
          </ul>
          <p class="status" role="status"></p>
        </div>
    """,
    css="""
        .picker {
            --ink: var(--st-text-color, #141414);
            --paper: var(--st-background-color, #ffffff);
            --muted: color-mix(in srgb, var(--ink) 68%, var(--paper));
            --edge: color-mix(in srgb, var(--ink) 50%, var(--paper));
            position: relative;
            color: var(--ink);
            font-family: var(--st-font, inherit);
            font-size: 1rem;
            line-height: 1.4;
        }
        label { display: block; margin-bottom: 6px; font-size: .875rem; font-weight: 600; }
        .field {
            display: flex;
            flex-wrap: wrap;
            align-items: center;
            gap: 6px;
            min-height: 2.75rem;
            max-height: 13rem;
            overflow-y: auto;
            box-sizing: border-box;
            padding: 5px 8px;
            background: var(--paper);
            border: 1px solid var(--edge);
            border-radius: var(--st-base-radius, 4px);
            cursor: text;
        }
        .field:focus-within { border-color: var(--ink); box-shadow: 0 0 0 1px var(--ink); }
        .chips { display: contents; margin: 0; padding: 0; list-style: none; }
        .chips[hidden] { display: none; }
        .chips li {
            display: inline-flex;
            align-items: center;
            max-width: 100%;
            padding-left: 9px;
            font-size: .875rem;
            background: var(--st-secondary-background-color, #f4f4f4);
            border: 1px solid var(--st-border-color, #d6d6d6);
            border-radius: var(--st-base-radius, 4px);
            cursor: default;
        }
        .chips span { padding-block: 3px; overflow-wrap: anywhere; }
        .chips button {
            flex: none;
            display: grid;
            place-items: center;
            width: 26px;
            height: 26px;
            margin-left: 2px;
            padding: 0;
            border: 0;
            border-radius: var(--st-base-radius, 4px);
            background: none;
            color: var(--muted);
            font: inherit;
            font-size: 1.05rem;
            line-height: 1;
            cursor: pointer;
        }
        .chips button:hover { color: var(--ink); background: var(--st-border-color, #d6d6d6); }
        .chips button:focus-visible { outline: 2px solid var(--ink); outline-offset: -2px; }
        input {
            flex: 1 1 9rem;
            min-width: 0;
            height: 1.875rem;
            padding: 0 2px;
            border: 0;
            outline: 0;
            background: none;
            color: inherit;
            font: inherit;
        }
        input::placeholder { color: var(--muted); opacity: 1; }
        .hint { margin: 6px 0 0; font-size: .8125rem; color: var(--muted); }
        .options {
            position: fixed;
            inset: auto;
            box-sizing: border-box;
            margin: 0;
            padding: 4px;
            overflow-y: auto;
            list-style: none;
            color: var(--ink);
            background: var(--paper);
            border: 1px solid var(--edge);
            border-radius: var(--st-base-radius, 4px);
            box-shadow: 0 8px 24px rgb(0 0 0 / .12);
            font-family: var(--st-font, inherit);
            font-size: .9375rem;
            line-height: 1.35;
        }
        .options.inline { position: absolute; z-index: 20; left: 0; right: 0; max-height: 20rem; }
        .options.inline[hidden] { display: none; }
        .options li {
            padding: 7px 10px;
            border-radius: calc(var(--st-base-radius, 4px) - 1px);
            cursor: pointer;
        }
        .options li[aria-selected="true"] {
            background: var(--st-secondary-background-color, #f4f4f4);
            box-shadow: inset 2px 0 0 var(--ink);
        }
        .options li.note { color: var(--muted); cursor: default; }
        .options .detail { display: block; font-size: .8125rem; color: var(--muted); }
        .status {
            position: absolute;
            width: 1px;
            height: 1px;
            margin: -1px;
            overflow: hidden;
            clip-path: inset(50%);
            white-space: nowrap;
        }
        @media (forced-colors: active) {
            .options li[aria-selected="true"] {
                outline: 2px solid Highlight;
                outline-offset: -2px;
            }
        }
    """,
    js=r"""
        const instances = new WeakMap();

        export default function ({ parentElement, data, setStateValue, setTriggerValue }) {
            const root = parentElement.querySelector(".picker");
            const label = root.querySelector("label");
            const field = root.querySelector(".field");
            const chips = root.querySelector(".chips");
            const input = root.querySelector("input");
            const hint = root.querySelector(".hint");
            const list = root.querySelector(".options");
            const status = root.querySelector(".status");

            let state = instances.get(root);
            if (!state) {
                const floats = typeof list.showPopover === "function";
                if (!floats) {
                    list.removeAttribute("popover");
                    list.classList.add("inline");
                    list.hidden = true;
                }
                state = { floats, open: false, active: -1, timer: 0, shown: null, chipKey: null,
                    events: new AbortController() };
                instances.set(root, state);
                const follow = () => state.open && place();
                const options = { signal: state.events.signal, capture: true, passive: true };
                window.addEventListener("scroll", follow, options);
                window.addEventListener("resize", follow, options);
            }
            state.data = data;

            function say(text) {
                status.textContent = "";
                requestAnimationFrame(() => { status.textContent = text; });
            }

            function place() {
                if (!state.floats) return;
                const box = field.getBoundingClientRect();
                const below = window.innerHeight - box.bottom - 12;
                const above = box.top - 12;
                const up = below < 200 && above > below;
                list.style.left = `${box.left}px`;
                list.style.width = `${box.width}px`;
                list.style.maxHeight = `${Math.max(120, Math.min(340, up ? above : below))}px`;
                list.style.top = up ? "auto" : `${box.bottom + 4}px`;
                list.style.bottom = up ? `${window.innerHeight - box.top + 4}px` : "auto";
            }

            function close() {
                if (!state.open) return;
                state.open = false;
                state.active = -1;
                if (state.floats) list.hidePopover();
                else list.hidden = true;
                input.setAttribute("aria-expanded", "false");
                input.removeAttribute("aria-activedescendant");
            }

            function open() {
                if (state.open) return;
                state.open = true;
                if (state.floats) list.showPopover();
                else list.hidden = false;
                input.setAttribute("aria-expanded", "true");
                place();
            }

            function activate(index) {
                const items = list.querySelectorAll('[role="option"]');
                state.active = items.length ? (index + items.length) % items.length : -1;
                items.forEach((item, i) => {
                    item.setAttribute("aria-selected", String(i === state.active));
                });
                const current = items[state.active];
                if (current) {
                    input.setAttribute("aria-activedescendant", current.id);
                    current.scrollIntoView({ block: "nearest" });
                } else {
                    input.removeAttribute("aria-activedescendant");
                }
            }

            function pick(option) {
                setTriggerValue("picked", option.id);
                input.value = "";
                close();
                say(`${option.name} added`);
            }

            function remove(item) {
                setTriggerValue("removed", item.id);
                say(`${item.label} removed`);
                input.focus();
            }

            // Draw the suggestions for the text now in the box, if these are the ones.
            function suggest() {
                const { options, query, min_chars: least, full } = state.data;
                const text = input.value;
                if (full || !text.trim() || root.getRootNode().activeElement !== input) {
                    close();
                    return;
                }
                if (query !== text) return;  // an answer to older text: wait for the next one
                const shownKey = JSON.stringify([query, options]);
                if (state.shown !== shownKey) {
                    state.shown = shownKey;
                    const rows = options.map((option, i) => {
                        const row = document.createElement("li");
                        row.id = `option-${i}`;
                        row.setAttribute("role", "option");
                        const name = document.createElement("span");
                        name.textContent = option.name;
                        row.append(name);
                        if (option.detail) {
                            const detail = document.createElement("span");
                            detail.className = "detail";
                            detail.textContent = option.detail;
                            row.append(detail);
                        }
                        row.onclick = () => pick(option);
                        row.onpointermove = () => state.active !== i && activate(i);
                        return row;
                    });
                    if (!rows.length) {
                        const note = document.createElement("li");
                        note.className = "note";
                        note.setAttribute("role", "presentation");
                        note.textContent = text.trim().length < least
                            ? "Keep typing to search."
                            : "No matches. Try another word or spelling.";
                        rows.push(note);
                        say(note.textContent);
                    } else {
                        say(`${options.length} suggestion${options.length === 1 ? "" : "s"}`);
                    }
                    list.replaceChildren(...rows);
                    list.scrollTop = 0;
                    state.active = -1;
                    if (options.length) activate(0);
                }
                open();
                place();
            }

            label.textContent = data.label;
            hint.textContent = data.full ? data.full_text : data.hint;
            input.placeholder = data.full ? "" : data.chosen.length ? data.more : data.placeholder;
            input.readOnly = data.full;
            chips.setAttribute("aria-label", data.chosen_label);

            const chipKey = JSON.stringify(data.chosen);
            if (state.chipKey !== chipKey) {
                state.chipKey = chipKey;
                chips.hidden = !data.chosen.length;
                chips.replaceChildren(...data.chosen.map(item => {
                    const chip = document.createElement("li");
                    const name = document.createElement("span");
                    name.textContent = item.label;
                    const button = document.createElement("button");
                    button.type = "button";
                    button.setAttribute("aria-label", `Remove ${item.label}`);
                    button.title = "Remove";
                    button.textContent = "×";
                    button.onclick = () => remove(item);
                    chip.append(name, button);
                    return chip;
                }));
            }

            field.onclick = event => {
                if (event.target === field) input.focus();
            };
            list.onmousedown = event => event.preventDefault();  // keep the cursor in the box
            input.oninput = () => {
                clearTimeout(state.timer);
                if (!input.value.trim()) {
                    close();
                    return;
                }
                state.timer = setTimeout(() => {
                    if (state.data.query === input.value) suggest();
                    else setStateValue("query", input.value);
                }, 160);
            };
            input.onfocus = suggest;
            input.onblur = close;
            input.onkeydown = event => {
                const { key } = event;
                if (key === "ArrowDown" || key === "ArrowUp") {
                    event.preventDefault();
                    if (!state.open) suggest();
                    else activate(state.active + (key === "ArrowDown" ? 1 : -1));
                } else if (key === "Enter") {
                    const option = state.open && state.data.query === input.value
                        ? state.data.options[state.active] : null;
                    if (option) {
                        event.preventDefault();
                        pick(option);
                    }
                } else if (key === "Escape") {
                    if (state.open) {
                        event.stopPropagation();
                        close();
                    } else if (input.value) {
                        input.value = "";
                    }
                } else if (key === "Backspace" && !input.value && state.data.chosen.length) {
                    remove(state.data.chosen.at(-1));
                }
            };

            suggest();
            return () => {
                clearTimeout(state.timer);
                state.events.abort();
                close();
                instances.delete(root);
            };
        }
    """,
)


def updated(
    chosen: list[str],
    *,
    picked: object = None,
    removed: object = None,
    allowed: Container[str],
    limit: int,
) -> list[str]:
    """The picks after one event from the browser, which is never trusted to follow the rules."""
    picks = [c for c in chosen if c != removed]
    if isinstance(picked, str) and picked in allowed and picked not in picks and len(picks) < limit:
        picks.append(picked)
    return picks


def _ignore() -> None:
    """Declares a value the browser may send; the caller reads it from the result."""


def picker(
    key: str,
    *,
    label: str,
    hint: str,
    placeholder: str,
    noun: str,
    chosen: list[tuple[str, str]],
    search: Callable[[str], list[tuple[str, str]]],
    limit: int,
    min_chars: int = 1,
) -> tuple[object, object]:
    """Draw one picker. Returns (picked id, removed id); each is None unless it just happened.

    chosen is [(id, label)]. search(text) returns [(label, id)], as Finder.find does.
    """
    state = st.session_state.get(key) or {}
    query = str(state.get("query") or "")[:MAX_QUERY]
    full = len(chosen) >= limit
    options = []
    if query.strip() and not full:
        for text, option_id in search(query):
            name, _, detail = text.partition(" · ")
            options.append({"id": option_id, "name": name, "detail": detail})
    result = _PICKER(
        key=key,
        width="stretch",
        data={
            "label": label,
            "hint": hint,
            "placeholder": placeholder,
            "more": f"Add another {noun}",
            "full": full,
            "full_text": f"{limit} of {limit} {noun}s selected. Remove one to add another.",
            "chosen_label": f"Selected {noun}s",
            "chosen": [{"id": i, "label": text} for i, text in chosen],
            "options": options,
            "query": query,
            "min_chars": min_chars,
        },
        on_query_change=_ignore,
        on_picked_change=_ignore,
        on_removed_change=_ignore,
    )
    return result.picked, result.removed
