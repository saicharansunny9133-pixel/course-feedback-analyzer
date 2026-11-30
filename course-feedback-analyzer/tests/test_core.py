"""
Unit tests for validation, storage, FeedbackManager, analysis and reports.

Run from the project folder:   python -m unittest discover -s tests -v

Every test works in a temporary folder, so the real data/ files are never touched.
Test names start with the scenario number from the project brief (S1 ... S9).
"""

import csv
import json
import os
import sys
import tempfile
import unittest

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

import storage  # noqa: E402
from analysis import analyze, classify_sentiment, theme_counts  # noqa: E402
from feedback_manager import FeedbackManager  # noqa: E402
from report_generator import (export_report, generate_report, report_to_csv,  # noqa: E402
                              report_to_json, report_to_text)
from validation import ValidationError, validate_comments, validate_rating, validate_student_id  # noqa: E402


def valid_entry(**changes):
    entry = {
        "student_name": "Ananya Sharma", "student_id": "23cs1001",
        "course_name": "Data Structures", "faculty_name": "Dr. Ramesh Kumar",
        "course_rating": 5, "teaching_rating": "4", "content_rating": 4.0,
        "comments": "Clear explanations. Please add more practice problems.",
    }
    entry.update(changes)
    return entry


class TempFolderTest(unittest.TestCase):
    def setUp(self):
        self.temp = tempfile.TemporaryDirectory()
        self.data_dir = os.path.join(self.temp.name, "data")

    def tearDown(self):
        self.temp.cleanup()

    def manager(self):
        return FeedbackManager(self.data_dir)


class S1_ValidFeedback(TempFolderTest):
    def test_s1_valid_feedback_is_saved_and_cleaned(self):
        record, errors = self.manager().submit(valid_entry())
        self.assertEqual(errors, {})
        self.assertEqual(record["feedback_id"], "FB0001")
        self.assertEqual(record["student_id"], "23CS1001")          # upper-cased
        self.assertEqual(record["teaching_rating"], 4)                # "4" -> 4
        self.assertEqual(record["content_rating"], 4)                 # 4.0 -> 4
        self.assertRegex(record["submitted_at"], r"^\d{4}-\d{2}-\d{2} \d{2}:\d{2}:\d{2}$")

    def test_s1_multiple_students_get_sequential_ids(self):
        m = self.manager()
        ids = [m.submit(valid_entry(student_id=f"23CS10{i:02d}"))[0]["feedback_id"] for i in range(3)]
        self.assertEqual(ids, ["FB0001", "FB0002", "FB0003"])

    def test_s1_course_spelling_is_reused(self):
        m = self.manager()
        m.submit(valid_entry())
        record, _ = m.submit(valid_entry(student_id="23CS1002", course_name="  data   STRUCTURES "))
        self.assertEqual(record["course_name"], "Data Structures")


class S2_EmptyFields(TempFolderTest):
    def test_s2_all_empty_fields_reported_together(self):
        empty = {key: "" for key in valid_entry()}
        record, errors = self.manager().submit(empty)
        self.assertIsNone(record)
        self.assertEqual(len(errors), 8)
        self.assertIn("Student name cannot be empty", errors["student_name"])
        self.assertIn("Student ID cannot be empty", errors["student_id"])
        self.assertIn("Course name cannot be empty", errors["course_name"])
        self.assertIn("Comments cannot be empty", errors["comments"])

    def test_s2_whitespace_and_placeholder_comments_rejected(self):
        for bad in ["   ", "na", "N/A", "-", "....", "12345678901", "ok."]:
            with self.assertRaises(ValidationError, msg=bad):
                validate_comments(bad)
        with self.assertRaises(ValidationError):
            validate_comments("too short")  # 9 characters, minimum is 10

    def test_s2_invalid_name_and_id_characters(self):
        _, errors = self.manager().submit(valid_entry(student_name="Ananya123", student_id="23 CS#1"))
        self.assertIn("student_name", errors)
        self.assertIn("student_id", errors)
        self.assertEqual(validate_student_id(" 23cs-1001 "), "23CS-1001")

    def test_s2_nothing_written_when_invalid(self):
        m = self.manager()
        m.submit(valid_entry(student_name=""))
        self.assertEqual(self.manager().records, [])


