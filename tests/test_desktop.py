import unittest
from unittest.mock import patch
from desktop import dispatch
class DesktopTest(unittest.TestCase):
    def test_version(self):
        with patch("sys.argv",["desktop.py","--version"]):
            self.assertEqual(dispatch(),0)
    def test_unknown_worker(self):
        with patch("sys.argv",["desktop.py","--worker","unknown"]):
            self.assertEqual(dispatch(),2)
