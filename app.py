"""
Streamlit frontend for the bedtime story generator.

Run with:
    streamlit run app.py

Features:
  - Kid-storybook themed UI (pastel sky, handwriting + serif fonts)
  - Story request input
  - Judges shown as selectable "people cards" in the main area
  - Real-time progress bar + status while the pipeline runs
  - Book-page styled output (parchment, drop-cap, serif, justified)
  - Download as TXT / Markdown / standalone HTML
  - Copy-to-clipboard button (sandboxed iframe so the payload doesn't leak)
  - Post-story user feedback turn ("make it funnier", etc.)
  - Per-persona score breakdown in an expander
"""
from __future__ import annotations

import html as _html
import json
import re

import streamlit as st
import streamlit.components.v1 as components

from agents.personas import PERSONAS
from pipeline import generate_story, revise_with_user_feedback


# -------------------------------------------------------------------- avatars

PERSONA_AVATARS: dict[str, str] = {
    "child-5to6": "🧒",
    "child-9to10": "🧑‍🎓",
    "parent-caregiver": "👨‍👩‍👧",
    "child-psychologist": "🧠",
    "literacy-specialist": "📚",
    "childrens-book-editor": "✏️",
    "marketing-child-delight": "✨",
    "diversity-representation": "🌍",
    "narrative-tension": "⚔️",
    "safety-content": "🛡️",
}

READING_LEVELS: list[tuple[str, str]] = [
    ("✨ Let the storyteller pick", "auto"),
    ("🌱 Early reader  ·  short sentences, simple words", "early-reader"),
    ("🌿 Developing reader  ·  early chapter books", "developing-reader"),
    ("🌳 Confident reader  ·  longer chapter books", "confident-reader"),
    ("📚 Advanced reader  ·  loves big words", "advanced-reader"),
]


PERSONA_NICKNAMES: dict[str, str] = {
    "child-5to6": "Little Listener",
    "child-9to10": "Big Kid Reader",
    "parent-caregiver": "Bedtime Grown-Up",
    "child-psychologist": "Feelings Friend",
    "literacy-specialist": "Word Wizard",
    "childrens-book-editor": "Storybook Editor",
    "marketing-child-delight": "Delight Detective",
    "diversity-representation": "World Welcomer",
    "narrative-tension": "Adventure Captain",
    "safety-content": "Safety Keeper",
}


# -------------------------------------------------------------------- styling

FONT_LINKS = """
<link rel="preconnect" href="https://fonts.googleapis.com">
<link rel="preconnect" href="https://fonts.gstatic.com" crossorigin>
<link href="https://fonts.googleapis.com/css2?family=EB+Garamond:ital,wght@0,400;0,500;0,600;1,400&family=Patrick+Hand&family=Fredoka:wght@400;500;600&display=swap" rel="stylesheet">
"""

