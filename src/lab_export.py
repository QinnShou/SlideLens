"""Reconstruct approved text over an inpainted photo, with OCR search fallback."""
import io
from pathlib import Path
from datetime import datetime
import json
from PIL import Image
from reportlab.pdfgen.canvas import Canvas
from reportlab.pdfbase import pdfmetrics
from reportlab.pdfbase.ttfonts import TTFont
from reportlab.lib.utils import ImageReader
from pptx import Presentation
from pptx.util import Pt
from pptx.enum.text import MSO_ANCHOR, MSO_AUTO_SIZE
from pptx.dml.color import RGBColor
from pptx.oxml.xmlchemy import OxmlElement
from reconstruct import render, FONT_DIR, FONTS, write_json, save

WIDTH,HEIGHT = 960,540


def add_text(pdf,slide,row,scale):
    style = row.get('style')
    text = row['text']
    x,y,w,h = row['box']
    if style:
        dx,dy,w,h=style['rect']
        x+=dx
        y+=dy
    name = style['font'] if style else '微软雅黑'
    key = 'Face'+str(list(FONTS).index(name))
    if key not in pdfmetrics.getRegisteredFontNames():
        pdfmetrics.registerFont(TTFont(key,str(FONT_DIR/FONTS[name])))
    x,y,w,h = [v*scale for v in (x,y,w,h)]
    size=h*1.02
    advance = pdfmetrics.stringWidth(text,key,size)
    if advance<=0:
        return
    pdf.saveState()
    obj = pdf.beginText(x,HEIGHT-y-h*.90)
    obj.setFont(key,size)
    obj.setHorizScale(100*w/advance)
    if style:
        rgb = style['fg'][::-1]
        obj.setFillColorRGB(*(v/255 for v in rgb))
    else:
        obj.setTextRenderMode(3)
    obj.textOut(text)
    pdf.drawText(obj)
    pdf.restoreState()
    if not style:
        return
    # Native editable lines with a deliberate full-slide bitmap behind them.
    size = min(size, size*w/advance)
    box=slide.shapes.add_textbox(Pt(x),Pt(max(0,y+h*.5-size*.65)),Pt(w),Pt(size*1.32))
    box.name=f"OCR {row['id']}"
    frame=box.text_frame
    frame.word_wrap=False
    frame.auto_size=MSO_AUTO_SIZE.NONE
    frame.vertical_anchor=MSO_ANCHOR.MIDDLE
    frame.margin_top=frame.margin_bottom=frame.margin_left=frame.margin_right=0
    run=frame.paragraphs[0].add_run()
    run.text=text
    run.font.name=name.removesuffix('粗体')
    run.font.bold=name.endswith('粗体')
    run.font.size=Pt(size)
    run.font.color.rgb=RGBColor(*rgb)
    ea=OxmlElement('a:ea')
    ea.set('typeface',run.font.name)
    run._r.get_or_add_rPr().append(ea)


def export(job,pages=None):
    if pages is None:
        pages=sorted(p.parent for p in job.glob('p*/ocr.json') if p.parent.name[1:].isdigit())
    if not pages:
        raise ValueError('没有可导出的页面')
    dest=job/('export-'+datetime.now().strftime('%Y%m%d-%H%M%S-%f'))
    dest.mkdir()
    pdf=Canvas(str(dest/'slides.pdf'),pagesize=(WIDTH,HEIGHT))
    ppt=Presentation()
    ppt.slide_width,ppt.slide_height=Pt(WIDTH),Pt(HEIGHT)
    for page in pages:
        edits=page/'edits.json'
        data,base,out=render(page,json.loads(edits.read_text(encoding='utf8')) if edits.exists() else {})
        save(dest/(page.name+'.jpg'),out)
        write_json(dest/(page.name+'.json'),data)
        stream=io.BytesIO()
        Image.fromarray(base[:,:,::-1]).save(stream,format='JPEG',quality=96)
        pdf.drawImage(ImageReader(stream),0,0,WIDTH,HEIGHT)
        slide=ppt.slides.add_slide(ppt.slide_layouts[6])
        slide.shapes.add_picture(stream,0,0,Pt(WIDTH),Pt(HEIGHT))
        for row in data['lines']:
            add_text(pdf,slide,row,WIDTH/data['size'][0])
        pdf.showPage()
    pdf.save()
    ppt.save(dest/'slides.pptx')
    return dest
