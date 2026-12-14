"""Offline text enhancement and conservative, auditable line replacement."""
import json
import os
from functools import lru_cache
from pathlib import Path

import cv2
import numpy as np
from PIL import Image, ImageDraw, ImageFont


@lru_cache(maxsize=1)
def engine():
    from rapidocr_onnxruntime import RapidOCR
    return RapidOCR(det_limit_type="max", det_limit_side_len=1920, max_side_len=4096, intra_op_num_threads=4,
                    inter_op_num_threads=1, use_cls=False, text_score=0.45)


def enhance_lines(image, boxes):
    """Apply local contrast once per pixel, even where OCR boxes overlap."""
    out = image.copy()
    for x, y, w, h in boxes:
        roi = image[y:y+h, x:x+w]
        gray = cv2.cvtColor(roi, cv2.COLOR_BGR2GRAY).astype('f')
        sigma = min(2.2, max(.8, h/36))
        smooth = cv2.GaussianBlur(gray, (0, 0), sigma)
        base = cv2.GaussianBlur(gray, (0, 0), sigma*3)
        delta = (gray-smooth)*.42 + (gray-base)*.24
        # Keep near-white paper and solid black from developing halos.
        gain = np.clip(np.minimum(gray, 255-gray)/38, 0, 1)
        delta = np.clip(delta, -30, 21)*gain
        out[y:y+h, x:x+w] = np.clip(roi.astype('f')+delta[:,:,None], 0, 255)
    return out



def render_line(roi, text, font_dir):
    """Fit ink bounds on a plain background. Reject clipped strokes and rules."""
    h, w = roi.shape[:2]
    gray = cv2.cvtColor(roi, cv2.COLOR_BGR2GRAY)
    border = np.concatenate([roi[0], roi[-1], roi[:,0], roi[:,-1]])
    bg = np.median(border, axis=0)
    if min(bg) < 200 or np.percentile(np.abs(border-bg), 95) > 25:
        return None
    ink = gray < 165
    # Discard isolated single-pixel texture when measuring the glyph bounds.
    _, labels, stats, _ = cv2.connectedComponentsWithStats(ink.astype('uint8'))
    ink = ink & (stats[labels,4] >= 5)
    if not ink.any() or ink[0].any() or ink[-1].any() or ink[:,0].any() or ink[:,-1].any():
        return None
    if ink.mean() > .46 or ink.mean(1).max() > .8:
        return None
    x,y,iw,ih = cv2.boundingRect(ink.astype('uint8'))
    font_path = font_dir / ('msyhbd.ttc' if len(text) <= 4 and ih >= 50 else 'msyh.ttc')
    font = ImageFont.truetype(str(font_path), 72)
    left, top, right, bottom = font.getbbox(text)
    mask = Image.new('L', (right-left, bottom-top))
    ImageDraw.Draw(mask).text((-left,-top), text, font=font, fill=255)
    if not mask.getbbox():
        return None
    mask = mask.crop(mask.getbbox())
    if not .72 < (iw/ih)/(mask.width/mask.height) < 1.32:
        return None
    alpha = np.asarray(mask.resize((iw,ih),Image.Resampling.LANCZOS))[:,:,None]/255
    fg = np.percentile(roi[ink], 16, axis=0)
    out = roi.copy()
    out[y:y+ih,x:x+iw] = bg*(1-alpha)+fg*alpha
    return out


def process_text(image, mode, report, verified=None, *, save_enhanced=None):
    import hashlib
    import re
    ocr = engine()
    items, _ = ocr(image)
    H,W = image.shape[:2]
    rows = []
    for quad, text, conf in items or []:
        x,y,w,h = cv2.boundingRect(np.float32(quad))
        pad = max(3, round(h*.08))
        l,t = max(0,x-pad-6), max(0,y-pad)
        box = [l,t,min(W,x+w+pad+6)-l,min(H,y+h+pad)-t]
        rows.append(dict(box=box, text=text, confidence=float(conf), action='enhanced'))
    out = enhance_lines(image,[r['box'] for r in rows])
    if save_enhanced is not None:
        save_enhanced(out)
    digest = hashlib.sha256(image).hexdigest()
    if verified and verified['sha256'] != digest:
        raise ValueError('校对记录与当前图像不匹配')
    if mode == 'v4':
        fonts = Path(os.environ.get('WINDIR', 'C:/Windows'))/'Fonts'
        for row in rows:
            x,y,w,h = row['box']
            key = ','.join(map(str,row['box']))
            text = row['text']
            confirmed = (verified or {}).get('lines',{}).get(key)
            if confirmed:
                text = confirmed
            elif any(c.isnumeric() or c in '%％' for c in text):
                row['reason'] = 'numeric'
                continue
            elif row['confidence'] < .985 or not re.fullmatch(r'[一-鿿、，。；：]{2,}', text):
                row['reason'] = 'review'
                continue
            roi = out[y:y+h,x:x+w]
            if not confirmed:
                check,_ = ocr(roi, use_det=False, use_cls=False)
                if not check or check[0][0] != text or check[0][1] < .98:
                    row['reason'] = 'second_read'
                    continue
            patch = render_line(roi,text,fonts)
            if patch is None:
                row['reason'] = 'layout'
                continue
            roi[:] = patch
            row.update(action='verified' if confirmed else 'redrawn', rendered=text)
    data = dict(mode=mode,sha256=digest,lines=rows)
    report.write_text(json.dumps(data,ensure_ascii=False,indent=2), encoding='utf8')
    print(f"{mode}: {len(rows)} boxes, {sum('rendered' in r for r in rows)} redrawn")
    return out