APP_CSS = """
<style>
/* Pastel sky background, very gentle */
.stApp {
  background:
    radial-gradient(circle at 18% 12%, rgba(255,236,179,0.55) 0%, transparent 22%),
    radial-gradient(circle at 82% 18%, rgba(206,228,255,0.55) 0%, transparent 28%),
    radial-gradient(circle at 50% 95%, rgba(255,214,235,0.45) 0%, transparent 32%),
    linear-gradient(180deg, #f6f1ff 0%, #ecf6ff 60%, #fff8ee 100%);
}

/* Big friendly title */
.kid-title {
  font-family: "Patrick Hand", "Comic Sans MS", cursive;
  font-size: 3.2em;
  text-align: center;
  margin: 0.2em 0 0 0;
  color: #5a3b8c;
  text-shadow: 2px 2px 0 #fff, 4px 4px 0 rgba(90,59,140,0.12);
  letter-spacing: 0.01em;
}
.kid-subtitle {
  font-family: "Fredoka", "Patrick Hand", sans-serif;
  text-align: center;
  font-size: 1.05em;
  color: #6b5c8a;
  margin: 0.2em 0 1.6em 0;
}
.kid-section-header {
  font-family: "Patrick Hand", "Comic Sans MS", cursive;
  font-size: 1.7em;
  color: #4a3573;
  margin: 1.3em 0 0.6em 0;
  display: flex;
  align-items: center;
  gap: 0.4em;
}
.kid-section-header .glyph {
  font-size: 1.05em;
}

/* Streamlit button - friendlier rounding */
.stButton > button {
  font-family: "Fredoka", sans-serif;
  border-radius: 999px;
  font-weight: 500;
  padding: 0.5em 1.2em;
}
.stDownloadButton > button {
  font-family: "Fredoka", sans-serif;
  border-radius: 999px;
}

/* Text area gets a soft rounded look + readable contrast */
textarea, input[type="text"] {
  font-family: "Fredoka", sans-serif !important;
  border-radius: 14px !important;
  background-color: #ffffff !important;
  color: #2c1810 !important;
  border: 1.5px solid #cdb8e8 !important;
}
textarea::placeholder, input[type="text"]::placeholder {
  color: #8c7aae !important;
  opacity: 1 !important;
}
.stTextArea > label, .stTextInput > label {
  color: #4a3573 !important;
  font-family: "Fredoka", sans-serif !important;
}

/* Sidebar - cream background, readable text */
section[data-testid="stSidebar"] {
  background: linear-gradient(180deg, #fff5e0 0%, #fef0f5 100%) !important;
  border-right: 1px solid #e8d8c0;
}
section[data-testid="stSidebar"] * {
  color: #4a3573;
}
section[data-testid="stSidebar"] hr {
  border-color: #e0cfe8 !important;
}

/* Captions: darken so they're readable on pastel bg */
small, [data-testid="stCaptionContainer"], .stCaption,
[data-testid="stMarkdownContainer"] small {
  color: #5a4a73 !important;
  font-family: "Fredoka", sans-serif !important;
}

/* Expander - readable header on light bg */
[data-testid="stExpander"] {
  background: #ffffffcc !important;
  border: 1px solid #d6c6ee !important;
  border-radius: 14px !important;
}
[data-testid="stExpander"] summary,
[data-testid="stExpander"] summary p {
  color: #4a3573 !important;
  font-family: "Fredoka", sans-serif !important;
  font-weight: 500 !important;
}
[data-testid="stExpander"] svg { fill: #7a52c1 !important; }

/* st.status container */
[data-testid="stStatusWidget"], [data-testid="stStatus"] {
  background: #ffffffd9 !important;
  border: 1px solid #d6c6ee !important;
  border-radius: 14px !important;
}
[data-testid="stStatus"] label, [data-testid="stStatus"] p {
  color: #4a3573 !important;
}

/* Progress bar - dark text label, visible filled portion */
[data-testid="stProgress"] > div > div > div > div {
  background-color: #7a52c1 !important;
}
[data-testid="stProgress"] p, [data-testid="stProgress"] label {
  color: #4a3573 !important;
  font-family: "Fredoka", sans-serif !important;
}

/* st.metric - readable label/value */
[data-testid="stMetric"] {
  background: #ffffffcc;
  border: 1px solid #e6d8f5;
  border-radius: 12px;
  padding: 10px 12px;
}
[data-testid="stMetricLabel"] {
  color: #4a3573 !important;
  font-family: "Fredoka", sans-serif !important;
}
[data-testid="stMetricValue"] {
  color: #2c1810 !important;
  font-family: "Patrick Hand", cursive !important;
}

/* Alerts - darken text for contrast */
[data-testid="stAlert"] {
  background: #fff8ee !important;
  border-radius: 12px !important;
}
[data-testid="stAlert"] * { color: #4a3573 !important; }

/* Body text default */
.stApp, .stApp p, .stApp li, .stApp span {
  color: #2c1810;
}

/* Judge people-cards */
.judge-card {
  background: #ffffffd9;
  border: 2px dashed #cdb8e8;
  border-radius: 18px;
  padding: 14px 12px 10px 12px;
  text-align: center;
  font-family: "Fredoka", sans-serif;
  height: 100%;
  position: relative;
  transition: transform 0.12s ease;
  box-shadow: 0 2px 6px rgba(90,59,140,0.06);
}
.judge-card.selected {
  border: 2px solid #7a52c1;
  background: linear-gradient(180deg, #f3ecff 0%, #fff 100%);
  box-shadow: 0 4px 14px rgba(122,82,193,0.18);
}
.judge-card.safety {
  border-color: #e0a96d;
}
.judge-card.safety.selected {
  border-color: #c97a2a;
  background: linear-gradient(180deg, #fff3e0 0%, #fff 100%);
  box-shadow: 0 4px 14px rgba(201,122,42,0.18);
}
.judge-avatar {
  font-size: 2.6em;
  line-height: 1;
  margin-bottom: 4px;
}
.judge-nickname {
  font-family: "Patrick Hand", cursive;
  font-size: 1.35em;
  color: #4a3573;
  margin-bottom: 2px;
}
.judge-name-tech {
  font-size: 0.78em;
  color: #8c7aae;
  margin-bottom: 6px;
  letter-spacing: 0.02em;
}
.judge-role {
  font-size: 0.85em;
  color: #4d4660;
  margin: 6px 6px 8px 6px;
  min-height: 3.2em;
  line-height: 1.3;
}
.judge-weight {
  display: inline-block;
  font-size: 0.72em;
  background: #efe4ff;
  color: #5a3b8c;
  border-radius: 999px;
  padding: 2px 10px;
  margin-bottom: 6px;
}
.judge-card.safety .judge-weight {
  background: #ffe7cc;
  color: #8a4f10;
}

/* Selection summary chip */
.selection-summary {
  font-family: "Fredoka", sans-serif;
  background: #ffffffcc;
  border: 1px solid #d6c6ee;
  border-radius: 999px;
  padding: 6px 14px;
  display: inline-block;
  color: #4a3573;
}
</style>
"""

