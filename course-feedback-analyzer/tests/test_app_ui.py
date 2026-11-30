"""
Interface tests: they run the real Streamlit app (app.py) headlessly with
streamlit.testing.AppTest, click through every page and press the buttons.

Run from the project folder:   python -m unittest discover -s tests -v
"""

import os
import shutil
import sys
import tempfile
import unittest

from streamlit.testing.v1 import AppTest

PROJECT_DIR = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, PROJECT_DIR)
APP = os.path.join(PROJECT_DIR, "app.py")
PAGES = ["🏠 Home Dashboard", "📝 Submit Feedback", "🔍 View Feedback",
         "📊 Analyze Feedback", "📄 Generate Reports"]


class AppUITest(unittest.TestCase):
    def setUp(self):
        self.temp = tempfile.mkdtemp()
        self.data_dir = os.path.join(self.temp, "data")
        self.reports_dir = os.path.join(self.temp, "reports")
        os.environ["FEEDBACK_DATA_DIR"] = self.data_dir
        os.environ["FEEDBACK_REPORTS_DIR"] = self.reports_dir

    def tearDown(self):
        os.environ.pop("FEEDBACK_DATA_DIR", None)
        os.environ.pop("FEEDBACK_REPORTS_DIR", None)
        shutil.rmtree(self.temp, ignore_errors=True)

    def load_sample_data(self):
        os.makedirs(self.data_dir, exist_ok=True)
        for name in ("sample_feedback.csv", "config.json"):
            shutil.copy(os.path.join(PROJECT_DIR, "data", name), self.data_dir)
        os.replace(os.path.join(self.data_dir, "sample_feedback.csv"),
                   os.path.join(self.data_dir, "feedback.csv"))

    def open_page(self, page):
        at = AppTest.from_file(APP, default_timeout=60).run()
        at.sidebar.radio(key="page").set_value(page).run()
        self.assertFalse(at.exception, at.exception)
        return at

    def fill_form(self, at, rating=4, student_id="24IT2001"):
        at.text_input(key="student_name").input("Test Student")
        at.text_input(key="student_id").input(student_id)
        at.selectbox(key="course_choice").set_value("Data Structures")
        at.selectbox(key="faculty_choice").set_value("Dr. Ramesh Kumar")
        at.number_input(key="course_rating").set_value(rating)
        at.number_input(key="teaching_rating").set_value(5)
        at.number_input(key="content_rating").set_value(4)
        at.text_area(key="comments").input("Clear lectures. Please add more practice problems.")
        return at.button[0].click().run()

    def test_every_page_opens_with_empty_data(self):
        for page in PAGES:
            at = self.open_page(page)
            self.assertFalse(at.exception)
        at = self.open_page(PAGES[0])
        self.assertIn("No feedback has been submitted yet", at.info[0].value)

    def test_every_page_opens_with_sample_data(self):
        self.load_sample_data()
        at = self.open_page(PAGES[0])
        metrics = {m.label: m.value for m in at.metric}
        self.assertEqual(metrics["Total Feedback"], "30")
        self.assertEqual(metrics["Overall Average"], "3.66 / 5")
        for page in PAGES[1:]:
            self.assertFalse(self.open_page(page).exception)

    def test_submit_valid_feedback_through_form(self):
        self.load_sample_data()
        at = self.fill_form(self.open_page(PAGES[1]))
        self.assertFalse(at.exception)
        self.assertIn("FB0031", at.success[0].value)
        self.assertEqual(at.text_input(key="student_name").value, "")      # form was cleared
        self.assertIsNone(at.number_input(key="course_rating").value)
        self.assertIsNone(at.selectbox(key="course_choice").value)
        self.assertEqual(at.sidebar.metric[0].value, "31")

    def test_submit_empty_form_shows_errors(self):
        at = self.open_page(PAGES[1])
        at.button[0].click().run()
        self.assertIn("not saved", at.error[0].value)
        self.assertEqual(len(at.warning), 8)

    def test_submit_out_of_range_rating_and_duplicate(self):
        self.load_sample_data()
        at = self.fill_form(self.open_page(PAGES[1]), rating=7)
        self.assertTrue(any("between 1 and 5 (you entered 7)" in w.value for w in at.warning))
        at = self.fill_form(self.open_page(PAGES[1]), student_id="23CS1001")  # already in sample data
        self.assertTrue(any("already submitted" in w.value for w in at.warning))

    def test_submit_with_new_course_using_other_option(self):
        self.load_sample_data()
        at = self.open_page(PAGES[1])
        at.text_input(key="student_name").input("New Course Student")
        at.text_input(key="student_id").input("24ME3001")
        at.selectbox(key="course_choice").set_value("➕ Other (type a new name)").run()
        at.text_input(key="course_new").input("Thermodynamics")
        at.selectbox(key="faculty_choice").set_value("➕ Other (type a new name)").run()
        at.text_input(key="faculty_new").input("Dr. Meena Krishnan")
        for key in ("course_rating", "teaching_rating", "content_rating"):
            at.number_input(key=key).set_value(4)
        at.text_area(key="comments").input("Interesting subject with good real-world examples.")
        at.button[0].click().run()
        self.assertIn("Thermodynamics", at.success[0].value)
        at.run()
        self.assertIn("Thermodynamics", at.selectbox(key="course_choice").options)

    def test_view_page_search_and_filters(self):
        self.load_sample_data()
        at = self.open_page(PAGES[2])
        at.text_input(key="view_student_id").input("23CS1001").run()
        self.assertEqual(len(at.dataframe[0].value), 2)
        at.text_input(key="view_student_id").input("").run()
        at.selectbox(key="view_course").set_value("Operating Systems").run()
        self.assertEqual(len(at.dataframe[0].value), 6)
        at.selectbox(key="view_faculty").set_value("Ms. Priya Nair").run()
        self.assertIn("No feedback matches", at.warning[0].value)

    def test_analyze_page_highest_and_lowest(self):
        self.load_sample_data()
        at = self.open_page(PAGES[3])
        self.assertIn("Python Programming", at.success[0].value)
        self.assertIn("Engineering Mathematics III", at.error[0].value)

    def test_generate_and_save_report(self):
        self.load_sample_data()
        at = self.open_page(PAGES[4])
        at.button[0].click().run()
        self.assertIn("COURSE FEEDBACK SUMMARY REPORT", at.code[0].value)
        save_button = [b for b in at.button if "Save" in b.label][0]
        save_button.click().run()
        self.assertFalse(at.exception)
        saved = sorted(os.listdir(self.reports_dir))
        self.assertEqual([name.rsplit(".", 1)[1] for name in saved], ["csv", "json", "txt"])


if __name__ == "__main__":
    unittest.main()
