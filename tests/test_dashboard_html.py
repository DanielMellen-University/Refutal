import unittest

from refutal.dashboard_html import badge, esc, page


class DashboardHtmlTests(unittest.TestCase):
    def test_escapes_saved_text(self):
        self.assertEqual(esc('<script>"x"</script>'),
                         "&lt;script&gt;&quot;x&quot;&lt;/script&gt;")

    def test_page_is_self_contained(self):
        document = page("Runs <one>", "<p>hello</p>")
        self.assertIn("<title>Runs &lt;one&gt; - Refutal dashboard</title>", document)
        self.assertIn("<p>hello</p>", document)
        self.assertNotIn("http://", document)
        self.assertNotIn("https://", document)
        self.assertNotIn("<script", document)
        self.assertNotIn("<link", document)

    def test_badge_labels_outcome(self):
        self.assertIn("COUNTEREXAMPLE", badge("counterexample"))
        self.assertIn('class="badge proved"', badge("proved"))


if __name__ == "__main__":
    unittest.main()