BOOK_CSS = """
<style>
.book-wrap {
  position: relative;
  margin: 24px auto;
  max-width: 820px;
}
.book-wrap::before, .book-wrap::after {
  content: "";
  position: absolute;
  pointer-events: none;
}
.book-wrap::before {
  content: "✦   ✧   ★   ✧   ✦";
  top: -28px;
  left: 0;
  right: 0;
  text-align: center;
  font-size: 1.1em;
  color: #b29ad6;
  letter-spacing: 0.6em;
}
.book-wrap::after {
  content: "🌙";
  top: -10px;
  right: 30px;
  font-size: 1.6em;
  filter: drop-shadow(0 2px 2px rgba(90,59,140,0.18));
}
.book-page {
  background: #fdf6e3;
  background-image:
    radial-gradient(circle at 20% 10%, rgba(139, 69, 19, 0.04) 0%, transparent 35%),
    radial-gradient(circle at 80% 90%, rgba(139, 69, 19, 0.04) 0%, transparent 40%),
    linear-gradient(180deg, rgba(0,0,0,0.02) 0%, transparent 100%);
  border: 1px solid #d4c5a0;
  border-radius: 6px;
  box-shadow:
    0 6px 28px rgba(90,59,140,0.18),
    inset 0 0 80px rgba(139, 69, 19, 0.05);
  padding: 64px 80px 80px 80px;
  font-family: "EB Garamond", "Garamond", "Georgia", serif;
  color: #2c1810;
  position: relative;
}
.book-page::before {
  content: "";
  position: absolute;
  left: 50%;
  top: 0;
  bottom: 0;
  width: 1px;
  background: linear-gradient(180deg, transparent 0%, rgba(139, 69, 19, 0.08) 50%, transparent 100%);
  pointer-events: none;
}
.book-title {
  font-size: 2.6em;
  text-align: center;
  font-weight: 600;
  letter-spacing: 0.01em;
  margin: 0 0 0.4em 0;
  line-height: 1.18;
  font-variant: small-caps;
  color: #2c1810;
}
.book-decoration {
  text-align: center;
  font-size: 1.6em;
  color: #8b6f47;
  margin: 0 0 1.8em 0;
  letter-spacing: 0.4em;
}
.book-body {
  font-size: 1.18em;
  line-height: 1.78;
  text-align: justify;
  hyphens: auto;
  -webkit-hyphens: auto;
}
.book-body p {
  margin: 0 0 1em 0;
  text-indent: 1.6em;
}
.book-body p.first-para {
  text-indent: 0;
}
.book-body p.first-para::first-letter {
  font-size: 3.6em;
  font-weight: 600;
  float: left;
  line-height: 0.85;
  margin: 0.05em 0.1em -0.05em 0;
  color: #8b4513;
  font-family: "EB Garamond", serif;
}
.book-footer {
  margin-top: 2.2em;
  padding-top: 1em;
  border-top: 1px solid rgba(139, 69, 19, 0.2);
  text-align: center;
  font-style: italic;
  color: #7a5c3d;
  font-size: 0.95em;
}
.book-decoration-end {
  text-align: center;
  font-size: 1.4em;
  color: #8b6f47;
  margin-top: 1.4em;
  letter-spacing: 0.5em;
}
</style>
"""


