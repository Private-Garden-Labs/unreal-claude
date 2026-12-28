"""Habitat rasters for Epic PCG Biome. All coordinates and water levels use metres.

This module supplies continuous suitability fields. Epic's sampler graphs generate
the points, resolve collisions and asset choices, and spawn the actual instances.
"""
from array import array
from dataclasses import dataclass
from math import ceil, cos, floor, hypot, isfinite, sin
from struct import pack


# Color channels are listed in RGB order. The last channel is also useful to
# materials which need a moisture signal independent of plant distributions.
CHANNELS = {
    "Overstory": ("canopy", "conifer", "sapling"),
    "Ground": ("shrub", "fern", "fallen"),
    "Grassland": ("grass", "flower", "reed"),
    "Geology": ("rock", "scree", "moisture"),
    "Fields": ("crop", "tilled", "fertility"),
    "Tide": ("dune", "wrack", "spray"),
    "Margins": ("verge", "track", "headland"),
    "Hills": ("thicket", "scrub", "moss"),
    "Moor": ("heath", "bracken", "humus"),
}


def saturate(t):
    return 0.0 if t <= 0.0 else 1.0 if t >= 1.0 else t


def ramp(start, end, x):
    t = saturate((x - start) / (end - start))
    return t * t * (3.0 - 2.0 * t)


def convex_hull(points):
    """Small bounding polygon for the marsh spline, clipped by the reed mask."""
    def side(items):
        result = []
        for p in items:
            while len(result) > 1:
                a, b = result[-2:]
                cross = (b[0]-a[0])*(p[1]-a[1]) - (b[1]-a[1])*(p[0]-a[0])
                if cross > 0:
                    break
                result.pop()
            result.append(p)
        return result[:-1]

    ps = sorted(set(points))
    return side(ps) + side(reversed(ps)) if len(ps) >= 3 else []