class S3_RatingRange(unittest.TestCase):
    def test_s3_out_of_range_ratings_rejected(self):
        for bad in [0, -1, 6, 10, "0", "6", "99"]:
            with self.assertRaises(ValidationError, msg=bad):
                validate_rating(bad)

    def test_s3_non_integer_ratings_rejected(self):
        for bad in [None, "", "abc", "4.5", 3.5, True, "five"]:
            with self.assertRaises(ValidationError, msg=bad):
                validate_rating(bad)

    def test_s3_valid_ratings_accepted(self):
        self.assertEqual([validate_rating(v) for v in [1, "2", " 3 ", 4.0, 5]], [1, 2, 3, 4, 5])

    def test_s3_error_message_is_meaningful(self):
        with self.assertRaises(ValidationError) as ctx:
            validate_rating(7, "Course rating")
        self.assertEqual(str(ctx.exception), "Course rating must be between 1 and 5 (you entered 7).")


class S4_Duplicates(TempFolderTest):
    def test_s4_same_student_same_course_rejected(self):
        m = self.manager()
        m.submit(valid_entry())
        record, errors = m.submit(valid_entry(student_id=" 23CS1001", course_name="data structures"))
        self.assertIsNone(record)
        self.assertIn("already submitted", errors["duplicate"])
        self.assertEqual(len(m.records), 1)

    def test_s4_same_student_different_course_allowed(self):
        m = self.manager()
        m.submit(valid_entry())
        _, errors = m.submit(valid_entry(course_name="Operating Systems"))
        self.assertEqual(errors, {})

    def test_s4_duplicate_rows_in_file_skipped_on_load(self):
        m = self.manager()
        m.submit(valid_entry())
        with open(m.csv_path, "a", newline="", encoding="utf-8") as f:
            row = dict(m.records[0], feedback_id="FB0099")
            csv.DictWriter(f, fieldnames=storage.CSV_FIELDS).writerow(row)
        reloaded = self.manager()
        self.assertEqual(len(reloaded.records), 1)
        self.assertTrue(any("duplicate" in w for w in reloaded.warnings))


class S5_Persistence(TempFolderTest):
    def test_s5_files_created_automatically(self):
        m = self.manager()
        self.assertTrue(os.path.exists(m.csv_path))
        self.assertTrue(os.path.exists(m.config_path))
        with open(m.csv_path, encoding="utf-8") as f:
            self.assertEqual(f.readline().strip().split(","), storage.CSV_FIELDS)

    def test_s5_data_survives_restart_and_is_appended(self):
        first = self.manager()
        first.submit(valid_entry())
        second = self.manager()  # simulates restarting the app
        self.assertEqual(len(second.records), 1)
        second.submit(valid_entry(student_id="23CS1002"))
        third = self.manager()
        self.assertEqual([r["feedback_id"] for r in third.records], ["FB0001", "FB0002"])
        self.assertEqual(third.records[0], first.records[0])