# -------------------------------------------------------------------- helpers

def _slugify(s: str) -> str:
    s = re.sub(r"[^a-zA-Z0-9]+", "-", s).strip("-").lower()
    return s or "story"


def _paragraphs(body: str) -> list[str]:
    return [p.strip() for p in body.split("\n\n") if p.strip()]


def _book_html_block(title: str, body: str, footer: str = "") -> str:
    paras = _paragraphs(body)
    body_html = ""
    for i, p in enumerate(paras):
        cls = "first-para" if i == 0 else ""
        body_html += f'<p class="{cls}">{_html.escape(p)}</p>'
    footer_html = (
        f'<div class="book-footer">{_html.escape(footer)}</div>' if footer else ""
    )
    return f"""
<div class="book-wrap">
  <div class="book-page">
    <div class="book-title">{_html.escape(title)}</div>
    <div class="book-decoration">&#x2042;</div>
    <div class="book-body">{body_html}</div>
    <div class="book-decoration-end">&#x2766;</div>
    {footer_html}
  </div>
</div>
"""


def _standalone_html(title: str, body: str, footer: str = "") -> str:
    """Build a fully self-contained .html file users can open and print."""
    return f"""<!doctype html>
<html lang="en">
<head>
<meta charset="utf-8">
<title>{_html.escape(title)}</title>
{FONT_LINKS}
<style>
body {{ background: #efe8d3; margin: 0; padding: 32px 16px; }}
{BOOK_CSS.replace("<style>", "").replace("</style>", "")}
@media print {{
  body {{ background: white; padding: 0; }}
  .book-page {{ box-shadow: none; border: none; }}
  .book-wrap::before, .book-wrap::after {{ display: none; }}
}}
</style>
</head>
<body>
{_book_html_block(title, body, footer)}
</body>
</html>
"""


# ---------------------------------------------------------------- session state

def _init_state() -> None:
    if "transcript" not in st.session_state:
        st.session_state.transcript = None
    if "enabled_personas" not in st.session_state:
        st.session_state.enabled_personas = {p["name"]: True for p in PERSONAS}
    if "last_input" not in st.session_state:
        st.session_state.last_input = ""
    if "age_range" not in st.session_state:
        st.session_state.age_range = (6, 9)
    if "let_storyteller_pick_age" not in st.session_state:
        st.session_state.let_storyteller_pick_age = False
    if "reading_level_label" not in st.session_state:
        st.session_state.reading_level_label = READING_LEVELS[0][0]


# ---------------------------------------------------------------- ui pieces

def _render_sidebar() -> None:
    st.sidebar.markdown(
        '<div style="font-family:Patrick Hand,cursive;font-size:1.6em;'
        'color:#4a3573;text-align:center;margin-bottom:6px;">'
        '🌙 Story Studio</div>',
        unsafe_allow_html=True,
    )
    st.sidebar.caption(
        "A team of ten little judges reviews every story before it ships. "
        "Pick who's on the panel below."
    )
    enabled_count = sum(1 for v in st.session_state.enabled_personas.values() if v)
    st.sidebar.markdown(
        f'<div class="selection-summary">'
        f'👥 {enabled_count}/{len(PERSONAS)} judges on duty</div>',
        unsafe_allow_html=True,
    )
    st.sidebar.markdown("")

    cols = st.sidebar.columns(2)
    if cols[0].button("All in", use_container_width=True):
        for p in PERSONAS:
            st.session_state.enabled_personas[p["name"]] = True
        st.rerun()
    if cols[1].button("None", use_container_width=True):
        for p in PERSONAS:
            st.session_state.enabled_personas[p["name"]] = False
        st.rerun()

    st.sidebar.divider()
    st.sidebar.markdown(
        '<div style="font-family:Fredoka,sans-serif;font-size:0.9em;'
        'color:#6b5c8a;line-height:1.5;">'
        "How it works:<br>"
        "1. You ask for a story.<br>"
        "2. The storyteller writes a draft.<br>"
        "3. Your judges score it.<br>"
        "4. The story rewrites until it's ready.<br>"
        "5. You can ask for tweaks at the end."
        "</div>",
        unsafe_allow_html=True,
    )


