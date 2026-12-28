"""Prismdesk's Streamlit image workspace."""

import base64
from pathlib import Path
from tempfile import TemporaryDirectory
import mimetypes
from html import escape

import streamlit as st
from PIL import Image

from backend.config import (
    BASE_DIR,
    GEMINI_API_KEY,
    OPENAI_API_BASE,
    OPENAI_API_KEY,
    PRESET_EDITS,
    SAMPLES_DIR,
)
from backend.edit_engine import EditEngine, synthesize_prompt_with_llm
from backend.search_engine import SearchEngine
from backend.storage import StorageManager
from backend.vision_captioner import analyze_image
from seed_sample_data import seed_library


PAGES = {
    "Library": "Find and organize images",
    "Editor": "Create an edit or compare it with the original",
    "History": "Review, restore, and export revisions",
    "Prompt Lab": "Preview how an instruction becomes an edit prompt",
}
ENGINES = {"local": "Local processing", "openai": "OpenAI", "gemini": "Google Gemini"}
FILTERS = {
    "Landscapes": "mountain lake",
    "Portraits": "fashion portrait",
    "Street": "cyberpunk neon",
    "Workspace": "workspace",
    "Animals": "dog",
}
PROMPTS = {
    "Studio backdrop": "Isolate the subject on a clean studio backdrop.",
    "Portrait retouch": "Apply soft portrait retouching to hair and skin texture.",
    "Golden hour": "Shift the lighting to a warm cinematic sunset.",
    "Neon lighting": "Apply cyberpunk neon lighting with cyan and magenta reflections.",
}
COLOR_SWATCHES = {
    "orange": "#e28b42", "terracotta": "#b75d48", "green": "#62834b",
    "olive": "#818343", "sunlight": "#edbe53", "teal": "#478e87",
    "turquoise": "#40a6a2", "amber": "#c98a43", "sand": "#c3a77c",
    "azure": "#4287bd", "blue": "#486c9c", "oak": "#986c47",
    "brown": "#694634", "cream": "#eeddbd", "latte": "#d7bb96",
    "sage": "#96a984", "golden": "#d7a13a", "emerald": "#326b54",
    "sky": "#83adc5", "beige": "#d9cab3", "ivory": "#efe5cf",
    "black": "#282521", "white": "#faf6ee", "cyan": "#51aeb7",
    "magenta": "#b44c85", "purple": "#84678e", "gray": "#888681", "red": "#c55447",
}

st.set_page_config(page_title="Prismdesk", page_icon="◩", layout="wide")
st.html(BASE_DIR / "assets" / "style.css")

state = st.session_state
hosted = globals().get("HOSTED_DEMO", False)
if hosted:
    OPENAI_API_KEY = OPENAI_API_BASE = GEMINI_API_KEY = ""
for key, default in {
    "navigation": "Library",
    "asset_id": None,
    "query": "",
    "edit_prompt": "",
    "openai_key": OPENAI_API_KEY,
    "openai_base": OPENAI_API_BASE,
    "gemini_key": GEMINI_API_KEY,
    "engine": "openai" if OPENAI_API_KEY else "gemini" if GEMINI_API_KEY else "local",
    "edit_specs": {},
}.items():
    state.setdefault(key, default)

if "notice" in state:
    state.query = ""

if hosted:
    if "library_dir" not in state:
        state.library_dir = TemporaryDirectory(prefix="prismdesk-")
        storage = StorageManager(Path(state.library_dir.name) / "data/metadata.json")
        seed_library(clear_existing=False, storage=storage)
    else:
        storage = StorageManager(Path(state.library_dir.name) / "data/metadata.json")
    st.caption("Temporary session library ? Download your edits before leaving.")
else:
    storage = StorageManager()
images = storage.get_all_images()


def open_page(page, asset_id=None):
    state.navigation = page
    if asset_id is not None:
        state.asset_id = asset_id


def pick_image(label):
    titles = {image["id"]: image["title"] for image in images}
    ids = list(titles)
    selected = st.selectbox(
        label, ids, index=ids.index(state.asset_id) if state.asset_id in titles else 0,
        format_func=titles.__getitem__,
    )
    state.asset_id = selected
    return storage.get_image(selected)


def show_image(version, *, thumbnail=False):
    file = storage.get_version_image_path(version)
    if thumbnail:
        preview = storage.get_version_image_path(version, thumbnail=True)
        if preview.is_file():
            file = preview
    if file.is_file():
        st.image(str(file), width="stretch")
    else:
        st.caption("Image file unavailable")


