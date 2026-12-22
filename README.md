# epistemap.github.io
Network maps of knowledge clusters

Epistemap helps you find researchers who share your interests. Pick a topic to see who works on
it, worldwide or at selected institutions. Connections show similarities in their other topics.
Each researcher’s name in the tables links to their OpenAlex page.

- [Website](https://epistemap.github.io/)
- [App on Railway](https://epistemap.up.railway.app/), which the website embeds

## Run locally

Use Python 3.12–3.14. Python 3.13 matches CI.

```bash
python3 -m venv .venv
source .venv/bin/activate
python -m pip install -r requirements.txt pytest ruff
ruff check . && ruff format --check . && pytest -q
```

Run the demo with synthetic data from the repository root.

```bash
PYTHONPATH=. streamlit run tests/offline_app.py
```

The [offline example map](http://localhost:8501/?topics=T11147&inst=I1) shows 30 fictional
researchers. It runs without a key.

Search for topics and any institutions to include (several of each are allowed), then select
**Build map**, or start from one of the examples on the first screen. Select a dot to open that
researcher’s OpenAlex page. Point at a line to see the shared interests and similarity score, or
select a group in the legend to highlight it. Type a name in **Find a researcher on this map** to
highlight one person and list their closest matches. With the keyboard, Tab reaches the map, the
arrow keys move between researchers, and `+`, `-` and `0` zoom and fit. **Researchers** lists the
people on the map and **Connections** lists every line; each tab has a search box, sortable
columns, and a CSV download with OpenAlex IDs. **Share** gives a link to the map. On the website,
the address bar holds the same link.

For live maps, obtain a key from [OpenAlex API settings](https://openalex.org/settings/api). In
`.streamlit/secrets.toml`, set `OPENALEX_API_KEY` as shown in the
[secrets template](.streamlit/secrets.toml.example). Git ignores the local secrets file. The app
also reads an `OPENALEX_API_KEY` environment variable when the secrets file has no key. If the
lists are absent, generate them using the notebook below.

```bash
streamlit run streamlit_app.py
```

## Updating the lists

Every few months, open [the list-update notebook](notebooks/update_lists.ipynb) in VS Code, select
the repository's virtual environment, install `ipykernel` if prompted, and run all cells. The
notebook reports added, removed, and renamed entries, plus the OpenAlex cost. A refresh currently
uses about 700 list calls at 200 rows per page, or about $0.07 of API usage.

For a headless refresh, run these commands from the activated environment. The executed notebook
with its output is written to `/tmp/epistemap-notebook`.

```bash
python -m pip install nbconvert ipykernel
python -m ipykernel install --sys-prefix --name epistemap
python -m nbconvert --to notebook --execute --ExecutePreprocessor.kernel_name=epistemap \
  --ExecutePreprocessor.timeout=900 notebooks/update_lists.ipynb --output-dir /tmp/epistemap-notebook
```

Read the notebook's report, run `pytest -q`, and commit `data/topics.csv`, `data/institutions.csv`,
and `data/lists.json` together. Clear the notebook's outputs if you ran it interactively. The
author-scope recordings under `tests/fixtures/` are for local verification.

## Deploy

1. Generate the OpenAlex lists and push the verified app, site, and lists to `main`. The privacy
   page sends removal requests to this repository's GitHub issues, so keep issues enabled and
   watch them. Confirm the legal basis, the privacy notice, and the removal process with the
   university privacy officer before the public beta.
2. In [Railway](https://railway.com/), deploy a service from `epistemap/epistemap.github.io`,
   branch `main`. Under the service's Variables, add `STREAMLIT_SECRETS_TOML` holding the contents
   of a secrets file: the `OPENALEX_API_KEY = "..."` line from the
   [secrets template](.streamlit/secrets.toml.example). Set this custom start command, which
   writes that file, readable by the app alone, before the app starts:

   ```bash
   umask 077 && printf '%s\n' "$STREAMLIT_SECRETS_TOML" > .streamlit/secrets.toml && exec streamlit run streamlit_app.py --server.address=0.0.0.0 --server.port="$PORT" --server.headless=true
   ```

   Generate the public domain `epistemap.up.railway.app`. If the domain differs, update the app
   address in `docs/index.html` (it appears twice) and the Railway link in this README.
3. In the GitHub repository's Pages settings, choose **Deploy from a branch**, select `main`
   and `/docs`, and save. If deployment uses GitHub Actions, publish the contents of `docs/`.
4. Open the [University of Amsterdam misinformation map](https://epistemap.github.io/?topics=T11147&inst=I887064364)
   in a private browser window. Check that the selected topics and institution appear in the app.

For the public beta, ask researchers from different countries and fields to make an institution
map, try the same topics worldwide, inspect the connections, and share the map. A useful report
includes the map URL, what they expected, and what they found. Check launch time after hibernation,
query failures, and usage in the OpenAlex dashboard during the beta.

## Data

Data comes from OpenAlex (CC0). The [methods page](docs/methods.html) explains how author profiles
are selected, how links are formed, and how to interpret the results. The [privacy page](docs/privacy.html)
describes the author data and visitor information involved.
