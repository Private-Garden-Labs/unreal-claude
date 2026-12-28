"""Leaf optics shared by two derivative materials.

The original branch mask is saturate(25000 * transmission ** 5) in
MF_GenerateBranchMask. The hornbeam's leaf graph routes the same channel
to Ambient Occlusion. Elderberry binds its ART blue lane directly.
"""

DESCRIPTION = "Vale | chlorophyll and retained leaves"
PINS = ("Pigment", "Backscatter", "Rough", "Transmission", "Harvest", "Weather", "TreeSeed")

# One invocation handles both surfaces and the response to retained rain.
# TreeSeed belongs to the instance. Within a crown, the existing albedo's
# lightness and the thickness of individual veins vary the time of browning.
CODE = """
float pigmentY = dot(Pigment, float3(.2126,.7152,.0722));
float throughY = dot(Backscatter, float3(.2126,.7152,.0722));
float mask2 = Transmission * Transmission;
float leaf = saturate((mask2 * mask2) * (Transmission * 25000.));
float leafSeed = saturate(TreeSeed*.72 + pigmentY*.95 + Transmission*.09);
float treeBias = leafSeed - .5;
float maturity = max(Harvest.r, Harvest.a);
float flush = saturate(Harvest.a * (1.24 - .68*Harvest.r));
float amber = smoothstep(.21, .86, Harvest.g + treeBias*.39);
float straw = smoothstep(.24, .93, 1. - maturity + treeBias*.28);
float seasonal = max(flush*.71, max(amber, straw));

float3 spring = float3(.57, 1.42, .47);
float3 autumn = lerp(VALE_GOLD, VALE_COPPER, leafSeed);
float3 dry = lerp(float3(1.05,.72,.44), float3(.86,.43,.20), leafSeed);
float3 tint = lerp(lerp(spring, autumn, amber), dry, straw);
float water = saturate(Weather.g*.84 + Weather.r*.31);
float hoar = Harvest.b * (.12 + .14*straw);
float3 response = lerp(tint, float3(1.25,1.31,1.35), hoar);
float coat = saturate(seasonal*.91 + hoar);

float3 lit = lerp(Pigment, pigmentY*response, coat) * (1. - .16*water);
float3 scatter = lerp(Backscatter, throughY*response, coat) * (1. - .47*straw - .09*water);
VeinLight = lerp(Backscatter, scatter, leaf);
LeafRoughness = lerp(Rough, saturate(Rough + .08*straw - min(.24*water, max(0., Rough-.17))), leaf);
return lerp(Pigment, lit, leaf);
"""


def shader(tree):
    # Hornbeam crowns turn ochre. The lower elder leaves bleach to straw.
    gold = "float3(2.07,1.01,.22)" if tree else "float3(1.62,1.15,.28)"
    copper = "float3(1.68,.56,.14)" if tree else "float3(1.51,.72,.23)"
    return CODE.replace("VALE_GOLD", gold).replace("VALE_COPPER", copper)