class S6_S7_Reports(TempFolderTest):
    def sample_manager(self):
        m = self.manager()
        rows = [
            ("23CS1", "Python Programming", "Ms. Priya Nair", 5, 5, 5, "Excellent teaching and clear examples."),
            ("23CS2", "Python Programming", "Ms. Priya Nair", 4, 5, 4, "Good course. Please add more practice problems."),
            ("23CS3", "Engineering Maths", "Dr. Suresh Iyer", 2, 1, 2, "Lectures rushed and confusing. Need more practice problems."),
            ("23CS4", "Engineering Maths", "Dr. Suresh Iyer", 2, 2, 3, "Boring lectures. More solved examples please."),
        ]
        for sid, course, faculty, c, t, ct, comment in rows:
            _, errors = m.submit(valid_entry(student_id=sid, course_name=course, faculty_name=faculty,
                                             course_rating=c, teaching_rating=t, content_rating=ct,
                                             comments=comment))
            self.assertEqual(errors, {})
        return m

    def test_s6_calculations_are_correct(self):
        a = analyze(self.sample_manager().records)
        self.assertEqual(a["total"], 4)
        self.assertEqual(a["avg_course_rating"], 3.25)     # (5+4+2+2)/4
        self.assertEqual(a["avg_teaching_rating"], 3.25)   # (5+5+1+2)/4
        self.assertEqual(a["avg_content_rating"], 3.5)     # (5+4+2+3)/4
        self.assertEqual(a["highest_rated_course"]["Course"], "Python Programming")
        self.assertEqual(a["lowest_rated_course"]["Course"], "Engineering Maths")
        self.assertEqual(a["submissions_per_course"], {"Python Programming": 2, "Engineering Maths": 2})
        self.assertEqual(a["sentiment"], {"Positive": 2, "Neutral": 0, "Negative": 2})
        self.assertIn(("practice problems", 2), a["common_phrases"])
        self.assertIn(("practice problems", 2), a["common_suggestions"])
        self.assertEqual(dict(a["themes"])["Examples & practice"], 4)

    def test_s6_report_exports_in_all_formats(self):
        report = generate_report(self.sample_manager().records)
        reports_dir = os.path.join(self.temp.name, "reports")
        paths = [export_report(report, fmt, reports_dir) for fmt in ("txt", "csv", "json")]
        for path in paths:
            self.assertTrue(os.path.getsize(path) > 0)
        with open(paths[2], encoding="utf-8") as f:
            data = json.load(f)
        self.assertEqual(data["analysis"]["total"], 4)
        self.assertIn("generated_at", data)
        text = report_to_text(report)
        self.assertIn(f"Generated on : {report['generated_at']}", text)
        self.assertIn("Highest-rated course       : Python Programming", text)
        self.assertIn("Total feedback submissions,4", report_to_csv(report))

    def test_s6_filtered_report(self):
        m = self.sample_manager()
        report = generate_report(m.filter_records(faculty="Ms. Priya Nair"), faculty="Ms. Priya Nair")
        self.assertEqual(report["analysis"]["total"], 2)
        self.assertEqual(report["filters"]["faculty"], "Ms. Priya Nair")

    def test_s7_report_with_no_feedback(self):
        report = generate_report([])
        self.assertEqual(report["analysis"], {"total": 0})
        self.assertIn("No feedback records found", report_to_text(report))
        self.assertIn("Total feedback submissions,0", report_to_csv(report))
        self.assertEqual(json.loads(report_to_json(report))["analysis"]["total"], 0)
        path = export_report(report, "txt", os.path.join(self.temp.name, "reports"))
        self.assertTrue(os.path.exists(path))

    def test_s7_export_rejects_unknown_format(self):
        with self.assertRaises(ValueError):
            export_report(generate_report([]), "pdf", self.temp.name)

    def test_sentiment_rules(self):
        record = valid_entry(course_rating=3, teaching_rating=3, content_rating=3,
                             comments="Not clear and boring lectures.")
        self.assertEqual(classify_sentiment(record), "Negative")       # 0 + 0.5 * -2 = -1
        record.update(comments="Great and helpful teacher.")
        self.assertEqual(classify_sentiment(record), "Positive")       # 0 + 0.5 * 2 = 1
        record.update(comments="Average course this semester.")
        self.assertEqual(classify_sentiment(record), "Neutral")

    def test_examples_is_not_counted_as_exam_theme(self):
        themes = dict(theme_counts([{"comments": "Many good examples given."}]))
        self.assertNotIn("Exams & evaluation", themes)


