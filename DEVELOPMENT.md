# Developing Epistemap

The [README](README.md) explains what Epistemap does and how a map is made. This page is for
people who run, change or deploy the code.

- [Website](https://epistemap.github.io/), served by GitHub Pages from `docs/`
- [App on Railway](https://epistemap.up.railway.app/), which the website embeds

## What is where

| Path | Holds |
| --- | --- |
| `streamlit_app.py` | The app: the page, the selection, and the results |
| `epistemap/openalex.py` | The OpenAlex client and its limits |
| `epistemap/network.py` | Who is on a map, similarity, groups and layout |
| `epistemap/lists.py` | The topic and institution lists and the search over them |
| `epistemap/picker.py`, `map_view.py`, `table_view.py` | The search fields, the map and the tables |
| `epistemap/host.py` | Keeps the website's address in step with the map on screen |
| `data/` | The topic and institution lists that the search fields read |
| `docs/` | The website: the page that embeds the app, and the privacy notice |
| `notebooks/update_lists.ipynb` | Refreshes the lists in `data/` |
| `tests/` | Tests, and a demo app that runs on made-up data |

## Run locally

Use Python 3.12–3.14. Python 3.13 matches CI.

```bash
python3 -m venv .venv
source .venv/bin/activate
python -m pip install -r requirements.txt pytest ruff
ruff check . && ruff format --check . && pytest -q
```

Run the demo with synthetic data from the repository root. It needs no key and costs nothing.

```bash
PYTHONPATH=. streamlit run tests/offline_app.py
```

The [offline example map](http://localhost:8501/?topics=T11147&inst=I1) shows 30 fictional
researchers.

For live maps, obtain a key from [OpenAlex API settings](https://openalex.org/settings/api). In
`.streamlit/secrets.toml`, set `OPENALEX_API_KEY` as shown in the
[secrets template](.streamlit/secrets.toml.example). Git ignores the local secrets file. The app
also reads an `OPENALEX_API_KEY` environment variable when the secrets file has no key. If the
lists are absent, generate them using the notebook below.

```bash
streamlit run streamlit_app.py
```

To check the network code against a real selection, record its author profiles once. The
recording stays on your computer, and `tests/test_real_scope.py` runs only when one is present.

```bash
python scripts/record_scope.py T11147 I887064364 tests/fixtures/uva_misinfo.json.gz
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
and `data/lists.json` together. Clear the notebook's outputs if you ran it interactively.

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
   address in `docs/index.html` (it appears twice) and the Railway link at the top of this page.
3. In the GitHub repository's Pages settings, choose **Deploy from a branch**, select `main`
   and `/docs`, and save. If deployment uses GitHub Actions, publish the contents of `docs/`.
4. Open the [University of Amsterdam misinformation map](https://epistemap.github.io/?topics=T11147&inst=I887064364)
   in a private browser window. Check that the selected topics and institution appear in the app.

The app's **Methods** link opens the README, and `docs/methods.html` forwards old links there.
**Data** opens OpenAlex.

For the public beta, ask researchers from different countries and fields to make an institution
map, try the same topics worldwide, inspect the connections, and share the map. A useful report
includes the map URL, what they expected, and what they found. Check launch time after hibernation,
query failures, and usage in the OpenAlex dashboard during the beta.