def _render_audience_controls() -> tuple[tuple[int, int] | None, str]:
    """
    UI for age range + reading level. Returns (age_range_or_None, reading_level_slug).
    Both feed the categorizer as soft preferences -- the LLM still has the
    final say if the request strongly conflicts.
    """
    st.markdown(
        '<div class="kid-section-header">'
        '<span class="glyph">🎒</span> Who\'s this story for?'
        '</div>',
        unsafe_allow_html=True,
    )
    st.caption(
        "Set an age range and reading level if you'd like — or leave it on "
        "auto and let the storyteller use its judgment."
    )

    cols = st.columns([2, 3])
    with cols[0]:
        let_pick = st.checkbox(
            "Let the storyteller pick the age",
            value=st.session_state.let_storyteller_pick_age,
            key="let_storyteller_pick_age_widget",
            help=(
                "When checked, the storyteller chooses an age band based on "
                "your request. When unchecked, your slider sets the soft target."
            ),
        )
        st.session_state.let_storyteller_pick_age = let_pick
        if let_pick:
            st.markdown(
                '<div style="opacity:0.55;">'
                '<em>Storyteller will pick an age band from your request.</em>'
                '</div>',
                unsafe_allow_html=True,
            )
            age_range = None
        else:
            age_range = st.slider(
                "Age range",
                min_value=5,
                max_value=10,
                value=st.session_state.age_range,
                step=1,
                key="age_range_widget",
                help="Soft target — the storyteller and judges aim for this band.",
            )
            st.session_state.age_range = age_range

    with cols[1]:
        labels = [lbl for lbl, _ in READING_LEVELS]
        cur_label = st.session_state.reading_level_label
        if cur_label not in labels:
            cur_label = labels[0]
        chosen_label = st.selectbox(
            "Reading level",
            options=labels,
            index=labels.index(cur_label),
            key="reading_level_widget",
            help=(
                "Reading level controls vocabulary tier and sentence "
                "complexity. Independent of age — a 9-year-old can be an "
                "early reader; a 7-year-old can be advanced."
            ),
        )
        st.session_state.reading_level_label = chosen_label
        reading_level = dict(READING_LEVELS)[chosen_label]

        # Show what the picked level means in plain words
        meanings = {
            "auto": "The storyteller picks based on your request and the age range.",
            "early-reader": "Short sentences, simple words, lots of concrete imagery.",
            "developing-reader": "Mixed sentence lengths, mostly familiar words.",
            "confident-reader": "Varied sentences, richer vocabulary, abstract ideas welcome.",
            "advanced-reader": "Longer sentences, stretch words, multi-clause structures.",
        }
        st.caption(meanings[reading_level])

    return age_range, reading_level


def _render_judge_cards() -> list[str]:
    st.markdown(
        '<div class="kid-section-header">'
        '<span class="glyph">👥</span> Pick your story judges'
        '</div>',
        unsafe_allow_html=True,
    )
    st.caption(
        "Tap a card to add a judge to the panel. "
        "Each one looks at the story through their own lens."
    )

    cols_per_row = 5
    for row_start in range(0, len(PERSONAS), cols_per_row):
        row = PERSONAS[row_start : row_start + cols_per_row]
        cols = st.columns(cols_per_row)
        for idx, persona in enumerate(row):
            with cols[idx]:
                _render_one_card(persona)

    enabled = [n for n, on in st.session_state.enabled_personas.items() if on]
    if not enabled:
        st.error("No judges selected. Pick at least one card.")
    elif not any(
        st.session_state.enabled_personas.get(p["name"], True)
        for p in PERSONAS
        if p.get("is_safety")
    ):
        st.warning(
            "🛡️ Safety Keeper is off duty. The story won't be screened against the hard floor."
        )
    return enabled


