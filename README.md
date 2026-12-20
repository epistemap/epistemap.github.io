# epistemap.github.io
Network maps of knowledge clusters

Epistemap maps researchers whose OpenAlex profiles list selected topics, worldwide or across
selected institutions. Connections show similarities in their other topics. Each researcher’s name in the
table links to their OpenAlex profile.

- [Website](https://epistemap.github.io/)
- [Streamlit app](https://epistemap.streamlit.app/)

## Run locally

Use Python 3.12–3.14. Python 3.13 matches CI and the planned Community Cloud deployment.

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

Choose your topics and any institutions to include, then select **Build map**. Select a node to open
its OpenAlex profile. Hover over a link to see the shared topics and similarity score. Open
**Data** to see the researchers on the map. Use **Download CSV** or **Share results** below the tabs.

For live maps, obtain a key from [OpenAlex API settings](https://openalex.org/settings/api). In
`.streamlit/secrets.toml`, set `OPENALEX_API_KEY` as shown in the
[secrets template](.streamlit/secrets.toml.example). Git ignores the local secrets file. If the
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

1. Generate the OpenAlex lists and push the verified app, site, and lists to `main`. Fill in the
   removal contact on the privacy page and confirm the notice with the university privacy officer
   before the public beta.
2. In [Streamlit Community Cloud](https://share.streamlit.io/), create a public app from
   `epistemap/epistemap.github.io`, branch `main`, main file `streamlit_app.py`. In Advanced
   settings, choose Python 3.13 and enter `OPENALEX_API_KEY` in Secrets. Choose the `epistemap`
   subdomain. If you choose a different subdomain, update the full-screen app link in
   `docs/index.html` and the Streamlit link in this README.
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