def download_image(version, label):
    file = storage.get_version_image_path(version)
    if file.is_file():
        st.download_button(
            label, file.read_bytes(), file_name=file.name,
            mime=mimetypes.guess_type(file)[0], width="stretch",
            key=f"download_{version['version_id']}", on_click="ignore",
        )


def heading(title, detail):
    st.title(title)
    st.caption(detail)


def show_tags(tags):
    if tags:
        chips = "".join(f'<span class="ff-tag">{escape(tag)}</span>' for tag in tags)
        st.html(f'<div class="ff-tags">{chips}</div>')


@st.cache_data(show_spinner=False)
def cover_image():
    return base64.b64encode((SAMPLES_DIR / "alpine_mountain_sunset.jpg").read_bytes()).decode()


with st.sidebar:
    st.html("""
        <div class="ff-brand">
            <span class="ff-mark" aria-hidden="true"><i></i></span>
            <span>Prismdesk</span>
        </div>
    """)

    st.divider()
    if not hosted:
        with st.expander("Engine settings"):
            st.text_input("OpenAI or Azure API key", type="password", key="openai_key")
            st.text_input("Custom OpenAI endpoint", key="openai_base")
            st.text_input("Gemini API key", type="password", key="gemini_key")
    available = ["local"]
    if state.openai_key:
        available.append("openai")
    if state.gemini_key:
        available.append("gemini")
    if state.engine not in available:
        state.engine = "local"
    engine = st.selectbox("Processing engine", available, format_func=ENGINES.__getitem__, key="engine")
    st.html('<div class="ff-sidebar-label">LIBRARY TOTALS</div>')
    totals = sum(len(image["versions"]) - 1 for image in images)
    st.html(f"""
        <div class="ff-totals">
            <div><strong>{len(images)}</strong><span>Images</span></div>
            <div><strong>{totals}</strong><span>Edits</span></div>
        </div>
    """)
    if not images and st.button("Load sample images", width="stretch"):
        seed_library(clear_existing=False, storage=storage)
        st.rerun()

page = st.radio("Workspace", list(PAGES), horizontal=True, key="navigation", label_visibility="collapsed")
engine_keys = {
    "openai_key": state.openai_key if engine == "openai" else "",
    "gemini_key": state.gemini_key if engine == "gemini" else "",
}