def _render_one_card(persona: dict) -> None:
    name = persona["name"]
    nickname = PERSONA_NICKNAMES.get(name, name.replace("-", " ").title())
    avatar = PERSONA_AVATARS.get(name, "🙂")
    weight = persona.get("aggregation_weight", 0.0)
    is_safety = persona.get("is_safety", False)
    selected = st.session_state.enabled_personas.get(name, True)

    klass = "judge-card"
    if selected:
        klass += " selected"
    if is_safety:
        klass += " safety"

    role_short = persona["role"]
    if len(role_short) > 90:
        role_short = role_short[:87].rstrip() + "..."

    st.markdown(
        f"""
        <div class="{klass}">
          <div class="judge-avatar">{avatar}</div>
          <div class="judge-nickname">{_html.escape(nickname)}</div>
          <div class="judge-name-tech">{_html.escape(name)}</div>
          <div class="judge-weight">weight {weight:.2f}{' · safety' if is_safety else ''}</div>
          <div class="judge-role">{_html.escape(role_short)}</div>
        </div>
        """,
        unsafe_allow_html=True,
    )
    btn_label = "✓ on the panel" if selected else "+ add to panel"
    btn_type = "primary" if selected else "secondary"
    if st.button(
        btn_label,
        key=f"toggle_{name}",
        use_container_width=True,
        type=btn_type,
        help=persona["role"],
    ):
        st.session_state.enabled_personas[name] = not selected
        st.rerun()


def _render_book(title: str, body: str, footer: str = "") -> None:
    st.markdown(_book_html_block(title, body, footer), unsafe_allow_html=True)


def _render_downloads(title: str, body: str, footer: str = "") -> None:
    slug = _slugify(title)
    txt = f"{title}\n\n{body}\n"
    md = f"# {title}\n\n{body}\n"
    if footer:
        txt += f"\n---\n{footer}\n"
        md += f"\n---\n*{footer}*\n"
    standalone = _standalone_html(title, body, footer)

    c1, c2, c3, c4 = st.columns(4)
    with c1:
        st.download_button(
            "📄 Save as .txt",
            data=txt,
            file_name=f"{slug}.txt",
            mime="text/plain",
            use_container_width=True,
        )
    with c2:
        st.download_button(
            "📝 Save as .md",
            data=md,
            file_name=f"{slug}.md",
            mime="text/markdown",
            use_container_width=True,
        )
    with c3:
        st.download_button(
            "📖 Save as .html",
            data=standalone,
            file_name=f"{slug}.html",
            mime="text/html",
            use_container_width=True,
            help="Opens in any browser, looks like the book page, prints cleanly.",
        )
    with c4:
        # Copy-to-clipboard runs in a sandboxed iframe so the script
        # actually executes AND the payload doesn't leak as visible text
        # in the parent page.
        payload = title + "\n\n" + body
        if footer:
            payload += "\n\n" + footer
        payload_js = json.dumps(payload)  # safe JS string literal
        components.html(
            f"""
            <html><head><style>
              .copy-btn {{
                width: 100%;
                padding: 0.55em 0.6em;
                font-family: "Fredoka", system-ui, sans-serif;
                font-size: 0.95em;
                background: #ffffff;
                color: #4a3573;
                border: 1px solid #d6c6ee;
                border-radius: 999px;
                cursor: pointer;
                transition: background 0.15s ease;
              }}
              .copy-btn:hover {{ background: #f6efff; }}
              .copy-btn.copied {{
                background: #e6f4e6;
                border-color: #9bcfa0;
                color: #2c6b34;
              }}
            </style></head>
            <body style="margin:0;padding:0;background:transparent;">
              <button class="copy-btn" id="copy-btn">📋 Copy story</button>
              <script>
                const text = {payload_js};
                const btn = document.getElementById('copy-btn');
                btn.addEventListener('click', () => {{
                  navigator.clipboard.writeText(text).then(() => {{
                    btn.textContent = '✓ Copied!';
                    btn.classList.add('copied');
                    setTimeout(() => {{
                      btn.textContent = '📋 Copy story';
                      btn.classList.remove('copied');
                    }}, 1500);
                  }}, () => {{
                    btn.textContent = 'Copy failed';
                  }});
                }});
              </script>
            </body></html>
            """,
            height=46,
        )


