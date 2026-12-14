"""Windows portable batch entry point. Keep all writes in a fresh result folder."""
import csv
from datetime import datetime
import json
import os
from pathlib import Path
import sys

import cv2
import numpy as np

from slidelens import (IMAGE_SUFFIXES, read_image, detect_slide_corners,
                                 rectify, draw_debug)
from screen_scan import scan_slide, touches_border
from text_scan import process_text, engine

APP = Path(__file__).resolve().parent
# Keep existing scan jobs beside the source checkout or inside the portable app.
ROOT = APP.parent.parent if APP.name == 'src' else APP.parent


def collect(args):
    files = {}
    for raw in args or [ROOT / 'Inbox']:
        p = Path(raw).resolve()
        if not p.exists():
            print('路径不存在', p)
            continue
        paths = sorted(p.rglob('*')) if p.is_dir() else [p]
        for f in paths:
            if f.suffix.lower() not in IMAGE_SUFFIXES or not f.is_file():
                continue
            if any(parent in f.parents for parent in (ROOT/'Results',ROOT/'runtime',ROOT/'app')):
                continue
            files[f.resolve()] = None
    return list(files)


def save(path, image, quality=95):
    ok, buf = cv2.imencode('.jpg', image, [cv2.IMWRITE_JPEG_QUALITY,quality])
    if not ok:
        raise OSError('JPEG 编码失败')
    path.write_bytes(buf.tobytes())


def scan(source, name, folder, redraw):
    image = read_image(source)
    q = detect_slide_corners(image, screen_scan=True)
    h,w = image.shape[:2]
    warnings = []
    if touches_border(q,image.shape):
        warnings.append('角点贴边')
    preview = cv2.resize(image, None, fx=1000/max(w,h), fy=1000/max(w,h))
    save(folder/'Review'/(name+'.jpg'),draw_debug(preview,q*(1000/max(w,h))),88)
    slide = scan_slide(rectify(image,q,16/9),1.05,check_tilt=bool(warnings),
                       detector=engine().text_det)
    report = folder/'Review'/(name+'.json')
    enhanced = folder/'V3'/(name+'.jpg')
    final = process_text(slide,'v4' if redraw else 'v3',report,
                         save_enhanced=lambda im: save(enhanced,im))
    if redraw:
        save(folder/'V4'/(name+'.jpg'),final)
    rows = json.loads(report.read_text(encoding='utf8'))['lines']
    if not rows:
        warnings.append('未识别到文字')
    for key,label in [('numeric','数字保留'),('review','待核对'),('second_read','两次识别不一致'),('layout','版面保护')]:
        count = sum(row.get('reason') == key for row in rows)
        if count:
            warnings.append(f'{label} {count}')
    return len(rows),sum('rendered' in row for row in rows),'，'.join(warnings)


def main(args):
    files = collect(args)
    if not files:
        print('请把原始照片或照片文件夹拖到 Scan.cmd，也可放入 Inbox 后双击运行。')
        return 1
    fonts = Path(os.environ.get('WINDIR','C:/Windows'))/'Fonts'
    redraw = all((fonts/name).is_file() for name in ('msyh.ttc','msyhbd.ttc'))
    if not redraw:
        print('缺少微软雅黑，已切换为仅 V3。')
    folder = ROOT/'Results'/datetime.now().strftime('%Y%m%d-%H%M%S-%f')
    for sub in ('Review','V3','V4') if redraw else ('Review','V3'):
        (folder/sub).mkdir(parents=True)
    failures = 0
    print('输出目录',folder)
    with (folder/'复核清单.csv').open('w',encoding='utf-8-sig',newline='') as fp:
        writer = csv.writer(fp)
        writer.writerow(['文件名','原图','状态','文字框数','重绘数','复核提示'])
        for i,source in enumerate(files,1):
            name = f'{i:04d}_{source.stem[:90]}'
            print(f'[{i}/{len(files)}]', source.name)
            try:
                summary = scan(source,name,folder,redraw)
                writer.writerow([name,source,'完成' if redraw else '仅 V3',*summary])
            except Exception as error:
                failures += 1
                print('处理失败',error)
                writer.writerow([name,source,'失败','','','错误 '+str(error)])
            fp.flush()
    print(f'完成 {len(files)-failures} 张，失败 {failures} 张。结果在',folder)
    return int(bool(failures))


if __name__ == '__main__':
    sys.exit(main(sys.argv[1:]))
