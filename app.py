import json
from pathlib import Path

import streamlit as st

from assistant import ErrorIndex, merge_records, parse_records, same_pattern

BASE = Path(__file__).parent / "data"
SAMPLE = BASE / "errors.json"
SAVED = BASE / "collection.json"   # created after the first upload


def load_collection():
    path = SAVED if SAVED.exists() else SAMPLE
    return parse_records(path.name, path.read_text(encoding="utf-8"))


def show_record(record):
    st.markdown("**Documented error**")
    st.code(record["error_message"], language=None)
    st.markdown("**Likely issue**")
    st.text(record["explanation"])
    st.markdown("**Troubleshooting steps**")
    for n, step in enumerate(record["troubleshooting_steps"], 1):
        st.text(f"{n}. {step}")
    st.caption(f"Source: record {record['id']}")


st.set_page_config(page_title="Error Message Learning Assistant", page_icon="🐞")
st.title("Error Message Learning Assistant")

try:
    records = load_collection()
except (OSError, ValueError) as e:
    st.error(f"Could not load the collection: {e}")
    st.stop()

with st.sidebar:
    st.header("Add documented errors")
    st.caption("CSV or JSON with: language, error_type, error_message, explanation, "
               "troubleshooting_steps (separate CSV steps with |).")
    files = st.file_uploader("Upload files", type=["csv", "json"], accept_multiple_files=True)
    if st.button("Add to collection", disabled=not files):
        updated, problems = records, []
        for f in files:
            try:
                updated = merge_records(updated, parse_records(f.name, f.getvalue()))
            except ValueError as e:
                problems.append(f"{f.name}: {e}")
        if updated is not records:
            SAVED.write_text(json.dumps(updated, indent=2), encoding="utf-8")
            st.success(f"{len(updated) - len(records)} new records added; "
                       f"collection now has {len(updated)}.")
            records = updated
        for p in problems:
            st.error(p)
    st.divider()
    st.metric("Documented errors", len(records))

query = st.text_area("Paste your error message or full traceback", height=160,
                     placeholder="IndexError: list index out of range")
languages = sorted({r["language"] for r in records})
language = st.selectbox("Language", ["Any"] + languages)

if st.button("Find similar errors", type="primary"):
    if not query.strip():
        st.warning("Enter an error message first.")
    else:
        results = ErrorIndex(records).search(query, None if language == "Any" else language)
        if not results:
            st.info("No similar documented error was found. Try pasting the exact last line of "
                    "the error, or ask your instructor to add it to the collection.")
        else:
            score, best = results[0]
            if same_pattern(query, best):
                label = "Matching documented error"
            else:
                label = "Closest documented error"
            st.subheader(f"{label}: {best['error_type']} ({best['language']})")
            if not same_pattern(query, best):
                st.warning("This is not an exact match. Compare the message below with yours "
                           "before following the steps.")
            st.progress(score, text=f"Similarity score {score:.2f} (not a probability)")
            show_record(best)
            if len(results) > 1:
                st.subheader("Other similar errors")
                for score, r in results[1:]:
                    with st.expander(f"{r['language']} · {r['error_message']} · {score:.2f}"):
                        show_record(r)
