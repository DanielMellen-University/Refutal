import unittest

import refutal


class PackageTests(unittest.TestCase):
    def test_public_package_imports(self):
        self.assertTrue(refutal.__doc__)
