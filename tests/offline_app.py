"""Run the app on made-up data, no key or network needed:
PYTHONPATH=. streamlit run tests/offline_app.py
"""

import runpy
from pathlib import Path

from epistemap import lists
from epistemap.openalex import OpenAlex
from tests import synthetic as syn

AUTHORS = syn.authors()
lists.load_list = syn.lists
OpenAlex.entity = lambda self, i: {"display_name": i}
OpenAlex.authors_at = lambda self, t, i: (len(AUTHORS), AUTHORS)
OpenAlex.authors_worldwide = lambda self, t, n=200: AUTHORS
runpy.run_path(str(Path(__file__).parent.parent / "streamlit_app.py"), run_name="__main__")
