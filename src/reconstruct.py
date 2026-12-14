"""Offline slide reconstruction. Text is data, never instructions."""
from pathlib import Path
from functools import lru_cache
import os, json, re
import cv2
import numpy as np
from PIL import Image, ImageDraw, ImageFont
from slidelens import read_image, detect_slide_corners, rectify, draw_debug
from screen_scan import scan_slide, touches_border
from text_scan import engine, enhance_lines
from batch_scan import APP, ROOT, save

FONT_DIR = Path(os.environ.get('WINDIR','C:/Windows'))/'Fonts'
FONTS = {'微软雅黑':'msyh.ttc','微软雅黑粗体':'msyhbd.ttc','宋体':'simsun.ttc','黑体':'simhei.ttf'}


@lru_cache(maxsize=1)
def second():
    from rapidocr_onnxruntime import RapidOCR
    model = APP/'rec3.onnx'
    if APP.name == 'src' and not model.exists():
        model = APP.parent/'rec3.onnx'
    if not model.exists():
        model = ROOT/'model-cache/rec3.onnx'
    return RapidOCR(rec_model_path=str(model),use_cls=False,use_det=False,
                    intra_op_num_threads=3,inter_op_num_threads=1).text_rec


def write_json(path, data):
    tmp = path.with_suffix('.tmp')
    tmp.write_text(json.dumps(data,ensure_ascii=False,indent=1),encoding='utf8')
    tmp.replace(path)


def prepare(path, page, corners=None, strength=1.05):
    img = read_image(path)
    q = detect_slide_corners(img,screen_scan=True) if corners is None else np.float32(corners)
    h,w = img.shape[:2]
    if (q.shape != (4,2) or not np.isfinite(q).all() or np.any(q<0) or np.any(q>=[w,h])
            or not cv2.isContourConvex(q) or cv2.contourArea(q,oriented=True)<.01*w*h):
        raise ValueError('请按左上、右上、右下、左下提供原图内四角')
    if not 0<=strength<=1.5:
        raise ValueError('strength 0..1.5')
    review = {}
    scan = scan_slide(rectify(img,q,16/9),strength,
                      check_tilt=corners is None and touches_border(q,img.shape),
                      detector=engine().text_det,diagnostics=review)
    page.mkdir(parents=True,exist_ok=True)
    save(page/'corners.jpg',draw_debug(img,q),90)
    meta = dict(source=path.name,original=[w,h],corners=q.tolist(),strength=strength,review=review)
    return save_scan(scan,page,meta,sharpen_lines=True)


def save_scan(scan,page,meta,sharpen_lines=False):
    """Detect again after geometry changes. The OCR file marks a complete page."""
    detected,_ = engine()(scan)
    H,W = scan.shape[:2]
    lines, crops = [],[]
    for i,(pts,text,score) in enumerate(detected or []):
        x,y,bw,bh = cv2.boundingRect(np.float32(pts))
        pad = max(3,round(bh*.08))
        l,t = max(0,x-pad-6), max(0,y-pad)
        r,b = min(W,x+bw+pad+6),min(H,y+bh+pad)
        lines.append(dict(id=i+1,box=[l,t,r-l,b-t],ocr=text,confidence=round(float(score),5)))
        crops.append(scan[t:b,l:r])
    if crops:
        alts,_ = second()(crops)
        for line,(other,conf) in zip(lines,alts):
            line.update(alternative=other,second_score=round(float(conf),5))
    page.mkdir(parents=True,exist_ok=True)
    base = enhance_lines(scan,[v['box'] for v in lines]) if sharpen_lines else scan
    Image.fromarray(base[:,:,::-1]).save(page/'base.png',compress_level=1)
    data = dict(meta,size=[W,H],lines=lines)
    write_json(page/'ocr.json',data)
    return data


@lru_cache(maxsize=1024)
def glyph(name,ch):
    font = font_for(name)
    x,y,r,b = font.getbbox(ch,anchor='ls')
    im = Image.new('L',(max(1,r-x),max(1,b-y)))
    ImageDraw.Draw(im).text((-x,-y),ch,fill=255,font=font,anchor='ls')
    box = im.getbbox()
    if not box:
        return None
    return np.array(im.crop(box)),x+box[0],y+box[1]


@lru_cache(maxsize=4)
def font_for(name):
    return ImageFont.truetype(str(FONT_DIR/FONTS[name]),80)


