"""Генерация простых учебных иллюстраций обуви (без чужих фотографий)."""
from pathlib import Path
from PIL import Image, ImageDraw, ImageFont

HERE = Path(__file__).resolve().parent
OUT = HERE / 'products'
OUT.mkdir(exist_ok=True)

PALETTE = {
    'sneaker_blue':('#255eaa','#b2daf6','sneaker'),
    'sneaker_purple':('#7142a0','#d3c4f7','sneaker'),
    'sneaker_orange':('#ea6d39','#ffdbb0','sneaker'),
    'sneaker_gray':('#52616e','#dae1e6','sneaker'),
    'sneaker_red':('#bf3e57','#ffd2d9','sneaker'),
    'sneaker_lime':('#80ad36','#e9f4b0','sneaker'),
    'boot_brown':('#806044','#edd0a3','boot'),
    'boot_green':('#536c44','#bdd1b7','boot'),
    'boot_dark':('#2f4757','#aec4cc','boot'),
    'shoe_black':('#263746','#bac9cf','shoe'),
    'shoe_red':('#ae4358','#eac7ce','shoe'),
    'shoe_blue':('#1e617d','#cceaf2','shoe'),
    'sandal_green':('#4c9580','#c7efe4','sandal'),
    'sandal_blue':('#377db2','#c9e6f4','sandal'),
}


def shoe_image(primary, highlight, kind):
    image = Image.new('RGBA',(480,330),(0,0,0,0))
    draw = ImageDraw.Draw(image)
    draw.ellipse((63,248,435,295), fill=(31,54,62,20))
    if kind=='sneaker':
        draw.polygon([(76,212),(119,159),(194,146),(253,175),(308,192),(360,203),
                      (416,220),(426,244),(410,256),(103,257)], fill=primary)
        draw.polygon([(122,162),(197,148),(249,177),(194,203),(119,204)], fill=highlight)
        draw.rounded_rectangle((64,235,427,267),radius=15,fill='#ffffff',outline='#a0a9b0',width=4)
        draw.line([(130,198),(260,218),(362,228)], fill=highlight,width=9)
        for step in range(4):
            x=206+step*23
            draw.line([(x,182+step*3),(x+34,200+step*3)],fill='#ffffff',width=6)
        draw.ellipse((360,222,381,243),fill=highlight)
    elif kind=='boot':
        draw.rounded_rectangle((119,82,261,231),radius=19,fill=primary)
        draw.polygon([(125,191),(243,186),(291,204),(368,213),(417,232),(422,254),(119,258)],fill=primary)
        draw.rounded_rectangle((110,245,431,268),radius=10,fill='#2c3c4b')
        draw.line([(134,113),(253,113)],fill=highlight,width=8)
        for step in range(4):
            draw.line([(181,140+step*25),(245,140+step*25)],fill=highlight,width=6)
        draw.line([(282,225),(402,232)],fill=highlight,width=8)
    elif kind=='shoe':
        draw.polygon([(80,217),(147,160),(212,152),(260,189),(306,207),(405,220),(422,245),
                      (408,258),(79,258)], fill=primary)
        draw.polygon([(143,167),(210,155),(266,192),(230,209),(120,211)],fill=highlight)
        draw.rounded_rectangle((70,246,430,266),radius=9,fill='#263746')
        draw.line([(127,215),(312,227)],fill=highlight,width=7)
        draw.ellipse((364,228,378,242),fill=highlight)
    elif kind=='sandal':
        draw.rounded_rectangle((69,240,432,270),radius=14,fill='#2b4d60')
        draw.rounded_rectangle((91,224,416,249),radius=9,fill=highlight)
        draw.line([(155,234),(182,151),(229,153),(257,227)],fill=primary,width=25,joint='curve')
        draw.line([(272,233),(303,174),(337,175),(361,233)],fill=primary,width=24,joint='curve')
        draw.line([(201,146),(216,173)],fill=highlight,width=7)
    return image.resize((240,165),Image.Resampling.LANCZOS)

for name,(primary,highlight,kind) in PALETTE.items():
    shoe_image(primary,highlight,kind).save(OUT / f'{name}.png')

picture = Image.new('RGBA',(240,165),'#e7edf1')
draw = ImageDraw.Draw(picture)
draw.rounded_rectangle((43,17,197,148),radius=20,outline='#94a9b5',width=5)
draw.ellipse((71,48,105,82),outline='#a1b3be',width=5)
draw.polygon([(56,132),(104,93),(133,114),(155,86),(187,132)],fill='#cad9df')
draw.line([(72,64),(166,64)],fill='#b5c8ce',width=5)
picture.save(HERE / 'picture.png')
print('assets:',len(list(OUT.glob('*.png'))))
