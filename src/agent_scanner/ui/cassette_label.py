"""Print the full Mindscape on a paper cassette insert at the view's render scale."""
from PIL import Image, ImageDraw, ImageOps

from agent_scanner.ui import theme

def paste_label(canvas, source, rect, scale, *, compact=False):
    x,y,width,height=(round(n*scale) for n in rect)
    s=scale
    layer=Image.new('RGBA',(width,height))
    draw=theme.Ink(layer)
    art=ImageOps.contain(source.crop(source.getbbox()).convert('RGBA'),
                         (width-26*s,height-24*s),Image.Resampling.LANCZOS)
    if compact:
        # Ignore faint WebP padding while retaining the antialiased contour.
        bounds=art.getchannel('A').point(lambda a:255 if a>10 else 0).getbbox()
        if bounds:
            l,t,r,b=bounds
            art=art.crop((max(l-s,0),max(t-s,0),min(r+s,art.width),min(b+s,art.height)))
    w,h=art.size
    left,top=(width-w)//2,(height-h)//2
    right,bottom=left+w,top+h
    ink='#211e25'
    draw.rounded_rectangle((left-4*s,top-3*s,right+8*s,bottom+9*s),6*s,(20,15,19,140))
    draw.rounded_rectangle((left-6*s,top-6*s,right+6*s,bottom+6*s),6*s,'#fff2d2',ink,2*s)
    # Thin keyline meets the printed edge even for art cut flat at the source.
    draw.rectangle((left-s,top-s,right+s-1,bottom+s-1),ink)
    draw.rectangle((left,top,right-1,bottom-1),'#fff2d2')
    for i in range(top+8*s,bottom,10*s):
        draw.line((left,i,right-1,i),'#e9daba',s)
    layer.alpha_composite(art,(left,top))
    # Two short pieces of translucent masking tape with torn ends.
    length=min(60*s,w//2)
    tape=Image.new('RGBA',(length,12*s))
    pen=ImageDraw.Draw(tape)
    for j in range(12*s):
        inset=abs(j%(4*s)-2*s)
        pen.line((inset,j,length-1-inset,j),(255,227,152,215 if j%s else 182))
    for cx,cy,angle in [(left+15*s,top+8*s,19),(right-15*s,bottom-8*s,19)]:
        strip=tape.rotate(angle,Image.Resampling.BICUBIC,expand=True)
        layer.alpha_composite(strip,(cx-strip.width//2,cy-strip.height//2))
    canvas.paste(layer,(x,y),layer)
