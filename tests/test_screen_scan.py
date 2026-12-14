import unittest

import cv2
import numpy as np

from slidelens import detect_slide_corners
from screen_scan import (enhance_screen, screen_quad, fit_tilt, line_samples,
                         scan_slide, touches_border)


class ScreenTests(unittest.TestCase):
    def test_partial_screen_and_rule_convergence(self):
        img = np.full((720,1280,3),240,np.uint8)
        for y in (100,220,370,490,625):
            dy = int((y-720)*.075)
            cv2.line(img,(15,y-dy),(1265,y+dy),(12,12,12),3)
        review = {}
        fixed = scan_slide(img,0,check_tilt=True,diagnostics=review)
        self.assertLess(review['tilt'][0],-.12)
        self.assertLess(max(abs(fit) for fit in fit_tilt(line_samples(fixed))),.01)
        self.assertTrue(touches_border(np.array([[0,32],[333,40]]),img.shape))
        self.assertFalse(touches_border(np.array([[60,32],[333,40]]),img.shape))

    def test_ambiguous_lines_do_not_force_a_warp(self):
        # Repeated edges in a narrow band do not establish a vanishing point.
        self.assertIsNone(fit_tilt(np.array([[.4,.08,.5]]*5)))
        a = np.full((180,320,3),230,np.uint8)
        np.testing.assert_array_equal(scan_slide(a,0,check_tilt=True),enhance_screen(a,0))

    def test_high_resolution_mesh(self):
        a = np.full((360,5120,3),(235,180,175),np.uint8)
        a[::2] -= 75
        a[165:185,220:3500] = 15
        b = scan_slide(a,1)
        self.assertEqual(b.shape[1],2304)
        self.assertGreater(b[15:50].mean(),230)
        self.assertLess(b[len(b)//2,500].max(),60)

    def test_perspective_and_occlusion(self):
        for quad in ([[50, 100], [360, 42], [370, 365], [40, 350]],
                     [[25, 120], [375, 118], [375, 243], [25, 245]]):
            img = np.zeros((400, 400, 3), np.uint8)
            cv2.fillConvexPoly(img, np.int32(quad), (245, 165, 175))
            cv2.circle(img, (177, quad[2][1]), 48, (20, 20, 20), -1)
            detected = detect_slide_corners(img, screen_scan=True)
            np.testing.assert_allclose(detected, quad, atol=3)

    def test_neutral_scene_falls_back(self):
        self.assertIsNone(screen_quad(np.full((200, 320, 3), 230, np.uint8)))

    def test_stripes_and_text(self):
        y, x = np.indices((540, 960))
        wave = np.sin(2*np.pi*(x+2*y)/72)
        img = (np.array([235, 180, 175])+wave[:,:,None]*10).astype('uint8')
        img[150:156, 80:840] = 20
        before = enhance_screen(img, 0)
        after = enhance_screen(img, 1)
        self.assertLess(after[250:450,:,1].std(), before[250:450,:,1].std()*.6)
        self.assertLess(after[152,200].max(), 25)
        self.assertLess(np.ptp(after[250:450].mean((0,1))), 4)

    def test_fine_mesh_and_rules(self):
        from screen_scan import clean_screen
        y, x = np.indices((240, 400))
        mesh = 231 + 20*np.sin(2*np.pi*(y+x/9)/5)
        img = np.repeat(mesh[:,:,None], 3, axis=2).astype('uint8')
        img[100:102, 30:370] = 185
        img[150:175, 80:210] = (20, 25, 160)
        out = clean_screen(img, 1)
        self.assertLess(out[10:80].std(), img[10:80].std()*.3)
        self.assertGreater(out[90,60:350].mean()-out[100,60:350].mean(), 15)
        np.testing.assert_array_equal(out[162,120], img[162,120])

    def test_sharpens_soft_stroke(self):
        from screen_scan import clean_screen
        img = np.full((80, 120, 3), 245, np.uint8)
        img[:,55:65] = 30
        img = cv2.GaussianBlur(img, (0,0), 1.2)
        out = clean_screen(img, 1)
        self.assertGreater(np.diff(out[40,:,0].astype(float)).max(),
                           np.diff(img[40,:,0].astype(float)).max())
