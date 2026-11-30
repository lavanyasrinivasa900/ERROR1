"""Core logic: load documented errors, find similar ones, report them.

Every explanation and step shown to students comes from the uploaded documents.
Nothing is generated, so the assistant cannot invent a fix.
"""
import csv
import io
import json
import re

from sklearn.feature_extraction.text import TfidfVectorizer
from sklearn.metrics.pairwise import cosine_similarity

REQUIRED = ["language", "error_type", "error_message", "explanation", "troubleshooting_steps"]

# Scores below MIN_SCORE are treated as "not documented". The value was tuned on the
# small sample collection; re-check it with evaluate.py if your data changes.
MIN_SCORE = 0.22

EXCEPTION_NAME = re.compile(r"\b[A-Z]\w*(?:Error|Exception)\b")


def parse_records(filename, content):
    """Turn an uploaded CSV or JSON file (text or bytes) into clean records."""
    if isinstance(content, bytes):
        try:
            content = content.decode("utf-8-sig")
        except UnicodeDecodeError:
            raise ValueError("The file is not UTF-8 text. Save it as UTF-8 and upload again.")
    name = filename.lower()
    if name.endswith(".json"):
        try:
            rows = json.loads(content)
        except json.JSONDecodeError as e:
            raise ValueError(f"Invalid JSON: {e}")
        if not isinstance(rows, list):
            raise ValueError("A JSON file must contain a list of error records.")
    elif name.endswith(".csv"):
        rows = list(csv.DictReader(io.StringIO(content)))
    else:
        raise ValueError("Only .csv and .json files are supported.")
    if not rows:
        raise ValueError("The file contains no records.")

    records = []
    for number, row in enumerate(rows, start=1):
        if not isinstance(row, dict):
            raise ValueError(f"Record {number} is not an object.")
        missing = [f for f in REQUIRED if not row.get(f) or not str(row[f]).strip()]
        if missing:
            raise ValueError(f"Record {number} is missing: {', '.join(missing)}")
        steps = row["troubleshooting_steps"]
        if isinstance(steps, str):
            steps = steps.split("|")  # CSV: steps are separated by |
        steps = [str(s).strip() for s in steps if str(s).strip()]
        if not steps:
            raise ValueError(f"Record {number} has no troubleshooting steps.")
        record = {f: str(row[f]).strip() for f in REQUIRED[:-1]}
        record["troubleshooting_steps"] = steps
        record["source"] = filename
        record["id"] = str(row.get("id") or f"{filename}#{number}")
        records.append(record)
    return records


def merge_records(existing, new):
    """Add new records; a record with the same language and message replaces the old one."""
    def key(r):
        return (r["language"].lower(), " ".join(r["error_message"].lower().split()))

    merged = {key(r): r for r in existing}
    for r in new:
        merged[key(r)] = r
    return list(merged.values())


def normalise(text):
    """Remove details that differ between students (paths, line numbers, values)."""
    text = re.sub(r'File "[^"]*", line \d+(, in \S+)?', " ", text)
    text = re.sub(r"(?:[A-Za-z]:\\|/)[\w.\-\\/]+", " ", text)   # file paths
    text = re.sub(r"['`][^'`\n]{0,80}'|\"[^\"\n]{0,80}\"", " QUOTED ", text)  # names/values
    text = re.sub(r"\b\d+\b", " NUM ", text)
    return " ".join(text.lower().split())


def key_line(query):
    """From a pasted traceback, pick the line that actually names the error."""
    lines = [line.strip() for line in query.splitlines() if line.strip()]
    pattern = re.compile(r"(\b\w*(Error|Exception)\b|\berror\b|fault|undefined reference)", re.I)
    for line in reversed(lines):
        if pattern.search(line) and not line.startswith(("at ", "File ")):
            return line
    return " ".join(lines)


def same_pattern(query, record):
    """True when the messages differ only in names, values, numbers or paths."""
    def words(text):
        return re.findall(r"\w+", normalise(text))

    return words(key_line(query)) == words(record["error_message"])


class ErrorIndex:
    def __init__(self, records):
        if not records:
            raise ValueError("The collection is empty.")
        self.records = records
        messages = [normalise(r["error_message"]) for r in records]
        documents = [
            normalise(f'{r["error_type"]} {r["error_message"]} {r["explanation"]}')
            for r in records
        ]
        # Character n-grams tolerate typos; word n-grams capture plain-English descriptions.
        self.char_vec = TfidfVectorizer(analyzer="char_wb", ngram_range=(3, 5), sublinear_tf=True)
        self.word_vec = TfidfVectorizer(ngram_range=(1, 2), stop_words="english", sublinear_tf=True)
        self.char_matrix = self.char_vec.fit_transform(messages)
        self.word_matrix = self.word_vec.fit_transform(documents)

    def search(self, query, language=None, top_k=3):
        """Return up to top_k (score, record) pairs above MIN_SCORE, best first."""
        if not query or not query.strip():
            return []
        line = key_line(query)
        char = cosine_similarity(self.char_vec.transform([normalise(line)]), self.char_matrix)[0]
        word = cosine_similarity(self.word_vec.transform([normalise(line)]), self.word_matrix)[0]
        asked = set(EXCEPTION_NAME.findall(line))
        results = []
        for i, r in enumerate(self.records):
            if language and r["language"].lower() != language.lower():
                continue
            # A different exception class is a different problem, however similar the words.
            if asked and not asked & set(EXCEPTION_NAME.findall(
                    f'{r["error_type"]} {r["error_message"]}')):
                continue
            score = 0.65 * char[i] + 0.35 * word[i]
            # Bonus when the student's message names the same error type.
            if re.search(rf"(?<!\w){re.escape(r['error_type'])}(?!\w)", line, re.I):
                score += 0.15
            score = min(float(score), 1.0)
            if score >= MIN_SCORE:
                results.append((score, r))
        results.sort(key=lambda pair: pair[0], reverse=True)
        return results[:top_k]
