# Screenshots to Capture for Submission

Start the app with `python -m streamlit run app.py` and open http://localhost:8501. Use **Win + Shift + S** (Snipping Tool) to capture each screen, and save the images in a `screenshots/` folder with the file names below.

> Tip: maximise the browser window first so the tables are not cut off. Reset the demo data before starting:
> `Copy-Item data\sample_feedback.csv data\feedback.csv -Force`

| # | File name | What to show |
|---|---|---|
| 1 | `01_dashboard.png` | 🏠 Home Dashboard: the 8 metric cards and the course-wise table |
| 2 | `02_dashboard_faculty_suggestions.png` | Scroll down: the faculty-wise summary and Common Student Suggestions |
| 3 | `03_submit_errors.png` | 📝 Submit Feedback: enter rating `9`, leave Comments empty, click Submit. Capture the red/yellow error messages. |
| 4 | `04_submit_success.png` | Fill everything correctly and submit. Capture the green "Feedback FB0031 … was saved" message. |
| 5 | `05_duplicate_blocked.png` | Submit again with the same Student ID and course. Capture the "already submitted" message. |
| 6 | `06_search_student.png` | 🔍 View Feedback: type `23CS1001` in the search box. Two records appear. |
| 7 | `07_filter_and_record.png` | Filter by course `Operating Systems` and scroll to the individual record card |
| 8 | `08_analysis.png` | 📊 Analyze Feedback: highest/lowest course boxes and the two charts |
| 9 | `09_themes_keywords.png` | Scroll down: sentiment counts, themes and keyword tables |
| 10 | `10_report.png` | 📄 Generate Reports: click Generate Report and capture the report with its "Generated on" time |
| 11 | `11_report_saved.png` | Click 💾 Save all and capture the three "Saved:" file paths |
| 12 | `12_tests_passing.png` | PowerShell after running `python -m unittest discover -s tests -v`, showing `Ran 41 tests … OK` |
| 13 | `13_folder_structure.png` | File Explorer (or VS Code) showing the project folder structure |

After capturing screenshots 4 and 5, reset the data again with the `Copy-Item` command above, so the submitted `feedback.csv` contains only the clean sample records.