def _render_score_breakdown(transcript: dict) -> None:
    final = transcript["final"]
    last = transcript["iterations"][-1]
    panel = last["panel"]

    with st.expander(
        f"📊 Judges' scorecard  ·  overall {final['final_score']}/5"
        f"  ·  {final['iterations_used']} iteration(s)"
        f"  ·  {final['wallclock_seconds']}s"
    ):
        if not panel:
            st.write("No judges ran (none were selected).")
            return
        cols = st.columns(min(3, max(1, len(panel))))
        for i, (persona_name, result) in enumerate(panel.items()):
            scores = result.get("scores", {})
            avg = (
                sum(s["score"] for s in scores.values()) / len(scores)
                if scores
                else 0.0
            )
            nick = PERSONA_NICKNAMES.get(persona_name, persona_name)
            with cols[i % len(cols)]:
                st.metric(f"{PERSONA_AVATARS.get(persona_name,'')} {nick}", f"{avg:.1f}/5")
                for crit, sc in scores.items():
                    st.caption(f"{crit}: {sc.get('score','?')}/5")
        st.divider()
        if final.get("variation"):
            v = final["variation"]
            st.caption(
                f"**Story shape**  ·  archetype: `{v.get('structural_archetype','?')}`"
                f"  ·  voice: `{v.get('voice','?')}`"
                f"  ·  spices: `{', '.join(v.get('narrative_spices') or ['(none)'])}`"
            )
        if final.get("brief_summary"):
            b = final["brief_summary"]
            ar = b.get("age_range") or {"min": 5, "max": 10}
            st.caption(
                f"**Audience**  ·  age range {ar.get('min','?')}-{ar.get('max','?')}"
                f"  ·  age lean {b.get('soft_age_lean','?')}"
                f"  ·  reading level `{b.get('reading_level','auto')}`"
            )
            st.caption(
                f"**Dials**  ·  darkness {b.get('darkness_dial','?')}"
                f"  ·  humor {b.get('humor_dial','?')}"
                f"  ·  stakes {b.get('stakes_dial','?')}"
            )
            blend = b.get("genre_blend") or []
            if blend:
                blend_str = ", ".join(
                    f"{int(round(g['weight']*100))}% {g['genre']}/{g.get('sub','')}"
                    for g in blend
                )
                st.caption(f"**Genre blend**  ·  {blend_str}")
        st.caption(f"Full transcript on disk: `{final.get('run_dir','?')}`")


def _make_progress_callback(progress_bar, status_box):
    """Returns a callback safe to pass into the pipeline."""
    def cb(stage: str, fraction: float, detail: str = "") -> None:
        pct = max(0, min(int(fraction * 100), 100))
        label = f"**{stage}**" + (f" — {detail}" if detail else "")
        try:
            progress_bar.progress(pct, text=label)
        except Exception:
            pass
        try:
            status_box.write(label)
        except Exception:
            pass
    return cb


# ----------------------------------------------------------------------- main

