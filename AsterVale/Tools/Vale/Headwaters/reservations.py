"""Keep source openings clear of roots, loose scree and fallen boulders."""
from math import hypot


def socket_distance(s,x,y):
    # Signed rectangle distance. Treat the fading sides in metres, not pixels.
    u,v=s.uv(x,y)
    a,b=abs(u+.55)-1.95,abs(v)-s.half_open*1.7-.18
    return hypot(max(0.,a),max(0.,b))+min(max(a,b),0.)


def reserve(t):
    from Water import springs
    t.sockets={}
    for name in springs.PROFILES:
        if "River_"+name not in getattr(t.water,"stations",{}).get("rivers",{}):
            continue
        s=springs.socket(t,name)
        t.sockets[name]=s
        x,y,_=s.origin
        for a,b,i in t.space.rect(x-11.,y-11.,x+11.,y+11.):
            t.space.data[i]=min(t.space.data[i],socket_distance(s,a,b)-1.2)


def free_gravel(t,x,y):
    for s in getattr(t,"sockets",{}).values():
        if abs(x-s.origin[0])<5 and abs(y-s.origin[1])<5 and socket_distance(s,x,y)<.34:
            return False
    return True
