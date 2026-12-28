"""Centimetre contact field shared by static meadow vertices and pollinator perches.

Each active vector stores a world position and a signed strength. Positive
weights use a standing capsule. A negative weight marks a low muzzle or
hoof. The two trail slots decay after a sprint. The entire field is local
to the camera and can be rebuilt in a different region without a terrain map.
"""

ROOT = "/Game/Vale/Biomes/Contact"
COLLECTION = ROOT+"/MPC_Vale_Pressure"
NAMES = ("Gate", "Stride", "TrailA", "TrailB", "NearA", "NearB", "NearC", "NearD")
PARAMETERS = NAMES+tuple("Last"+name for name in NAMES)
OFF = (0., 0., 0., 0.)

PRESSURE = """
// Keep the expensive work local. Gate.xy is the centre of the occupied
// rectangle, Gate.zw its half-extents. An empty field has zero extents.
[branch]
if (Flex <= 0. || any(abs(Ground.xy - Gate.xy) >= Gate.zw))
    return Drift;

float4 touches[7] = {Stride, TrailA, TrailB, NearA, NearB, NearC, NearD};
float3 push = 0.;
float peak = 0.;
[unroll] for (int i = 0; i < 7; ++i)
{
    float4 contact = touches[i];
    float3 d = Ground - contact.xyz;
    bool low = contact.w < 0.;
    float2 r = d.xy * (i < 3 ? 1./46. : (low ? 1./15. : 1./34.));
    float dz = low ? d.z/15. : max(0., max(-4. - d.z, d.z - 84.))*.05;
    float weight = saturate(1. - dot(r,r) - dz*dz);
    weight = weight*weight*(3. - 2.*weight)*abs(contact.w);
    push += float3(r, low ? -.76 : -.31)*weight;
    peak = max(peak, weight);
}

// Keep roots fixed. Cap the pressure response before adding the light
// flutter. With simultaneous contacts, blend directions and use the
// strongest influence in the overlap.
float stiffness = (.89 + .10*saturate(Weather.g))*(1. - .43*saturate(Season.b));
// The same mesh can be 13% of its original height beside a flock.
float height = min(1., length(StemAxis));
float amplitude = 7.24*saturate(Flex*12.5*height);
float3 bent = push*(amplitude*rsqrt(max(.0001,dot(push,push))));
return lerp(Drift, bent, peak*stiffness);
"""


def contact(code, node, connect, collection, ground, flex, weather, season, drift, stem_axis):
    """Build the same current and previous-frame field in both materials."""
    inputs = {}
    for name in NAMES:
        choose = node("PreviousFrameSwitch")
        current = node("CollectionParameter", collection=collection, parameter_name=name)
        previous = node("CollectionParameter", collection=collection, parameter_name="Last"+name)
        connect(current, choose, "Current Frame")
        connect(previous, choose, "Previous Frame")
        inputs[name] = choose
    return code("Local plant contact", PRESSURE, Ground=ground, Flex=flex,
                Weather=weather, Season=season, Drift=drift, StemAxis=stem_axis, **inputs)
