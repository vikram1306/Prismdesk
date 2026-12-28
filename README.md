# Prismdesk

Prismdesk is a photo workspace for trying an edit without losing the original. A contact sheet helps you browse a collection. Each saved edit becomes a version you can compare, restore or download.

**Try this first.** Search for a mountain, open a result in Editor and apply a preset. Visit History, select the previous version and choose Make active. The newer edit remains available.

## Open the studio

For a fresh checkout, open PowerShell in this repository with Python 3.12 installed. Run the first three commands once. On later visits, activate the environment again and start the server.

```powershell
py -3.12 -m venv .venv
.\.venv\Scripts\Activate.ps1
python -m pip install -r requirements.txt
python -m streamlit run app.py --server.address 127.0.0.1 --server.port 8501 --server.headless true
```

Open [http://127.0.0.1:8501](http://127.0.0.1:8501). Press Ctrl+C in the server terminal to stop it.

## Explore the workspace

| View | What to try |
| --- | --- |
| Library | Use Large, Classic or Compact to show two, three or four images per row. Load samples if the library is empty. |
| Editor | Compare a preset with a written instruction. |
| History | Switch between saved versions and export the result. |
| Prompt Lab | Enter a scene and an edit instruction to preview the generated specification. |

## Where edits go

[Storage](backend/storage.py) keeps originals, thumbnails, edited files and the catalog together under `data/`. Back up this folder before removing images. A shared server would expose the same library to multiple visitors.

The local engine works without credentials. External providers are optional. Keep keys and private uploads out of commits. See [the prompt guide](docs/API_AND_PROMPTS.md).

## Streamlit Community Cloud

Choose branch `main`, entry point `cloud.py` and Python 3.12. This entry point uses local processing and a fresh temporary library per browser session. Download edits before closing. Run app.py locally for persistent storage.

---

Based on [aarushbansal01-beep/folioframe-showcase](https://github.com/aarushbansal01-beep/folioframe-showcase), which builds on [Nova AI Studio](https://github.com/Dev-007-Dev/nova-ai-studio).