def split_chars(ink,text):
    # Locate gaps in the vertical projection near each expected advance.
    height,width = ink.shape
    font = font_for('微软雅黑')
    weights = [font.getlength(c) for c in text]
    pred = np.cumsum(weights)/sum(weights)*width
    projection = ink.mean(axis=0)
    cuts = [0]
    for i,mid in enumerate(pred[:-1]):
        radius = .28*min(weights[i:i+2])*width/sum(weights)
        xs = np.arange(max(cuts[-1]+1,int(mid-radius)),min(width,int(mid+radius)+1))
        if not len(xs):
            return []
        costs = projection[xs]+.055*((xs-mid)/max(1,radius))**2
        cuts.append(int(xs[costs.argmin()]))
    cuts.append(width)
    chars = []
    for ch,a,b in zip(text,cuts,cuts[1:]):
        if ch.isspace():
            continue
        x,y,w,h = cv2.boundingRect(ink[:,a:b].copy())
        if w==0 or h==0:
            return []
        chars.append([ch,a+x,y,w,h])
    return chars


def match_font(ink,chars):
    samples = [c for c in chars if c[0].isalnum()][:9]
    def loss(name):
        scores = []
        for ch,x,y,w,h in samples:
            ref = cv2.resize(glyph(name,ch)[0], (24,24),interpolation=cv2.INTER_AREA)
            target = cv2.resize(ink[y:y+h,x:x+w],(24,24),interpolation=cv2.INTER_AREA)
            scores.append(cv2.absdiff(ref,target).mean())
        return sum(scores)/max(len(scores),1)
    return min((n for n,f in FONTS.items() if (FONT_DIR/f).is_file()),key=loss)


def layout(roi,text,forced=None):
    gray = cv2.cvtColor(roi,cv2.COLOR_BGR2GRAY)
    border = np.concatenate([roi[0],roi[-1],roi[:,0],roi[:,-1]])
    bg = np.median(border,axis=0)
    if bg.mean()<195 or np.percentile(abs(border-bg),95)>45:
        return None
    ink = np.uint8(gray<165)*255
    _,lab,stats,_ = cv2.connectedComponentsWithStats(ink)
    ink[stats[lab,4]<max(5,round(.002*gray.shape[0]**2))]=0
    x,y,w,h = cv2.boundingRect(ink)
    if x<1 or y<1 or x+w>=gray.shape[1] or y+h>=gray.shape[0] or h<10 or w<len(text)*3:
        return None
    cut = ink[y:y+h,x:x+w]
    chars = split_chars(cut,text)
    if not chars or not any(c[0].isalnum() for c in chars):
        return None
    name = forced or match_font(cut,chars)
    if name not in FONTS:
        raise ValueError('未知字体')
    # Use glyph alignment only when character geometry supports the reading.
    if any(ch.isalnum() and (gh<h*.40 or gw>h*1.55) for ch,_,_,gw,gh in chars):
        return None
    fg = np.percentile(roi[ink>0],15,axis=0).astype(int).tolist()
    for c in chars:
        c[1]+=x
        c[2]+=y
    return dict(font=name,fg=fg,rect=[x,y,w,h],chars=chars),ink


def decide(row,edit):
    if edit.get('keep'):
        return 'original'
    if 'text' in edit:
        return 'confirmed'
    text=row['ocr']
    if text!=row['alternative']:
        return 'disagree'
    if not re.fullmatch(r'[一-鿿、，。；：]{2,}',text):
        return 'protected'
    if row['confidence']<.985 or row['second_score']<.98:
        return 'uncertain'
    return 'auto'


def render(page,edits):
    data = json.loads((page/'ocr.json').read_text(encoding='utf8'))
    base = np.array(Image.open(page/'base.png'))[:,:,::-1].copy()
    output = base.copy()
    occupied = np.zeros(base.shape[:2],np.uint8)
    for row in data['lines']:
        edit = edits.get(str(row['id']),{})
        text = edit.get('text',row['ocr'])
        row.update(text=text,status=decide(row,edit))
        if row['status'] not in ('auto','confirmed'):
            continue
        x,y,w,h = row['box']
        area = np.s_[y:y+h,x:x+w]
        res = layout(base[area],text,edit.get('font'))
        if not res or occupied[area].any():
            row['status']='layout'
            continue
        style,ink = res
        # Fill only original ink, keeping gradients and paper texture around it.
        mask = cv2.dilate(ink,np.ones((5,5),np.uint8))
        clean = cv2.inpaint(base[area],mask,3,cv2.INPAINT_TELEA)
        base[area]=clean
        occupied[area]=mask
        for ch,l,t,cw,chh in style['chars']:
            alpha = cv2.resize(glyph(style['font'],ch)[0],(cw,chh),interpolation=cv2.INTER_AREA)[:,:,None]/255
            block = clean[t:t+chh,l:l+cw]
            block[:] = block*(1-alpha)+np.array(style['fg'])*alpha
        output[area]=clean
        row['style']=style
    return data,base,output