@dataclass
class Field:
    bounds: tuple
    width: int
    height: int
    z_range: tuple
    pixels: dict
    marsh: list
    heights: array
    reed_envelope: bytearray | None = None

    def window(self, bounds, layer="reed"):
        """Extrema and the buffered footprint of a sparse layer inside a tile."""
        x0, y0, x1, y1 = self.bounds
        w, h = self.width, self.height
        dx, dy = (x1-x0)/w, (y1-y0)/h
        left = max(0, int((bounds[0]-x0)/dx))
        right = min(w, ceil((bounds[2]-x0)/dx))
        bottom = max(0, int((bounds[1]-y0)/dy))
        top = min(h, ceil((bounds[3]-y0)/dy))
        minimum, maximum = float("inf"), -float("inf")
        border = []
        image, offset = next((name, 2-lanes.index(layer)) for name, lanes in CHANNELS.items()
                             if layer in lanes)
        mask = self.pixels[image]
        for j in range(bottom, top):
            first, last = j*w+left, j*w+right
            row = self.heights[first:last]
            minimum, maximum = min(minimum, min(row)), max(maximum, max(row))
            band = (self.reed_envelope[first:last] if layer == "reed" and self.reed_envelope is not None
                    else mask[3*first+offset:3*last:3])
            eligible = band.strip(b"\0\1\2")
            if eligible:
                a = right - len(band.lstrip(b"\0\1\2"))
                b = a + len(eligible) - 1
                y = y0+(j+.5)*dy
                for x in (x0+(a+.5)*dx-5., x0+(b+.5)*dx+5.):
                    border.extend(((x, y-5.), (x, y+5.)))
        # Stable vertical bounds avoid changing PCG's sampler grid when a
        # distant mountain or slight terrain edit alters the regional extrema.
        return (minimum//16*16., ceil(maximum/16.)*16.), convex_hull(border)

    def tga(self, name):
        # Uncompressed 24-bit TGA, origin at the first (minimum-Y) row.
        return pack("<BBBHHBHHHHBB", 0, 0, 2, 0, 0, 0, 0, 0, self.width,
                    self.height, 24, 32) + self.pixels[name]

    def channel(self, layer):
        for name, lanes in CHANNELS.items():
            if layer in lanes:
                return self.pixels[name][2-lanes.index(layer)::3]
        raise KeyError(layer)


def sample(region):
    """Evaluate habitat once per texel, using finite differences in world space.

    The default northern temperate catchment has afternoon sun in the southwest
    and stronger winds on high ground and slopes facing −X. Heights are relative
    to the regional datum. Water returns signed bank distance and surface level.
    Optional callables allow an artist to open a meadow or override soil and
    midday sun without editing generator graphs. At an estuary, salinity and
    sea_exposure express relative seawater strength and wave exposure (0–1).
    """
    x0, y0, x1, y1 = bounds = tuple(region["bounds"])
    cell = float(region.get("cell", 1.0))
    if not (x1 > x0 and y1 > y0 and cell > 0):
        raise ValueError("Invalid habitat bounds or cell size")
    w, h = ceil((x1-x0)/cell), ceil((y1-y0)/cell)
    if w < 2 or h < 2 or w*h > 4096**2 or max(w, h) > 65535:
        raise ValueError("Divide oversized regions or increase the habitat cell size")
    dx, dy = (x1-x0)/w, (y1-y0)/h
    xs = [x0 + (i+.5)*dx for i in range(w)]
    ys = [y0 + (j+.5)*dy for j in range(h)]
    terrain, water = region["height"], region["water"]
    clearance = region.get("clearance", lambda x, y: 1e6)
    meadow, soil, exposure = (region.get(key) for key in ("meadow", "soil", "sun"))
    grove = region.get("woodland")
    focus_x, focus_y = region.get("focus", ((x0+x1)/2, (y0+y1)/2))
    focus_radius = float(region.get("focus_radius", 225.0))
    if focus_radius <= 0:
        raise ValueError("focus_radius must be positive")
    seed = int(region["seed"])
    u = 97*sin(seed * .3791)
    v = 89*cos(seed * .734)
    z = array("f", (terrain(x, y) for y in ys for x in xs))
    if not all(map(isfinite, z)):
        raise ValueError("Terrain contains a nonfinite height")
    zmin, zmax = min(z), max(z)
    # Keep climate independent of the current regional low point. Moving a
    # channel bed in one tile must not alter every tile's apparent elevation.
    base = float(region.get("datum", 0.))
    # These are habitat parameters, not a local weather forecast or flow model.
    climate = float(region.get("temperature", 14.0))
    rainfall = float(region.get("rainfall", .62))
    tree_line = float(region.get("tree_line", 260.0))
    if not all(map(isfinite, (base, climate, rainfall, tree_line, focus_radius, focus_x, focus_y))):
        raise ValueError("Nonfinite habitat control")
    if tree_line <= 0. or not 0. <= rainfall <= 1.:
        raise ValueError("Tree line must be positive and rainfall must be within [0, 1]")
    crop = region.get("crop")
    recovery = region.get("recovery")
    margins = region.get("margins")
    pasture = region.get("pasture_clearance")
    grazing = region.get("grazing")
    bank_grass = region.get("pasture_shape")
    hills = region.get("hills")
    moor = region.get("moor")
    salinity, waves = region.get("salinity"), region.get("sea_exposure")
    if salinity is not None and not callable(salinity):
        raise ValueError("salinity must be a function of x,y")
    if waves is not None and (not callable(waves) or not salinity):
        raise ValueError("sea_exposure requires salinity(x,y) and a function of x,y")
    reserve_log_room = bool(region.get("windthrow"))
    grow_in_clearings = region.get("allow_crop_in_clearance", False)
    imagery = {name: bytearray(3*w*h) for name in ("Overstory", "Ground", "Grassland", "Geology")}
    over, ground, grassland, geology = imagery.values()
    if crop:
        fields = imagery["Fields"] = bytearray(3*w*h)
    if salinity:
        tide = imagery["Tide"] = bytearray(3*w*h)
    if margins:
        edges = imagery["Margins"] = bytearray(3*w*h)
    if hills:
        flanks = imagery["Hills"] = bytearray(3*w*h)
    if moor:
        high = imagery["Moor"] = bytearray(3*w*h)
    marsh = []
    for j, y in enumerate(ys):
        top = max(0, j-1)
        bottom = min(h-1, j+1)
        lower, upper = None, None
        for i, x in enumerate(xs):
            k = j*w + i
            a, b = max(0, i-1), min(w-1, i+1)
            gx = (z[j*w+b] - z[j*w+a]) / ((b-a)*dx)
            gy = (z[bottom*w+i] - z[top*w+i]) / ((bottom-top)*dy)
            slope = hypot(gx, gy)
            level = z[k]
            elevation = level - base
            distance, stage = water(x, y)
            space = clearance(x, y)
            if not (isfinite(distance) and isfinite(stage) and isfinite(space)):
                raise ValueError(f"Nonfinite water or exclusion at {x}, {y}")
            # A distant river on a different terrace must not drown a lower field.
            near = ramp(36., 0., distance)
            head = level-stage
            dry = max(1.-near, ramp(.06, .48, head)) * ramp(-.15, .55, distance)
            flood = near * ramp(2.4, .08, head)
            sunlight = saturate(exposure(x, y)) if exposure else saturate(
                (.72 + .48*gx + .36*gy) / (1 + slope*slope)**.5)
            wind = saturate(.13 + .32*gx + .6*ramp(18, 123, elevation))
            temperature = climate - .0065*elevation + 3.2*(sunlight-.72) - 2*wind
            fertile = saturate(soil(x, y)) if soil else (
                ramp(1.05, .09, slope) * (.8 + .2*ramp(57, 8, distance)))
            moisture = saturate(.15 + .51*rainfall + .25*fertile + .51*near +
                                .21*flood - .24*sunlight - .24*wind - .12*slope)
            # Uneven stands on connected patches. Vary broad forest margins
            # separately from small undergrowth gaps to avoid concentric bands.
            X, Y = x+u, y+v
            ribbon = sin(.051*X + 1.4*cos(.037*Y) + .27*sin(.16*Y))
            stand = .50 + .22*ribbon + .22*cos(.046*Y + .057*X) + .12*sin(.11*Y - .025*X)
            tuft = saturate(.52 + .25*cos(.24*X + .16*Y) + .2*sin(.45*Y - .10*X)
                            + .14*sin(1.45*X - .63*Y))
            opening = saturate(meadow(x, y)) if meadow else 0.
            intact = ramp(.6, 4., space)
            growth = (ramp(1.16, .43, slope) * ramp(tree_line, tree_line*.71, elevation)
                      * ramp(1., 9., temperature))
            woodland = (growth * ramp(.12, .67, stand + .34*(moisture-.38))
                        * (1.-opening) * (.22+.78*intact))
            richness, gap = grove(x, y) if grove else (0., 0.)
            if richness:
                # Thick banks of old forest with shafts of light in the rides.
                # Both the mature canopy and the regeneration still require
                # suitable soil, a tolerable slope and room outside the path.
                potential = growth*(1.-opening)*(.22+.78*intact)
                woodland += (potential-woodland)*.88*richness
                woodland *= 1.-.92*gap
            timber = woodland * dry * ramp(.45, 2.4, distance) * ramp(.55, 2., space)
            needle = ramp(-7, 92, elevation + 34*wind - 41*near + 14*ribbon)
            broadleaf = timber * (1. - .94*needle)
            conifer = timber * (.06 + .94*needle)
            cover = (1. - sunlight*.55)*woodland
            approach = ramp(focus_radius*1.72, focus_radius*.82, hypot(x-focus_x, y-focus_y))
            close = max(approach, .87*near)
            undisturbed = dry * ramp(.15, .95, space) * growth
            young = woodland*undisturbed*(.35+.65*tuft)*(.38+.62*close)
            scrub = undisturbed*(.13+.67*woodland)*tuft*(.31+.69*close)
            fern = undisturbed*moisture*(.13+1.23*cover+.24*near)*(.24+.76*tuft)*(.21+.79*close)
            fallen = woodland*dry*ramp(1.5, 4., space)*ramp(.44, .1, slope)*(.56+.44*near)
            if reserve_log_room:
                # The longest log is six metres. Keep the whole trunk clear
                # of a flooded bed or door, and favour damp, sheltered slopes.
                fallen *= (ramp(2.4, 4.7, distance)*ramp(2.7, 5., space)*
                           (.68+.47*moisture)*ramp(.34, .12, slope))
            floor = (dry*ramp(.04, .74, space)*ramp(.95, .3, slope) *
                     (.13+.87*approach) * (.37+.63*tuft))
            meadow_grass = floor*(.96-.61*woodland)*(.66+.34*fertile)
            flowers = (floor*(1.-.91*woodland)*sunlight*ramp(.52, .87, tuft)*
                       ramp(.65, 1.8, distance))
            if richness:
                deep = undisturbed*richness*(1.-opening)*(.39+.61*tuft)
                shelter = deep*ramp(.08, .74, moisture)
                young += deep*(.37+.41*tuft)*(1.-gap)
                scrub += deep*(.24+.52*moisture)*(1.-.74*gap)
                fern += shelter*(.86+.44*cover)*(1.-.49*gap)
                fallen *= 1.+1.21*richness
                meadow_grass += floor*richness*(.17+.26*gap)
                flowers += floor*gap*sunlight*.37
            if recovery:
                # The crop mask fades in the first year. Allow a brief grassy
                # phase, then pioneer thickets, then the native stand in full.
                former, phase = recovery(x, y)
                if former and 0. < phase < 1.:
                    speed = .71+.26*fertile+.19*moisture+.12*tuft
                    age = phase*speed
                    interval = former*ramp(1., .72, phase)
                    pioneer = interval*ramp(0., .14, age)*ramp(.82, .31, age)
                    clearing = interval*ramp(.68, .15, age)
                    exposed = interval*ramp(.89, .26, age)
                    broadleaf *= 1.-exposed
                    conifer *= 1.-exposed
                    fallen *= 1.-interval*ramp(.95, .42, age)
                    young = young*(1.-clearing) + .98*pioneer*undisturbed*tuft*(1.-opening)
                    scrub = scrub*(1.-clearing) + .79*pioneer*undisturbed*(.24+.76*tuft)
                    fern *= 1.-.86*clearing
                    meadow_grass += .64*clearing*floor
                    flowers += .58*clearing*floor*sunlight*tuft
            reeds = (near*ramp(-.63, -.21, head)*ramp(.89, .14, head) *
                     ramp(.53, .13, slope)*ramp(.05, .53, space)*(.29+.71*tuft))
            spray = wash = wave = 0.
            if salinity and near > 0.:
                # Artistic shore controls. Freshwater tributaries receive the
                # exact inland result even inside the same regional texture.
                salt = salinity(x, y)
                wave = waves(x, y) if waves and salt else wind
                if not (0. <= salt <= 1. and 0. <= wave <= 1.):
                    raise ValueError(f"Invalid salinity or sea exposure at {x}, {y}")
                spray = salt * near * ramp(13., .36, head) * (.44+.56*wave)
                wash = salt * near * ramp(2.4, .18, head)
                woody = 1.-ramp(.04, .69, spray+.58*wash)
                broadleaf *= woody
                conifer *= woody
                young *= woody
                fallen *= woody
                scrub *= 1.-ramp(.17, .87, spray+.44*wash)
                fern *= 1.-ramp(.03, .57, spray+.71*wash)
                flowers *= 1.-ramp(.05, .61, spray+.82*wash)
                meadow_grass *= 1.-ramp(.18, .92, spray+.70*wash)
                reeds *= 1.-ramp(.11, .83, wash*(.84+.73*wave))
            if reeds > .01:
                lower = x if lower is None else lower
                upper = x
            talus = ramp(.26, .92, slope)
            shore = ramp(5.6, .05, abs(distance))*ramp(-2.2, -.18, head)
            shelf = ramp(-5., -1.6, head) if distance < 0 else 1.
            boulder = (ramp(.6, 2., space) * shelf * (.03+.79*talus+.6*shore) *
                       (.54+.46*tuft))
            scree = (ramp(.05, .44, space) * shelf * (.025+.47*talus+.92*shore) *
                     (.3+.7*tuft) * (.2+.8*close))
            index = 3*k
            wild = 1.
            if crop:
                cultivated = saturate(crop(x, y))
                wild = 1.-cultivated
                protected = 1. if grow_in_clearings else ramp(.08, .68, space)
                crop_cover = (cultivated * protected * dry * ramp(.48, .17, slope) *
                              ramp(.29, .61, sunlight) * ramp(2., 10., temperature) *
                              (.56+.44*fertile) * (.79+.21*tuft))
                if salinity:
                    crop_cover *= 1.-ramp(.04, .6, spray+wash)
                fields[index] = round(255*fertile)
                fields[index+1] = round(255*cultivated)
                fields[index+2] = round(255*crop_cover)
            if salinity:
                # Coarser deposits on the exposed strandline. Windblown
                # tussocks grow behind it, clear of the flooded beach.
                dry_shore = dry * ramp(.12, 1., space) * wild * ramp(.77, .14, slope)
                strand = ramp(7., 1., distance)*ramp(1.7, .45, head)
                wrack = dry_shore * wash * strand * (.54+.46*tuft) * (.36+.64*wave)
                dune = dry_shore * spray * ramp(.84, 3.9, distance) * ramp(.3, 1.1, head) * (.42+.58*tuft)
                scree *= 1.+.39*wave*wash
                tide[index] = round(255*spray)
                tide[index+1] = round(255*wrack)
                tide[index+2] = round(255*dune)
            if margins and 0. < space < 5. and wild and dry:
                # Short fescue survives traffic on the near shoulder. Taller
                # grass and wild flowers take over beyond it, especially in
                # well-lit headlands that the plough does not reach.
                track, headland = margins(x, y)
                edge = min(track, headland)
                if 0. < edge < 5.:
                    verge = ramp(2.94, .94, track)
                    field = ramp(3.43, 1.15, headland)
                    site = dry*ramp(.89, .22, slope)*ramp(0., .18, space)
                    if salinity:
                        site *= 1.-ramp(.04, .6, spray+wash)
                    foot = site*max(verge, field)*(.58+.42*tuft)*(.78+.22*fertile)
                    shoulder = (site*ramp(.11, .77, space)*max(ramp(4.12, 1.52, track),
                                ramp(4.94, 2.12, headland))*(.64+.36*tuft))
                    meadow_grass += shoulder*(.71+.28*field)
                    flowers += (.16+.43*field)*shoulder*sunlight*tuft
                    edges[index] = round(255*field*site*wild)
                    edges[index+1] = round(255*verge*site*wild)
                    edges[index+2] = round(255*foot*wild)
            if pasture and wild and dry and (space < 4. or approach > 0.):
                gap = pasture(x, y) if space < 4. else space
                if gap > 0.:
                    lawn = (dry*ramp(.04, .57, gap)*ramp(1.02, .38, slope) *
                            (.08+.92*approach)*(.58+.42*tuft)*(.96-.27*woodland)*(.7+.30*fertile))
                    if salinity:
                        lawn *= 1.-ramp(.18, .92, spray+.7*wash)
                    if grazing and space < 2.:
                        turf = grazing.cover(x, y)*dry*ramp(.82, .31, slope)*ramp(.1, .84, gap)
                        lawn = max(lawn, turf*(1.-ramp(.04, .53, spray+wash)))
                    meadow_grass = max(meadow_grass, lawn)
                    if gap < 3.5:
                        track, plot = margins(x, y)
                        track = ramp(2.42, 1.18, track)
                        plot = ramp(2.93, 1.34, plot)
                        edge = max(track, plot)
                        if edge:
                            site = dry*ramp(.96, .29, slope)*ramp(0., .14, gap)
                            if salinity:
                                site *= 1.-ramp(.04, .6, spray+wash)
                            foot = site*edge*(.84+.16*tuft)*(.91+.09*fertile)
                            edges[index] = round(255*plot*site*wild)
                            edges[index+1] = round(255*track*site*wild)
                            edges[index+2] = round(255*foot*wild)
            if bank_grass and dry and wild and 0. < distance < 2.64 and .06 < head < 1.64:
                # Keep the transition between open reeds and the grassy bank
                # patchy. Submerged soil and salt-sprayed shores stay clear.
                shore = (dry*ramp(2.64, .62, distance)*ramp(1.64, .34, head)*
                         ramp(.91, .21, slope)*ramp(.04, .46, pasture(x, y))*
                         (.22+.78*approach)*(.48+.52*tuft)*(.42+.58*moisture))
                if salinity:
                    shore *= 1.-ramp(.04, .6, spray+wash)
                edges[index+2] = max(edges[index+2], round(255.*.33*shore*wild))
            if hills and wild and dry and slope > .32:
                # The hillside palette has its own mask. It leaves the
                # original forest, scree, wildflowers and deadwood untouched.
                wood, bush, low = hills.weights(x, y, level, slope, distance, space)
                sheltered = wild*dry*(1.-ramp(.02, .38, spray+wash))
                flanks[index] = round(255*low*sheltered)
                flanks[index+1] = round(255*bush*sheltered)
                flanks[index+2] = round(255*wood*sheltered)
            if moor and wild and dry and slope > .24:
                # This channel is independent of every preceding plant
                # layer. Coastal spray and crop reservations still apply.
                heath, bracken, humus = moor.weights(x, y, level, slope, distance, space)
                inland = wild*dry*(1.-ramp(.02, .38, spray+wash))
                high[index] = round(255*humus*inland)
                high[index+1] = round(255*bracken*inland)
                high[index+2] = round(255*heath*inland)
            for buf, r, g, bval in ((over, broadleaf, conifer, young),
                                    (ground, scrub, fern, fallen),
                                    (grassland, meadow_grass, flowers, reeds),
                                    (geology, boulder, scree, moisture)):
                if wild != 1.:
                    r *= wild
                    g *= wild
                    if buf is not geology:
                        bval *= wild
                buf[index] = round(255*saturate(bval))
                buf[index+1] = round(255*saturate(g))
                buf[index+2] = round(255*saturate(r))
        if lower is not None:
            # Buffer the spline for interpolation and LocalBiomeCore cache cells.
            for x in (lower-5., upper+5.):
                marsh.extend(((x, y-5.), (x, y+5.)))
    result = Field(bounds, w, h, (zmin, zmax), imagery, convex_hull(marsh), z)
    if region.get("rapids"):
        region["rapids"].filter(result)
    return result


def windthrow(field, trunks, radius):
    """Open the crown around measured fallen wood, preserving crop and flood exclusions.

    A trunk is an (ax, ay, bx, by) segment in world metres. Integrate the maximum
    influence once per texel so intersecting logs produce order-independent masks.
    """
    if not isfinite(radius) or radius <= 0.:
        raise ValueError("Windthrow radius must be positive")
    x0, y0, x1, y1 = field.bounds
    dx, dy = (x1-x0)/field.width, (y1-y0)/field.height
    influence = {}
    for ax, ay, bx, by in trunks:
        vx, vy = bx-ax, by-ay
        square = max(vx*vx+vy*vy, 1.e-6)
        i0 = max(0, floor((min(ax, bx)-radius-x0)/dx))
        i1 = min(field.width, ceil((max(ax, bx)+radius-x0)/dx))
        j0 = max(0, floor((min(ay, by)-radius-y0)/dy))
        j1 = min(field.height, ceil((max(ay, by)+radius-y0)/dy))
        for j in range(j0, j1):
            y = y0+(j+.5)*dy-ay
            for i in range(i0, i1):
                x = x0+(i+.5)*dx-ax
                t = saturate((x*vx+y*vy)/square)
                distance = hypot(x-t*vx, y-t*vy)
                if distance < radius:
                    k = 3*(j*field.width+i)
                    influence[k] = min(influence.get(k, radius), distance)
    crowns = field.pixels["Overstory"]
    ground = field.pixels["Ground"]
    herbs = field.pixels["Grassland"]
    soil = field.pixels["Geology"]
    affected = 0
    for k, distance in influence.items():
        # A zero floor suitability can mark a saturated bed, a cultivated field
        # or an excluded settlement. Never make such a place eligible for trees.
        if not herbs[k+2] or not (crowns[k+2] or crowns[k+1]):
            continue
        gap = ramp(radius, radius*.21, distance)
        damp = ramp(min(radius, 1.94), .13, distance)
        collar = ramp(.32, 1.32, distance)*gap
        affected += 1
        crowns[k+2] = round(crowns[k+2]*(1.-gap))
        crowns[k+1] = round(crowns[k+1]*(1.-gap))
        crowns[k] = min(255, round(crowns[k]*(1.-.86*damp)+111.*collar))
        ground[k+1] = min(255, round(ground[k+1]+87.*damp+48.*collar))
        ground[k+2] = min(255, round(ground[k+2]+61.*collar))
        herbs[k+2] = min(255, round(herbs[k+2]+73.*collar))
        herbs[k+1] = min(255, round(herbs[k+1]+29.*collar))
        soil[k] = min(255, round(soil[k]+64.*damp))
    return affected
