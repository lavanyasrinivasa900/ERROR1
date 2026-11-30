"""Measure retrieval quality on reworded student queries. Run: python evaluate.py"""
from pathlib import Path

from assistant import ErrorIndex, parse_records

# (what a student might type, expected record id, or None if not documented)
CASES = [
    ("NameError: name 'scroe' is not defined", "E001"),
    ('TypeError: can only concatenate str (not "float") to str', "E002"),
    ("TypeError: 'NoneType' object is not subscriptable", "E003"),
    ('Traceback (most recent call last):\n  File "/home/a/x.py", line 4, in <module>\n    print(a[9])\nIndexError: list index out of range', "E005"),
    ("KeyError: 'marks'", "E006"),
    ("ValueError: invalid literal for int() with base 10: '12.5'", "E007"),
    ("my program says division by zero", "E008"),
    ("AttributeError: 'int' object has no attribute 'append'", "E009"),
    ("ModuleNotFoundError: No module named 'numpy'", "E012"),
    ("FileNotFoundError: [Errno 2] No such file or directory: 'marks.csv'", "E013"),
    ("java.lang.NullPointerException at Main.main(Main.java:7)", "E016"),
    ("ArrayIndexOutOfBoundsException: Index 10 out of bounds for length 3", "E017"),
    ("Main.java:3: error: cannot find symbol", "E018"),
    ("segmentation fault", "E021"),
    ("undefined reference to `pow'", "E023"),
    ("Uncaught TypeError: Cannot read properties of undefined (reading 'id')", "E025"),
    ("ReferenceError: total is not defined", "E026"),
    ("Unknown column 'email' in 'field list'", "E030"),
    ("CUDA out of memory", None),
    ("git: fatal: not a git repository", None),
    ("how do I make pasta", None),
    ("kubernetes pod CrashLoopBackOff", None),
    # Harder: undocumented errors that resemble documented ones
    ("TypeError: unsupported operand type(s) for -: 'str' and 'int'", None),
    ("TypeError: 'int' object is not iterable", None),
    ("PermissionError: [Errno 13] Permission denied: 'a.txt'", None),
    ("java.lang.ArithmeticException: / by zero", None),
    ("OverflowError: math range error", None),
]

if __name__ == "__main__":
    path = Path(__file__).parent / "data" / "errors.json"
    index = ErrorIndex(parse_records(path.name, path.read_text()))
    top1 = top3 = rejected = 0
    known = sum(expected is not None for _, expected in CASES)
    for query, expected in CASES:
        results = index.search(query)
        ids = [r["id"] for _, r in results]
        if expected is None:
            rejected += not ids
            ok = not ids
        else:
            top1 += ids[:1] == [expected]
            top3 += expected in ids
            ok = ids[:1] == [expected]
        if not ok:
            got = [(r["id"], round(s, 2)) for s, r in results]
            print(f"MISS  expected {expected}: {query.splitlines()[-1]!r} -> {got}")
    print(f"Top-1 correct: {top1}/{known}")
    print(f"Top-3 correct: {top3}/{known}")
    print(f"Undocumented queries rejected: {rejected}/{len(CASES) - known}")