if page == "Library":
    st.caption("PRISMDESK   /   COLLECTION")
    st.title("Contact sheet")
    density = st.segmented_control("Gallery layout", ["Large", "Classic", "Compact"], default="Classic")
    count = {"Large": 2, "Compact": 4}.get(density, 3)
    search_col, clear_col = st.columns([5, 1], vertical_alignment="bottom")
    with search_col:
        query = st.text_input(
            "Search your library", key="query",
            placeholder="Try mountain lake, studio portrait, or warm sunset",
        ).strip()
    with clear_col:
        st.button("Clear search", on_click=state.update, args=({"query": ""},), width="stretch")
    with st.container(key="quick_filters"):
        filters = st.columns(len(FILTERS))
        for col, (label, value) in zip(filters, FILTERS.items()):
            col.button(
                label, key=f"filter_{label}", on_click=state.update, args=({"query": value},),
                type="primary" if query == value else "secondary", width="stretch",
            )

    with st.expander("Add an image", expanded=not images):
        with st.form("upload_image", clear_on_submit=True):
            upload = st.file_uploader("Image file", type=["png", "jpg", "jpeg", "webp"])
            title = st.text_input("Title (optional)")
            auto_caption = st.checkbox("Generate a caption and tags", value=True)
            submit = st.form_submit_button("Add to library", type="primary")
        if submit:
            if upload is None:
                st.error("Choose an image file first.")
            else:
                try:
                    with st.spinner("Adding image…"), Image.open(upload) as image:
                        image.load()
                        details = analyze_image(
                            image, provider=engine, filename=upload.name,
                            base_url=state.openai_base, **engine_keys,
                        ) if auto_caption else {}
                        record = storage.add_original_image(
                            image, upload.name, title=title.strip() or details.get("title"),
                            caption=details.get("caption"), tags=details.get("tags"),
                            objects=details.get("objects"), dominant_colors=details.get("dominant_colors"),
                        )
                except (OSError, Image.DecompressionBombError):
                    st.error("This image could not be opened or saved. Try a smaller JPG, PNG, or WebP.")
                else:
                    state.asset_id = record["id"]
                    state.notice = f"Added {record['title']}."
                    st.rerun()

    if "notice" in state:
        st.toast(state.pop("notice"))
    gallery_heading, sort_col, edited_col = st.columns([2, 1, 1], vertical_alignment="bottom")
    with gallery_heading:
        st.subheader("Collection")
    with sort_col:
        choices = ["Relevance", "Most recent", "Title"] if query else ["Most recent", "Title"]
        order = st.selectbox("Sort by", choices)
    with edited_col:
        edited = st.toggle("Edited only")
    candidates = [image for image in images if not edited or len(image["versions"]) > 1]
    if query:
        results = SearchEngine().search(query, candidates, top_k=len(candidates))
        collection = [image for image, _, _ in results]
    else:
        collection = candidates
    if order == "Title":
        collection.sort(key=lambda image: image["title"].casefold())
    elif order == "Most recent":
        collection.sort(key=lambda image: image["updated_at"], reverse=True)

    st.caption(f"{len(collection)} of {len(images)} images")
    if not collection:
        st.info("Try another search or turn off Edited only." if images else "Upload an image or load the samples to get started.")

    for offset in range(0, len(collection), count):
        for col, image in zip(st.columns(count), collection[offset:offset + count]):
            with col, st.container(border=False, key=f"gallery_{image['id']}"):
                current = storage.get_active_version(image)
                show_image(current, thumbnail=True)
                st.html(f'<h3 class="ff-card-title">{escape(image["title"])}</h3>')
                edits = len(image["versions"]) - 1
                st.caption(f"v{current['version_number']}  ·  {edits} {'edit' if edits == 1 else 'edits'}")
                show_tags(image.get("tags", [])[:3])
                st.button(
                    "Open in editor", key=f"open_{image['id']}", width="stretch",
                    on_click=open_page, args=("Editor", image["id"]),
                )
                with st.expander("Image details"):
                    st.text(image.get("caption", ""))
                    if st.checkbox("Confirm removal of this image and all its edits", key=f"confirm_{image['id']}"):
                        if st.button("Delete image", key=f"delete_{image['id']}"):
                            storage.delete_image(image["id"])
                            if state.asset_id == image["id"]:
                                state.asset_id = None
                            st.rerun()

elif page == "Editor":
    heading("Editor", PAGES[page])
    if not images:
        st.info("Add an image in the library to start editing.")
        st.button("Open library", on_click=open_page, args=("Library",))
    else:
        image = pick_image("Image to edit")
        current = storage.get_active_version(image)
        original = image["versions"][0]
        image_path = storage.get_version_image_path(current)
        canvas, controls = st.columns([3, 2])
        with canvas, st.container(border=True, key="canvas"):
            current_number = current["version_number"]
            st.caption(f"Active version v{current_number}  ·  Original {image['width']} × {image['height']} px")
            view = st.radio("Canvas view", ["Active version", "Compare with original"], horizontal=True)
            if view == "Compare with original":
                before, after = st.columns(2)
                with before:
                    st.caption("Original / v0")
                    show_image(original)
                with after:
                    st.caption(f"Active / v{current_number}")
                    show_image(current)
            else:
                show_image(current)
            download_image(current, f"Download v{current_number}")
            st.button("View history", width="stretch", on_click=open_page, args=("History", image["id"]))
            with st.expander("Scene details"):
                st.text(image.get("caption", ""))
                if image.get("objects"):
                    st.caption("Detected objects")
                    show_tags(image["objects"])
                if image.get("tags"):
                    st.caption("Tags")
                    show_tags(image["tags"])
                if image.get("dominant_colors"):
                    st.caption("Palette")
                    swatches = []
                    for color in image["dominant_colors"]:
                        hex_color = next(
                            (value for name, value in COLOR_SWATCHES.items() if name in color.lower()), "#9a8972",
                        )
                        swatches.append(f'<span class="ff-tag"><i style="background:{hex_color}"></i>{escape(color)}</span>')
                    st.html(f'<div class="ff-tags">{"".join(swatches)}</div>')

        with controls, st.container(border=True, key="editor_controls"):
            st.subheader("Make an edit")
            st.caption(f"Processing engine · {ENGINES[engine]}")
            editor = EditEngine()
            st.markdown("**Presets**")
            preset = st.selectbox(
                "Preset", list(PRESET_EDITS), format_func=lambda key: PRESET_EDITS[key]["label"],
                label_visibility="collapsed",
            )
            info = PRESET_EDITS[preset]
            st.caption(info["description"])
            if st.button("Apply preset", width="stretch", disabled=not image_path.is_file()):
                with st.spinner("Applying preset…"), Image.open(image_path) as source:
                    edited_image, specification, model = editor.apply_preset(source, preset, engine_mode=engine, **engine_keys)
                    updated = storage.add_version(image["id"], edited_image, info["label"], "preset", model)
                state.edit_specs[updated["current_version_id"]] = specification
                st.rerun()

            st.divider()
            st.markdown("**Custom instruction**")
            if engine != "openai":
                st.caption("Local editing supports styles, lighting, and retouching.")
            suggestion_cols = st.columns(2)
            for index, (label, value) in enumerate(PROMPTS.items()):
                suggestion_cols[index % 2].button(
                    label, on_click=state.update, args=({"edit_prompt": value},), width="stretch",
                )
            instruction = st.text_area(
                "Describe your edit", key="edit_prompt", placeholder="Give this photo a soft vintage film look", height=100,
            ).strip()
            if st.button("Apply instruction", type="primary", width="stretch", disabled=not instruction or not image_path.is_file()):
                with st.spinner("Preparing and rendering edit…"), Image.open(image_path) as source:
                    result = editor.apply_custom_instruction(
                        source, instruction, image.get("caption", ""), image.get("objects", []),
                        engine_mode=engine, base_url=state.openai_base, **engine_keys,
                    )
                    updated = storage.add_version(
                        image["id"], result["edited_image"], instruction, "custom_prompt", result["model_used"],
                        notes=f"Category: {result['edit_category']}",
                    )
                state.edit_specs[updated["current_version_id"]] = result["engineered_prompt"]
                st.rerun()
            if current["version_id"] in state.edit_specs:
                with st.expander("Edit specification"):
                    st.code(state.edit_specs[current["version_id"]], language=None)