def main() -> None:
    st.set_page_config(
        page_title="Bedtime Story Studio",
        page_icon="🌙",
        layout="wide",
    )
    _init_state()

    # Inject fonts + theme
    st.markdown(FONT_LINKS, unsafe_allow_html=True)
    st.markdown(APP_CSS, unsafe_allow_html=True)
    st.markdown(BOOK_CSS, unsafe_allow_html=True)

    _render_sidebar()

    # Hero
    st.markdown(
        '<div class="kid-title">🌙 Bedtime Story Studio ✨</div>',
        unsafe_allow_html=True,
    )
    st.markdown(
        '<div class="kid-subtitle">'
        'Tell us what you want to hear — a friendly storyteller writes it, '
        'a panel of ten little judges checks it, and out comes a real little book.'
        '</div>',
        unsafe_allow_html=True,
    )

    # Story request
    st.markdown(
        '<div class="kid-section-header">'
        '<span class="glyph">📖</span> What kind of story tonight?'
        '</div>',
        unsafe_allow_html=True,
    )

    default = (
        "A story about a girl named Alice and her best friend Bob, who happens to be a cat."
    )
    user_input = st.text_area(
        "What kind of story do you want to hear?",
        value=st.session_state.last_input or default,
        height=110,
        placeholder="e.g. 'a spooky pirate adventure with a friendly ghost and lots of jokes'",
        label_visibility="collapsed",
    )

    # Progress slot lives directly under the text area
    progress_slot = st.container()

    # Audience controls (age + reading level), then judges
    age_range, reading_level = _render_audience_controls()

    btn_cols = st.columns([1.4, 1, 4])
    generate = btn_cols[0].button(
        "✨ Tell me a story", type="primary", use_container_width=True
    )
    clear = btn_cols[1].button("🧹 Clear", use_container_width=True)

    # Judge cards
    enabled = _render_judge_cards()

    if clear:
        st.session_state.transcript = None
        st.session_state.last_input = ""
        st.rerun()

    if generate:
        if not user_input.strip():
            st.error("Type a story idea first.")
            return
        if not enabled:
            st.error("Pick at least one judge card above.")
            return

        st.session_state.last_input = user_input
        with progress_slot:
            with st.status("✨ Cooking up your story...", expanded=True) as status:
                progress_bar = st.progress(0, text="starting...")
                status_box = st.empty()
                cb = _make_progress_callback(progress_bar, status_box)
                try:
                    transcript = generate_story(
                        user_input,
                        verbose=False,
                        progress_callback=cb,
                        enabled_personas=enabled,
                        user_age_range=age_range,
                        user_reading_level=reading_level,
                    )
                    st.session_state.transcript = transcript
                    status.update(
                        label=f"📖 Story ready  ·  score {transcript['final']['final_score']}/5",
                        state="complete",
                        expanded=False,
                    )
                except Exception as e:
                    status.update(label=f"Failed: {e}", state="error")
                    st.exception(e)
                    return

    if st.session_state.transcript:
        final = st.session_state.transcript["final"]
        footer = (
            f"score {final['final_score']}/5  ·  "
            f"{final['iterations_used']} iteration(s)  ·  "
            f"{final['wallclock_seconds']}s"
        )
        st.markdown(
            '<div class="kid-section-header">'
            '<span class="glyph">📚</span> Your story'
            '</div>',
            unsafe_allow_html=True,
        )
        _render_book(final["title"], final["body"], footer)
        _render_downloads(final["title"], final["body"], footer)

        if final.get("read_aloud_notes"):
            with st.expander("🎤 Read-aloud notes"):
                st.write(final["read_aloud_notes"])
        if final.get("refrain_or_motif"):
            st.caption(f"**Refrain / motif**: _{final['refrain_or_motif']}_")

        _render_score_breakdown(st.session_state.transcript)

        st.markdown(
            '<div class="kid-section-header">'
            '<span class="glyph">✏️</span> Want to change something?'
            '</div>',
            unsafe_allow_html=True,
        )
        st.caption(
            "Your feedback goes through the same revision loop the auto-judges use — "
            "the verifier confirms your change actually shows up before re-judging."
        )
        feedback = st.text_input(
            "Your feedback",
            placeholder="e.g. 'make it funnier' or 'add a dragon'",
            key="feedback_input",
            label_visibility="collapsed",
        )
        feedback_progress_slot = st.container()
        if st.button("✨ Apply my feedback", type="primary"):
            if not feedback.strip():
                st.error("Type a request first.")
            elif not enabled:
                st.error("Pick at least one judge card.")
            else:
                with feedback_progress_slot:
                    with st.status("✏️ Reworking your story...", expanded=True) as status:
                        progress_bar = st.progress(0, text="starting...")
                        status_box = st.empty()
                        cb = _make_progress_callback(progress_bar, status_box)
                        try:
                            st.session_state.transcript = revise_with_user_feedback(
                                st.session_state.transcript,
                                feedback,
                                progress_callback=cb,
                                enabled_personas=enabled,
                            )
                            status.update(
                                label="✨ Revision ready",
                                state="complete",
                                expanded=False,
                            )
                        except Exception as e:
                            status.update(label=f"Failed: {e}", state="error")
                            st.exception(e)
                            return
                st.rerun()


if __name__ == "__main__":
    main()
