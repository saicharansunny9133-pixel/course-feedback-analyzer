# How the Course Feedback Analyzer Works

This guide is for your mentor evaluation. Read it once from start to finish and you will be able to explain every part of the project.

---

## 1. The Big Picture

```
 ┌──────────────┐  raw input   ┌────────────────────┐  validated  ┌────────────┐
 │   app.py     │ ───────────▶ │ feedback_manager.py│ ──────────▶ │ storage.py │──▶ data/feedback.csv
 │ (Streamlit   │              │  FeedbackManager   │             │ CSV + JSON │──▶ data/config.json
 │  interface)  │ ◀─────────── │                    │ ◀────────── │            │
 └──────┬───────┘   records    └─────────┬──────────┘   records   └────────────┘
        │                                │ uses
        │                        ┌───────▼───────┐
        │                        │ validation.py │  (rules + error messages)
        │                        └───────────────┘
        │ records       ┌─────────────┐  results   ┌──────────────────────┐
        └─────────────▶ │ analysis.py │ ─────────▶ │ report_generator.py  │──▶ reports/*.txt|csv|json
                        └─────────────┘            └──────────────────────┘
```

Each file has **one job**. This is called *modular programming* or *separation of concerns*:

| File | Its one job | Main functions/classes |
|---|---|---|
| `app.py` | Show pages and read user input | `page_dashboard`, `page_submit`, `page_view`, `page_analyze`, `page_reports`, `main` |
| `feedback_manager.py` | Business rules: submit, duplicates, search, filter | `class FeedbackManager` |
| `validation.py` | Decide if an input is acceptable | `validate_rating`, `validate_comments`, `validate_feedback`, `ValidationError` |
| `storage.py` | Read and write files safely | `load_config`, `load_feedback`, `append_feedback`, `backup_corrupt_file` |
| `analysis.py` | Calculate statistics from records | `average`, `classify_sentiment`, `theme_counts`, `course_summary`, `analyze` |
| `report_generator.py` | Turn the analysis into a report file | `generate_report`, `report_to_text`, `report_to_csv`, `export_report` |

Because the interface never touches files directly, you could replace Streamlit with a command-line menu without changing any other module.

---

## 2. What Happens When a Student Submits Feedback

1. **The user fills the form** in `app.py → page_submit()`. Streamlit gives us the values as Python variables.
2. Clicking **Submit** calls `manager.submit(raw_dictionary)`.
3. `FeedbackManager.submit()` calls `validate_feedback()` from `validation.py`.
   - Each field has its own function, e.g. `validate_rating(value)`.
   - A function either **returns a cleaned value** (e.g. `" 23cs1001 "` becomes `"23CS1001"`) or **raises `ValidationError`** with a message.
   - `validate_feedback` catches each error with `try/except`, so **all** problems are collected and shown together.
4. If there are errors, nothing is saved, and the app shows each message in a yellow box.
5. If the input is valid, the manager:
   - re-uses the existing spelling of the course/faculty name (`_match_existing`), so "data structures" counts as "Data Structures",
   - checks for a **duplicate** (`is_duplicate`): same student ID and same course already exists,
   - creates the next ID (`FB0031`) and a timestamp (`datetime.now()`),
   - calls `storage.append_feedback()`, which opens the CSV in **append mode `"a"`**, so earlier rows are never overwritten.
6. The app shows a success message, clears the form and the sidebar count goes up.

## 3. What Happens When the App Starts

`FeedbackManager.__init__` calls `load()`:

1. Creates the `data/` folder if it is missing (`os.makedirs(..., exist_ok=True)`).
2. `load_config()` reads `config.json`:
   - missing → a default file is created,
   - invalid JSON → the bad file is renamed to `config_corrupt_<time>.json`, defaults are restored, and a warning appears in the sidebar.
3. `load_feedback()` reads `feedback.csv` with `csv.DictReader`:
   - missing or empty → a new file with only the header row is created,
   - wrong header or unreadable bytes → the file is backed up as `feedback_corrupt_<time>.csv` and a fresh one is created,
   - **each row is validated again**; a bad row (e.g. rating 9 or a missing column) is skipped with a warning, while good rows are kept.

Streamlit re-runs `app.py` on every click, and `main()` creates a fresh `FeedbackManager` each time. So the screen always shows what is actually saved on disk.

## 4. How the Analysis Works (`analysis.py`)

Every number can be explained with simple maths. There is no "black box" AI.

| Result | How it is calculated |
|---|---|
| Average rating | `sum(values) / len(values)`, rounded to 2 decimals. An empty list gives `0.0` instead of crashing with a divide-by-zero error. |
| Overall score of one feedback | Average of its 3 ratings, e.g. (5 + 4 + 4) / 3 = 4.33 |
| Highest / lowest course | Courses are grouped (`_group_by`), each course's average overall score is calculated, the list is sorted, and the first and last items are taken |
| Submissions per course | Length of each group |
| **Sentiment** | `combined = (overall − 3) + 0.5 × keyword_score`. The keyword score is +1 for each positive word ("clear", "helpful") and −1 for each negative word ("boring", "rushed"). "not" before a word flips it, and "too fast" counts as negative. ≥ 1 is Positive, ≤ −1 is Negative, anything else is Neutral. |
| **Themes** | Each theme (e.g. "Pace of teaching") has a keyword list. A comment counts towards a theme if it contains one of those words. Each comment counts once per theme. |
| Keywords | Words are lower-cased, stop-words ("the", "and", "was") are removed, and the rest are counted with `collections.Counter` |
| Common phrases | Two-word phrases inside one sentence, e.g. "practice problems", kept if they appear in at least 2 comments |
| **Suggestions** | Comments are split into sentences. A sentence that contains a "request" word (should, please, more, need, add, improve…) is treated as a suggestion. Repeated two-word topics inside suggestions are counted. |

