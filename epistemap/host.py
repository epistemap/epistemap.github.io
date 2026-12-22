"""Tell the page that embeds the app which map is on screen.

The site shows the app in a frame, so the visitor's address bar belongs to the site. The
site listens for this message and puts the selection in its own address, which makes a
refresh, a bookmark, or a copied address return to the same map.
"""

import streamlit as st

_HOST = st.components.v2.component(
    "epistemap_host",
    js=r"""
        export default function ({ data }) {
            if (window.parent === window) return;  // opened directly, not embedded
            try {
                // Delivered only if the embedding page really is the site.
                window.parent.postMessage({ source: "epistemap", query: data.query }, data.site);
            } catch {
                // An unexpected embedding page: nothing to tell it.
            }
        }
    """,
)


def tell_site(site: str, query: str) -> None:
    """query is the part of the shared link after the question mark, or '' for no map."""
    _HOST(key="host-address", data={"site": site, "query": query})
