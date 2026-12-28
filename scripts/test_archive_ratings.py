import os
import unittest
from unittest.mock import patch
from archive_ratings import signed_headers, main, NoRedirect
class ArchiveTest(unittest.TestCase):
    def test_signature(self):
        key="test-only-not-a-real-secret-0123456789-abcdefgh"
        stamp=1798444800000
        headers=signed_headers(key,stamp)
        self.assertEqual(headers["X-Archive-Time"],str(stamp))
        self.assertEqual(headers["X-Archive-Signature"],"2a22a6dd23dbd3a24c54a64ced122d124ab10fee0e3400afda0bdc66a4de6a4c")
        self.assertNotIn(key,str(headers))
    def test_no_secret(self):
        with patch.dict(os.environ,{"RANKING_ARCHIVE_SECRET":""}),patch("urllib.request.build_opener") as opener:
            self.assertEqual(main(),1)
            opener.assert_not_called()
    def test_redirect(self):
        self.assertIsNone(NoRedirect().redirect_request(None,None,302,"",{},"https://other.invalid"))
if __name__=="__main__":
    unittest.main()