**Worked sentiment example:**

> Ratings 2, 2, 3 (overall 2.33) with the comment "Lectures rushed and not clear."

- Rating part: 2.33 − 3 = **−0.67**
- Keyword score: "rushed" = −1, "not clear" = −1, total −2, so the keyword part is 0.5 × −2 = **−1.0**
- Combined: −0.67 − 1.0 = **−1.67**, which is **Negative**

## 5. How Reports Work (`report_generator.py`)

1. `generate_report(records, course, faculty)` runs `analyze()` and adds the title, filters and `generated_at` (current date and time).
2. Three converters turn the same report into different formats:
   - `report_to_text` – fixed-width tables for reading on screen or printing
   - `report_to_csv` – labelled sections that open in Excel (`csv.writer`)
   - `report_to_json` – full structured data (`json.dumps`)
3. `export_report(report, "txt"|"csv"|"json")` saves the report as `reports/feedback_report_YYYYMMDD_HHMMSS.<ext>`. The timestamp in the name means a new report never overwrites an old one.

---

## 6. Python Concepts Used (with where to find them)

| Concept | Example in the project |
|---|---|
| Variables & data types (str, int, float, bool, None) | `RATING_MIN = 1`, `avg = 3.66`, `value=None` for empty ratings |
| Conditional statements | `if rating < low or rating > high:` in `validate_rating` |
| Loops (`for`, comprehensions) | `for line_number, row in enumerate(rows, start=2)` in `load_feedback` |
| Functions (parameters, default values, return) | `validate_rating(value, label="Rating", low=1, high=5)` |
| Lambda functions | `checks[field] = lambda v, label=label: validate_rating(...)` |
| Lists | `self.records` – a list of every feedback dictionary |
| Dictionaries | Each record is a dict: `{"student_id": "23CS1001", "course_rating": 5, ...}` |
| Sets | `seen_ids`, `seen_pairs` – fast duplicate detection while loading |
| Tuples | Functions return `(record, errors)` and `(records, warnings)` |
| String methods & f-strings | `.strip()`, `.upper()`, `.casefold()`, `f"FB{number:04d}"` |
| Regular expressions (`re`) | `STUDENT_ID_PATTERN = re.compile(r"^[A-Z0-9][A-Z0-9/-]{2,19}$")` |
| File handling | `open(path, "a", newline="", encoding="utf-8")` – append mode |
| CSV module | `csv.DictReader` to read, `csv.DictWriter.writerow` to append |
| JSON module | `json.load` for the config, `json.dumps` for JSON reports |
| Exception handling | `try / except (json.JSONDecodeError, UnicodeDecodeError, ValueError)` in `load_config` |
| Custom exception | `class ValidationError(ValueError)` |
| Object-oriented programming | `class FeedbackManager` with attributes (`records`, `config`) and methods (`submit`, `filter_records`) |
| `@staticmethod` | `FeedbackManager._match_existing`, `_unique_sorted` |
| Modules & imports | 6 modules importing each other: `from validation import validate_feedback` |
| Standard library | `datetime`, `os`, `collections.Counter`, `io.StringIO` |
| Sorting with `key=` | `rows.sort(key=lambda row: (-row["Overall Average"], ...))` |
| Unit testing | `unittest.TestCase`, `assertEqual`, `assertRaises`, temporary folders |

---

## 7. Likely Mentor Questions and Answers

**Q: Why CSV for records and JSON for configuration?**
CSV is a simple table that opens in Excel and suits rows of the same shape. New rows can be appended without rewriting the file. JSON suits nested settings, such as lists of courses and number limits, and Python reads it straight into a dictionary.

**Q: How do you make sure old data is never overwritten?**
New feedback is written with `open(..., "a")` (append mode), which only adds a line at the end. The file is never opened in write mode `"w"` during normal use. The only exception is creating a brand-new empty file.

**Q: What happens if someone edits the CSV by hand and breaks it?**
On load, every row is validated again. Bad rows are skipped and listed as warnings in the sidebar, while good rows still load. If the whole file is unreadable or the header is wrong, it is renamed to a `_corrupt_` backup (never deleted) and a new file is started.

**Q: How do you prevent duplicate feedback?**
Before saving, `is_duplicate()` checks whether any record has the same student ID and the same course (ignoring letter case). The check also runs when loading, in case the file was edited by hand.

**Q: Why are ratings a number box and not a slider?**
A slider would make invalid ratings impossible to enter, so the validation could never be demonstrated. With a number box, the program's own validation catches values like 0, 9 or 4.5 and explains the problem. That matches the brief's requirement to "handle incorrect inputs without crashing".

**Q: How is sentiment decided? Is it AI?**
No. It is a transparent rule: the rating sets the base, and positive/negative words in the comment adjust it (see section 4). This is easy to verify by hand. A future version could use a library such as NLTK VADER.

**Q: How is the highest-rated course decided?**
By the course's average *overall* score (the mean of the course, teaching and content ratings), so all three aspects count. Ties are broken by the number of submissions, then alphabetically.

**Q: How did you test the project?**
There are 41 automated tests (`python -m unittest discover -s tests -v`):

- 32 test the logic: validation, storage, corruption handling, calculations, reports, search.
- 9 run the real Streamlit app headlessly and press its buttons.

The app was also tested by hand in a browser. Testing found real bugs, and they were fixed (see `docs/TEST_RESULTS.md`).

**Q: What would you improve next?**
Admin login, semester-wise trend comparison, PDF reports, an SQLite database for large data, and better sentiment analysis.

**Q: Why Streamlit?**
It turns a Python script into a web page without HTML, CSS or JavaScript, so the whole project stays in Python. It runs locally and is free.