class S8_SearchAndFilter(TempFolderTest):
    def setUp(self):
        super().setUp()
        self.m = self.manager()
        for sid, course, faculty in [("23CS1001", "Data Structures", "Dr. Ramesh Kumar"),
                                     ("23CS1002", "Data Structures", "Dr. Ramesh Kumar"),
                                     ("23CS1001", "Operating Systems", "Prof. Anil Mehta"),
                                     ("22EC2001", "Operating Systems", "Prof. Anil Mehta")]:
            self.m.submit(valid_entry(student_id=sid, course_name=course, faculty_name=faculty))

    def test_s8_search_by_student_id(self):
        self.assertEqual(len(self.m.search_by_student_id("23cs1001")), 2)
        self.assertEqual(len(self.m.search_by_student_id("23CS")), 3)       # partial match
        self.assertEqual(self.m.search_by_student_id("99XX0000"), [])
        self.assertEqual(self.m.search_by_student_id(""), [])

    def test_s8_filter_by_course_and_faculty(self):
        self.assertEqual(len(self.m.filter_records(course="data structures")), 2)
        self.assertEqual(len(self.m.filter_records(faculty="Prof. Anil Mehta")), 2)
        self.assertEqual(len(self.m.filter_records(course="Operating Systems", student_id="22EC")), 1)
        self.assertEqual(len(self.m.filter_records()), 4)

    def test_s8_view_individual_record(self):
        record = self.m.get_by_id("fb0003")
        self.assertEqual((record["student_id"], record["course_name"]), ("23CS1001", "Operating Systems"))
        self.assertIsNone(self.m.get_by_id("FB9999"))


class S9_MissingOrCorruptFiles(TempFolderTest):
    def test_s9_missing_folder_and_files(self):
        m = self.manager()  # data folder does not exist yet
        self.assertEqual(m.records, [])
        self.assertEqual(m.warnings, [])
        self.assertEqual(m.config["rating_max"], 5)

    def test_s9_corrupt_json_config(self):
        os.makedirs(self.data_dir)
        with open(os.path.join(self.data_dir, "config.json"), "w") as f:
            f.write("{ this is not json")
        m = self.manager()
        self.assertEqual(m.config["rating_max"], 5)
        self.assertIn("config.json was invalid", m.warnings[0])
        self.assertTrue(any("config_corrupt_" in name for name in os.listdir(self.data_dir)))

    def test_s9_csv_with_wrong_header(self):
        os.makedirs(self.data_dir)
        with open(os.path.join(self.data_dir, "feedback.csv"), "w") as f:
            f.write("name,score\nabc,5\n")
        m = self.manager()
        self.assertEqual(m.records, [])
        self.assertIn("could not be read", m.warnings[0])
        self.assertTrue(any("feedback_corrupt_" in name for name in os.listdir(self.data_dir)))
        _, errors = m.submit(valid_entry())  # app keeps working
        self.assertEqual(errors, {})

    def test_s9_binary_garbage_csv(self):
        os.makedirs(self.data_dir)
        with open(os.path.join(self.data_dir, "feedback.csv"), "wb") as f:
            f.write(b"\xff\xfe\x00\x81garbage\x00")
        m = self.manager()
        self.assertEqual(m.records, [])
        self.assertTrue(m.warnings)

    def test_s9_bad_rows_skipped_good_rows_kept(self):
        m = self.manager()
        m.submit(valid_entry())
        with open(m.csv_path, "a", encoding="utf-8") as f:
            f.write("FB0002,2026-10-01 10:00:00,Ravi,23CS2,Maths,Dr. X,9,4,4,Rating nine is invalid here\n")
            f.write("FB0003,only,three,columns\n")
        reloaded = self.manager()
        self.assertEqual(len(reloaded.records), 1)
        self.assertEqual(len(reloaded.warnings), 2)
        self.assertIn("between 1 and 5", reloaded.warnings[0])
        self.assertIn("wrong number of columns", reloaded.warnings[1])

    def test_s9_empty_csv_file(self):
        os.makedirs(self.data_dir)
        open(os.path.join(self.data_dir, "feedback.csv"), "w").close()
        m = self.manager()
        self.assertEqual(m.records, [])
        _, errors = m.submit(valid_entry())
        self.assertEqual(errors, {})
        self.assertEqual(len(self.manager().records), 1)


if __name__ == "__main__":
    unittest.main()