elif page == "History":
    heading("Version history", PAGES[page])
    if not images:
        st.info("Your revisions will appear here after you add an image.")
        st.button("Open library", on_click=open_page, args=("Library",))
    else:
        image = pick_image("Image history")
        st.button("Open in editor", on_click=open_page, args=("Editor", image["id"]))
        versions = image["versions"]
        parent_numbers = {version["version_id"]: version["version_number"] for version in versions}
        for version in reversed(versions):
            version_id = version["version_id"]
            number = version["version_number"]
            active = version_id == image["current_version_id"]
            parent = parent_numbers.get(version.get("parent_version_id"))
            with st.container(border=True):
                preview, details, actions = st.columns([2, 4, 2])
                with preview:
                    show_image(version, thumbnail=True)
                with details:
                    st.subheader(f"Version {number}")
                    status = "Active" if active else "Saved"
                    lineage = "Original image" if parent is None else f"Based on v{parent}"
                    st.caption(f"{status}  ·  {lineage}  ·  {version.get('timestamp', '')}")
                    st.text(version.get("prompt", ""))
                    st.caption(version.get("model_used", ""))
                with actions:
                    if not active and st.button("Make active", key=f"restore_{version_id}", width="stretch"):
                        storage.revert_to_version(image["id"], version_id)
                        st.rerun()
                    download_image(version, "Download")

else:
    heading("Prompt Lab", PAGES[page])
    with st.container(border=True):
        with st.form("prompt_lab"):
            context_col, instruction_col = st.columns(2)
            with context_col:
                context = st.text_area(
                    "Scene description", value="A person in an autumn park with warm backlighting.", height=140,
                )
            with instruction_col:
                instruction = st.text_area(
                    "Edit instruction", value="Add a retro bicycle beside the park bench.", height=140,
                )
            synthesize = st.form_submit_button("Generate specification", type="primary")
        if synthesize:
            if instruction.strip():
                with st.spinner("Building edit specification…"):
                    state.lab_result = synthesize_prompt_with_llm(
                        instruction.strip(), context, base_url=state.openai_base, **engine_keys,
                    )
            else:
                st.error("Enter an edit instruction.")

    if "lab_result" in state:
        result = state.lab_result
        st.subheader("Edit specification")
        st.caption(result.get("edit_category", ""))
        st.text(result.get("summary_of_changes", ""))
        st.code(result.get("engineered_prompt", ""), language=None)
        with st.expander("Negative prompt"):
            st.code(result.get("negative_prompt", ""), language=None)
