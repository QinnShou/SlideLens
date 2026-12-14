import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch

import numpy as np
from text_scan import enhance_lines, process_text


class TextTests(unittest.TestCase):
    def test_preserve_outside_and_do_not_stack(self):
        img = np.full((80,120,3),240,np.uint8)
        img[:,40:44] = 70
        boxes = [[32,12,50,54]]
        result = enhance_lines(img,boxes)
        self.assertFalse(np.array_equal(result,img))
        np.testing.assert_array_equal(result[:12],img[:12])
        np.testing.assert_array_equal(result,enhance_lines(img,boxes*2))

    @patch("text_scan.engine")
    def test_numbers_and_mismatched_proof(self,ocr):
        ocr.return_value.return_value = ([([[10,10],[90,10],[90,40],[10,40]],"12.6%",1.0)],None)
        img = np.full((55,110,3),240,np.uint8)
        with tempfile.TemporaryDirectory() as folder:
            report = Path(folder)/'audit.json'
            process_text(img,'v4',report)
            self.assertIn('numeric', report.read_text(encoding='utf8'))
            with self.assertRaises(ValueError):
                process_text(img,'v4',report,dict(sha256='wrong',lines={}))

    @patch("text_scan.engine")
    def test_empty_detection(self,ocr):
        ocr.return_value.return_value = (None,None)
        img = np.full((55,110,3),240,np.uint8)
        with tempfile.TemporaryDirectory() as folder:
            out = process_text(img,'v3',Path(folder)/'audit.json')
            np.testing.assert_array_equal(out,img)
