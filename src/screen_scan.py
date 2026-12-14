"""Detection and illumination correction for cool-tinted conference screens."""
import cv2
import numpy as np


def _edge(values, valid, lower=None):
    """Fit y = ax+b to an envelope, tolerating gaps and foreground heads."""
    x = np.flatnonzero(valid)
    y = values[x].astype(float)
    if x.size < 25:
        return None
    # Deterministic sample pairs across the edge, then refine with all inliers.
    sample = np.linspace(0, len(x)-1, 30).astype(int)
    i, j = np.triu_indices(len(sample), 7)
    i, j = sample[i], sample[j]
    slope = (y[j]-y[i]) / (x[j]-x[i])
    error = (x - x[i,None]) * slope[:,None] + y[i,None] - y
    good = np.abs(error) < 3
    scores = good.mean(axis=1)
    if lower is not None:
        scores -= .65 * (error < -4).mean(axis=1) + .5 * abs(slope-lower)
        scores[good.mean(axis=1) < .05] = -np.inf
    keep = good[scores.argmax()]
    if keep.mean() < (.05 if lower is not None else .13):
        return None
    a, b = np.polyfit(x[keep], y[keep], 1)
    if abs(a) > .55:
        return None
    return a, b


def screen_quad(small):
    b, g, r = cv2.split(small)
    mask = ((b > 191) & (b > r.astype(float)+23) & (g > 97)).astype('uint8')
    mask = cv2.morphologyEx(mask, cv2.MORPH_CLOSE, np.ones((9, 9), np.uint8))
    count, labels, stats, _ = cv2.connectedComponentsWithStats(mask)
    if count < 2:
        return None
    k = 1 + stats[1:,4].argmax()
    if stats[k,4] < .045 * mask.size:
        return None
    region = labels == k
    h, w = region.shape
    cols, rows = region.any(0), region.any(1)
    top = _edge(region.argmax(0), cols)
    # Recover detached background strips below dark panels, between viewers.
    x, y, width, height, _ = stats[k]
    lower = mask.copy()
    lower[:y] = 0
    lower[y+height+height//25:] = 0
    bottom = _edge(h-1-lower[::-1].argmax(0), cols, top[0] if top else 0)
    left = _edge(region.argmax(1), rows)
    right = _edge(w-1-region[:,::-1].argmax(1), rows)
    if None in (top, bottom, left, right):
        return None

    # A wide, nearly frontal panel has little perspective convergence.
    # Estimate its occluded lower edge from gaps between heads.
    if width > 2.3*height and abs(top[0]) < .05:
        xs = np.flatnonzero(cols)
        ys = h-1-lower[::-1].argmax(0)[xs]
        bottom = top[0], np.percentile(ys-top[0]*xs, 96)

    def intersect(horizontal, vertical):
        a, b = horizontal
        c, d = vertical
        x = (c*b+d)/(1-a*c)
        return x, a*x+b

    quad = np.float32([intersect(top,left), intersect(top,right),
                       intersect(bottom,right), intersect(bottom,left)])
    if not cv2.isContourConvex(quad) or cv2.contourArea(quad) < .06*mask.size:
        return None
    return np.clip(quad, 0, np.float32([w-1,h-1]))




def periodic_field(gray, weight):
    """Estimate periodic illumination on overlapping tiles of the pale background."""
    size, step = 128, 64
    h, w = gray.shape
    pad = ((step, size), (step, size))
    gray = np.pad(gray, pad, mode="reflect")
    weight = np.pad(weight, pad, mode="reflect")
    window = np.outer(np.hanning(size), np.hanning(size)).astype('f')
    freq = np.fft.fftfreq(size)*size
    radius = np.hypot(freq[:,None], freq)
    band = (radius >= 3) & (radius <= 28)
    field = np.zeros_like(gray)
    for y in range(0, h+step, step):
        for x in range(0, w+step, step):
            tile = np.s_[y:y+size, x:x+size]
            mask = weight[tile]*window
            if mask.sum() < 900:
                continue
            patch = gray[tile]
            spectrum = np.fft.fft2((patch-np.average(patch, weights=mask))*mask)
            power = abs(spectrum)
            peaks = band & (power > max(mask.sum()*.45, np.median(power[band])*6))
            if peaks.any():
                keep = cv2.dilate(peaks.astype('uint8'), np.ones((3,3),np.uint8))
                field[tile] += np.fft.ifft2(spectrum*keep).real
    return field[step:step+h,step:step+w]


def line_samples(image,boxes=()):
    """Measure horizontal rules and text directions in normalized coordinates."""
    h,w=image.shape[:2]
    gray=cv2.cvtColor(image,cv2.COLOR_BGR2GRAY)
    segments=cv2.createLineSegmentDetector().detect(gray)[0]
    lines=[] if segments is None else list(segments.reshape(-1,4)/[w,h,w,h])
    for box in boxes:
        tl,tr,br,bl=np.asarray(box)/[w,h]
        if tr[0]-tl[0] > 3*(bl[1]-tl[1]):
            lines.append(np.r_[(tl+bl)/2,(tr+br)/2])
    samples=[]
    for x,y,u,v in lines:
        if abs(u-x)<.11 or min(y,v)<.012 or max(y,v)>.988:continue
        slope=(v-y)/(u-x)
        if abs(slope)<.25:
            samples.append([y+(.5-x)*slope,slope,abs(u-x)])
    return np.asarray(samples).reshape(-1,3)


def fit_tilt(samples):
    """Estimate horizontal convergence from lines at multiple heights."""
    if len(samples)<4:return None
    # Bound the pairwise search on dense tables.
    samples=samples[np.argsort(-samples[:,2])[:48]]
    y,s,w=samples.T
    candidates=[(0.,np.median(s))]
    for i,j in zip(*np.triu_indices(len(y),1)):
        if abs(y[i]-y[j])<.25:continue
        a=(s[i]-s[j])/(y[i]-y[j])
        b=s[i]-a*y[i]
        if abs(a)<.33 and max(abs(b),abs(a+b))<.25:
            candidates.append((a,b))
    def score(ab):
        a,b=ab
        return np.sum(w*np.maximum(0,1-((s-a*y-b)/.019)**2))
    a,b=max(candidates,key=score)
    keep=np.abs(s-a*y-b)<.019
    if keep.sum()<4 or w[keep].sum()<.62*w.sum() or np.ptp(y[keep])<.25:return None
    a,b=np.polyfit(y[keep],s[keep],1,w=np.sqrt(w[keep]))
    if max(abs(b),abs(a+b))>.25 or abs(a)>.33:return None
    return float(b),float(a+b)


def straighten(image, tilt):
    """Map the inferred horizontal vanishing point to infinity, keeping all edges."""
    top,bottom=tilt
    h,w=image.shape[:2]
    x,y=w-1,h-1
    quad=np.float32([[0,-top*y/2],[x,top*y/2],[x,y+bottom*y/2],[0,y-bottom*y/2]])
    frame=np.float32([[0,0],[x,0],[x,y],[0,y]])
    transform=cv2.getPerspectiveTransform(quad,frame)
    bounds=cv2.perspectiveTransform(frame[None],transform)[0][:,1]
    # Fit the full source inside the result. No extrapolated slide content.
    transform[1]=(transform[1]-bounds.min()*transform[2])*y/np.ptp(bounds)
    return cv2.warpPerspective(image,transform,(w,h),flags=cv2.INTER_CUBIC,
                               borderValue=(249,249,249))


def scan_slide(warped, strength, *, check_tilt=False, detector=None, diagnostics=None):
    """Normalize the LED sampling scale before enhancement and check partial screens."""
    h,w=warped.shape[:2]
    normalized = w>4800 and strength>0
    if normalized:
        warped=cv2.GaussianBlur(warped,(0,0),w/3650)
        warped=cv2.resize(warped,(2304,round(h*2304/w)),interpolation=cv2.INTER_AREA)
    tilt=vertical=None
    if check_tilt:
        preview=cv2.resize(warped,(1280,round(1280*h/w)),interpolation=cv2.INTER_AREA)
        boxes=detector(preview)[0] if detector is not None else None
        samples=line_samples(preview,[] if boxes is None else boxes)
        tilt=fit_tilt(samples)
        vertical=fit_tilt(line_samples(cv2.transpose(preview)))
    if diagnostics is not None:
        diagnostics.update(border=check_tilt,tilt=tilt,vertical=vertical)
    result=enhance_screen(warped,strength)
    if normalized:
        # Restore some of the original colour in illustrations and pastel fills.
        white=np.percentile(cv2.resize(warped,(640,360),interpolation=cv2.INTER_AREA),94,axis=(0,1))
        if min(white)>=100 and max(white)/min(white)<=1.9:
            balanced=np.clip((warped.astype('f')-12)*(245/(white-12)),0,255).astype('uint8')
            chroma=np.ptp(cv2.GaussianBlur(balanced,(0,0),2),axis=2)
            weight=np.clip((chroma.astype('f')-10)/38,0,.65)[:,:,None]
            result=(result*(1-weight)+balanced*weight).astype('uint8')
    if tilt and max(map(abs,tilt))>.015:
        result=straighten(result,tilt)
    if vertical and .015<max(map(abs,vertical))<.10:
        result=cv2.transpose(straighten(cv2.transpose(result),vertical))
    return result


def touches_border(q, shape):
    size=np.array(shape[:2][::-1])
    return bool(np.any((q<=.003*size)|(q>=.997*size)))


def enhance_screen(image, strength):
    """Balance the paper-like background, protecting text and saturated artwork."""
    h, w = image.shape[:2]
    small = cv2.resize(image, (max(1,w//3),max(1,h//3)), interpolation=cv2.INTER_AREA).astype('f')
    white = np.percentile(small, 94, axis=(0,1)).astype('f')
    if min(white) < 100 or max(white)/min(white) > 1.9:
        return image
    balanced = (small-12)*(249/(white-12))
    gray = balanced.mean(2)
    smooth = cv2.GaussianBlur(balanced, (0,0), 1.1)
    weight = np.clip((smooth.min(2)-180)/30, 0, 1)
    # Normalize only low-contrast areas. Leave letter boundaries intact.
    weight *= np.clip((50-np.ptp(smooth,axis=2))/20,0,1)
    gray = np.maximum(gray, smooth.mean(2)-12)
    blur = lambda a: cv2.GaussianBlur(a, (0,0), 18)
    bias = blur((gray-247)*weight)/np.maximum(.15,blur(weight))
    if strength:
        bias += strength*periodic_field(gray,weight)
    bias = cv2.resize(bias,(w,h))
    result = (image.astype('f')-12)*(249/(white-12))
    result -= (bias*np.clip((result.min(2)-160)/55,0,1))[:,:,None]
    result = np.clip(result, 0, 255).astype(np.uint8)
    return clean_screen(result, strength) if strength else result


def clean_screen(image, strength):
    """Suppress fine LED texture in pale regions and sharpen strong strokes."""
    gray = cv2.cvtColor(image, cv2.COLOR_BGR2GRAY).astype('f')
    low = cv2.GaussianBlur(gray, (0, 0), 1.35)
    pale = np.clip((low-158)/38, 0, 1)
    pale *= np.clip((81-np.ptp(cv2.GaussianBlur(image,(0,0),2),axis=2).astype('f'))/28,0,1)
    # Average background samples only, so adjacent strokes don't bleed into white.
    blur = lambda a: cv2.GaussianBlur(a, (0, 0), 2.6)
    norm = np.maximum(blur(pale), .01)
    local = blur(gray*pale)/norm
    amount = min(strength, 1.0)
    alpha = amount*pale*np.clip((gray-105)/40,0,1)
    paper = np.minimum(250, local + np.clip((local-205)/23,0,1)*(250-local)*.96)
    # Keep thin rules that remain dark along a long horizontal or vertical run.
    for shape in [(47, 1), (1, 47)]:
        line = cv2.blur(np.maximum(gray, 175), shape)
        contrast = cv2.GaussianBlur(line, (0, 0), 4) - line
        continuous = cv2.morphologyEx(contrast, cv2.MORPH_OPEN, np.ones(shape[::-1], np.uint8))
        paper -= np.clip((continuous-4)*1.45, 0, 45)
    edge = cv2.dilate(low, np.ones((7,7),np.uint8))-cv2.erode(low, np.ones((7,7),np.uint8))
    sharp = np.clip((edge-42)/90,0,1)*np.clip((gray-low)*.55,-22,15)
    out = np.empty_like(image)
    for c in range(3):
        channel = image[:,:,c].astype('f')
        color = blur(channel*pale)/norm-local
        target = paper + color*.17
        out[:,:,c] = np.clip(channel+sharp+alpha*(target-channel),0,255)
    return out
