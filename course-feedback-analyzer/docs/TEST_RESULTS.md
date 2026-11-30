# Test Cases and Results

**Date tested:** 19 Nov 2026 · **Python 3.14.3** · **Streamlit 1.67.0** · **Windows 11**

**Command:** `python -m unittest discover -s tests -v`

**Result:** `Ran 41 tests ... OK` (41 passed, 0 failed)

Every automated test runs in a temporary folder, so it never changes the real `data/` files.

## A. Required Test Scenarios

| # | Scenario | How it was tested | Expected result | Result |
|---|---|---|---|---|
| 1 | Submit valid feedback | `test_s1_*` (3 tests), `test_submit_valid_feedback_through_form`, `test_submit_with_new_course_using_other_option`, manual browser test | Saved with ID `FB00xx` and timestamp; ID upper-cased; ratings stored as integers; form clears | ✅ Pass |
| 2 | Empty fields | `test_s2_*` (4 tests), `test_submit_empty_form_shows_errors`, manual browser test | Nothing saved; all 8 errors listed at once, e.g. "Student name cannot be empty." | ✅ Pass |
| 3 | Ratings below 1 or above 5 | `test_s3_*` (4 tests), `test_submit_out_of_range_rating_and_duplicate`, manual test (entered 9) | "Course rating must be between 1 and 5 (you entered 9)." Values such as 0, 6, 4.5, "abc" and blank are also rejected | ✅ Pass |
| 4 | Duplicate feedback | `test_s4_*` (3 tests), UI duplicate test | Same student + same course is rejected even with different letter case. The same student may review a different course. Duplicate rows inside the file are skipped. | ✅ Pass |
| 5 | Restart and check saved data | `test_s5_*` (2 tests). Manual: stopped the server, saved record FB0031, restarted; the dashboard showed 31 records | Records reload exactly; new records are appended; files are created automatically | ✅ Pass |
| 6 | Reports with many records | `test_s6_*` (3 tests), `test_generate_and_save_report`, manual browser test | Averages match hand calculation; TXT/CSV/JSON files created with "Generated on" date and time | ✅ Pass |
| 7 | Reports with no feedback | `test_s7_*` (2 tests), `test_every_page_opens_with_empty_data` | "No feedback records found…" message, no crash; all pages open with an empty dataset | ✅ Pass |
| 8 | Search and filter | `test_s8_*` (3 tests), `test_view_page_search_and_filters` | ID search (full and partial), course filter, faculty filter, combined filters, single-record view | ✅ Pass |
| 9 | Missing or corrupted files | `test_s9_*` (6 tests) | Missing folder or file is created. Invalid `config.json` and a CSV with a wrong header or binary garbage are backed up as `*_corrupt_<time>` and replaced. Bad rows are skipped with a warning while good rows are kept. An empty CSV works. | ✅ Pass |

### Hand Check of Scenario 6

The test data has these ratings:

| Rating | Values | Average |
|---|---|---|
| Course | 5, 4, 2, 2 | 13 / 4 = **3.25** |
| Teaching | 5, 5, 1, 2 | 13 / 4 = **3.25** |
| Content | 5, 4, 2, 3 | 14 / 4 = **3.50** |

The app reported exactly these values. "Python Programming" was correctly identified as the highest-rated course.

## B. Manual Browser Testing (real app at http://localhost:8501)

| Step | Observation | Result |
|---|---|---|
| Open dashboard | 30 records; overall average 3.66; positive 16; negative 6; course and faculty tables show | ✅ |
| Submit with rating 9, content rating blank, comments blank | Red "not saved" box with exactly 3 problems listed | ✅ |
| Correct the values and submit | "Feedback FB0031 … was saved"; sidebar count went from 30 to 31 | ✅ |
| Form clears after saving | **Bug found:** the old values stayed in the form. **Fixed** (see below) and re-tested with FB0032: all fields empty | ✅ after fix |
| View Feedback | Table of all records, search box and filters work | ✅ |
| Analyze Feedback | Highest: Python Programming; lowest: Engineering Mathematics III; charts render | ✅ |
| Generate Reports → Save all | 3 files written to `reports/` with a timestamp; no browser console errors | ✅ |

The two test entries were removed afterwards by restoring `data/sample_feedback.csv`.

## C. Bugs Found and Fixed During Testing

| Bug | Cause | Fix |
|---|---|---|
| The form kept old values after a successful submit (real browser only) | Deleting widget keys from `st.session_state` doesn't reset what the browser shows | Every form field is now set back to an explicit empty value (`FORM_DEFAULTS` in `app.py`). A test checks this. |
| Comments with "examples" were counted under the "Exams & evaluation" theme | Prefix matching: "examples" starts with "exam" | Keywords now match whole words, and only keywords ending in `*` match as prefixes. Test: `test_examples_is_not_counted_as_exam_theme`. |
| Nonsense phrases such as "examples add" | Phrases were built across sentence boundaries | Phrases are now built inside one sentence only |
| "more practice problems" counted as negative | "problem" was in the negative word list | Removed from the negative word list |
| Too many middling comments were labelled positive | Positive/negative cut-offs (±0.5) were too loose | Cut-offs changed to ±1. Test: `test_sentiment_rules`. |
| Inconsistent decimals in text tables (4.0 vs 4.67) | Floats printed as-is | All averages are formatted with 2 decimals |
| Report buttons cut off on narrow screens | Labels were too long | Labels shortened to "⬇️ TXT", "⬇️ CSV", "⬇️ JSON" and "💾 Save all" |
