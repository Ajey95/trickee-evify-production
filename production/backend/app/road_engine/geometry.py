"""Metre projection valid only inside the small published Surat import area."""
import math
from .contract import Point

SCALE_X = 111195.0802335329 * math.cos(math.radians(21.185))
SCALE_Y = 111195.0802335329


def distance(a: Point, b: Point) -> float:
    return math.hypot((a.lon-b.lon)*SCALE_X, (a.lat-b.lat)*SCALE_Y)


def projection(p: Point, a: Point, b: Point) -> tuple[float, float]:
    x,y = (b.lon-a.lon)*SCALE_X,(b.lat-a.lat)*SCALE_Y
    u,v = (p.lon-a.lon)*SCALE_X,(p.lat-a.lat)*SCALE_Y
    denominator = x*x+y*y
    t = max(0.0,min(1.0,(u*x+v*y)/denominator)) if denominator else 0.0
    return math.hypot(u-t*x,v-t*y),t


def decode_polyline(encoded: str) -> tuple[Point,...]:
    if not isinstance(encoded,str) or len(encoded)>300000:
        raise ValueError('shape_invalid')
    numbers=[]; value=shift=0
    for char in encoded:
        digit=ord(char)-63
        if digit<0 or digit>63 or shift>30:
            raise ValueError('shape_invalid')
        value |= (digit&31)<<shift
        if digit<32:
            numbers.append(~(value>>1) if value&1 else value>>1)
            value=shift=0
        else:
            shift+=5
    if shift or len(numbers)%2 or not 4<=len(numbers)<=40002:
        raise ValueError('shape_invalid')
    lat=lon=0; result=[]
    for i in range(0,len(numbers),2):
        lat+=numbers[i];lon+=numbers[i+1]
        p=Point(lon/1e6,lat/1e6)
        if not p.valid(): raise ValueError('shape_invalid')
        result.append(p)
    return tuple(result)
