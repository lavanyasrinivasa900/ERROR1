# Error Message Learning Assistant

Upload documented programming errors. Students paste an error and get the closest
documented cases, the likely issue, and the documented troubleshooting steps.

## Run it
Needs Python 3.10 or newer.

    python -m venv .venv
    source .venv/bin/activate        # Windows: .venv\Scripts\activate
    pip install -r requirements.txt
    streamlit run app.py

Then open http://localhost:8501. No API key is needed.

## Files
| File | Purpose |
|---|---|
| `assistant.py` | Load files, clean error text, search |
| `app.py` | Web screen |
| `data/errors.json` | 31 sample errors (Python, Java, C, JavaScript, SQL) |
| `data/upload_example.csv` | Example upload |
| `evaluate.py` | Measures search quality |
| `tests/` | Automated tests (`python -m pytest`) |

## Upload format
CSV or JSON with `language`, `error_type`, `error_message`, `explanation`,
`troubleshooting_steps` (CSV: separate steps with `|`; JSON: a list). `id` is optional.
Uploads are saved to `data/collection.json`; delete it to return to the sample set.
A record with the same language and message replaces the older one.

## How it works
1. The line naming the error is picked out of a pasted traceback.
2. Paths, numbers and quoted names are replaced, so `KeyError: 'age'` and `KeyError: 'marks'` match.
3. TF-IDF vectors (character and word n-grams) are compared by cosine similarity.
4. Records with a different exception class, or a low score, are dropped.
5. Only text from the documents is shown. Nothing is generated.

## Limitations
- Matching is based on wording, not meaning. "My loop goes past the end of the array" finds nothing.
- An undocumented error of the same class (e.g. another `TypeError`) can still show a
  neighbour, marked "Closest documented error" with a warning.
- The sample explanations are starter content: have an instructor review them.
- `evaluate.py` cases were written by the same author as the data and used while tuning,
  so scores are optimistic. Test with real student errors.
- No logins: anyone using the app can upload. Intended for local or classroom use.

## Next steps
- Collect real student errors and add them to `evaluate.py`.
- Replace TF-IDF with sentence embeddings to handle plain-English descriptions.
- Add an instructor password and a log of unmatched queries.
