"""One survey for the channel, footpaths, village, landmarks and the player's atlas.

X north, Y east. Heights are metres relative to the old mill gauge datum.
The world seed controls climate-independent terrain and ecosystem placement.
"""
SEED = 41729
HALF = 504
REGION = "Aster"
LEVEL = "/Game/Vale/Regions/L_AsterVale"


def hydrology():
    # River stations give X, Y, stage, full width, channel depth and flow speed.
    # Upstream and downstream are separate Water bodies at the flight of a fall.
    return dict(region=REGION, rivers=[
        dict(name="Snowmelt", style="Spring", points=[
            (469,-136,105,3.8,.72,1.9),(436,-131,89,4.2,.91,2.1),
            (421,-107,80,4.8,1.,2.2),(398,-96,68,5.1,1.22,2.5),
            (372,-99,61.2,5.9,1.43,1.9),(353,-95,61.2,6.6,1.9,.8)]),
        # A long dilation on the upper stream lets the headwater's level
        # win just below the fall where the two water meshes almost meet.
        dict(name="Fell Beck", style="Torrent", dilation=.61, points=[
            (298,-70,61.2,7.,1.43,.95),(275,-72,61.2,6.,1.38,1.2),
            (252,-65,56.,4.8,1.2,2.2),(232,-43,48.6,6.,1.,2.65),
            (214,-44,42.5,6.4,1.12,2.3),(199,-33,37.,5.1,.94,2.75),
            (176,-34,32.,6.6,1.31,1.79),(164,-23,29.3,7.4,1.16,2.05),
            (155,-18.6,28.4,6.4,.91,2.4),(149,-18.,28.1,6.,.90,2.75)]),
        dict(name="Aster", points=[
            # Cover the last wet shelf beneath the jets. Stop short of the
            # lip's WaterInfo dilation where the headwaters are 16 m higher.
            (148.13,-17.76,11.8,9.,3.2,1.1),
            (144,-17.5,11.8,13.4,3.4,1.7),(134,-16.2,11.75,21.,3.7,1.22),
            (121,-11.8,11.2,16.3,2.55,1.45),(105,-14.,10.15,10.4,1.53,2.28),
            (91,-10.,9.2,9.3,1.24,2.02),(81,-2.5,8.62,13.7,2.2,1.46),
            (68,1.,8.35,15.,2.38,1.05),(58,0.,8.21,13.5,1.62,1.23),
            (51,0.,8.09,13.1,1.46,1.5),(39,-.6,7.88,12.4,1.45,1.54),
            (26,-1.,7.53,15.2,2.14,1.15),(11,-6.4,7.31,17.,2.41,1.01),
            (-4,-8.7,7.16,14.4,2.12,1.23),(-18,-5.,6.96,12.8,1.47,1.42),
            (-27,-4.,6.81,10.1,.65,1.55),(-37,-6.,6.65,13.3,1.45,1.24),
            (-53,-15.,6.42,14.,1.92,1.05),(-68,-16.,6.1,16.,1.96,1.15),
            (-79,-8.,5.67,11.6,1.14,1.63),(-87,4.,5.36,12.8,1.68,1.42),
            (-98,11.,5.08,17.1,2.04,.98),(-115,10.,4.85,22.3,2.4,.77),
            (-132,5.,4.8,29.5,3.1,.52),(-151,6.,4.8,35.,3.6,.4)]),
        dict(name="Low Water", points=[
            (-247,24.,4.8,30.,4.,.42),(-274,19.,4.8,19.,2.5,.75),
            (-301,23.,4.74,16.,2.4,.97),(-325,42.,4.15,13.,1.6,1.41),
            (-354,46.,3.73,15.,2.1,1.27),(-391,22.,2.86,17.,2.3,1.1),
            (-428,15.,2.2,23.,3.,1.),(-481,33.,1.,18.,2.6,1.27),
            (-532,36.,.45,23.,3.2,1.24)]),
        dict(name="Greywash", style="Creek", points=[
            (159,-325,74.,2.4,.6,.97),(132,-287,58.,3.7,.74,1.56),
            (103,-260,47.,4.6,.93,1.68),(88,-227,38.2,5.8,1.05,1.71),
            (54,-199,28.7,4.9,.98,1.78),(28,-191,22.7,4.2,.93,1.68),
            (3,-166,17.3,5.7,1.13,1.26),(-23,-159,15.,5.2,.92,1.48),
            (-52,-131,11.8,6.,1.05,1.32),(-61,-105,10.,5.5,1.,1.24),
            (-77,-84,8.4,5.8,1.16,1.17),(-83,-61,6.92,6.4,1.38,1.21),
            (-109,-42,5.4,7.,1.54,1.2),(-135,-35,4.8,9.,1.92,.94),
            (-152,-30,4.8,10.,2.,.61)]),
        dict(name="Snipe Run", points=[
            (-114,98.,5.15,6.1,.81,.39),(-128,89.,5.04,4.4,.68,.53),
            (-136,72.,4.9,5.1,.75,.49),(-152,58.,4.8,7.1,1.21,.45),
            (-169,48.,4.8,9.3,1.61,.38)])],
        lakes=[
            dict(name="Glass Tarn", style="Tarn", level=61.2, depth=9., points=[
                (360,-104),(348,-130),(319,-124),(302,-108),(276,-92),
                (281,-61),(302,-40),(321,-46),(349,-58),(358,-79)]),
            dict(name="Mere", style="Lake", level=4.8, depth=10.4, points=[
                (-122,11),(-135,-10),(-136,-33),(-165,-53),(-202,-50),
                (-224,-67),(-251,-58),(-262,-20),(-280,2),(-282,28),
                (-268,43),(-247,51),(-236,73),(-221,85),(-192,76),
                (-177,60),(-155,59),(-142,38),(-128,29)]),
            dict(name="Snipe Fen", style="Marsh", level=5.15, depth=1.5, points=[
                (-123,91),(-111,77),(-102,71),(-87,79),(-70,76),(-60,83),
                (-74,95),(-81,103),(-78,123),(-90,134),(-104,118),(-115,113)])],
        falls=[dict(name="Seven Veils", lip=(149.,-18.,28.1), pool=(144.,-17.5,11.8),
                    width=6.15, entrainment=True)],
        floats=[dict(name="Alder", location=(67.,1.75,8.34), yaw=192.),
                dict(name="Birch", location=(22.,-3.,7.46), yaw=166.),
                dict(name="Drift", location=(-181.,-34.,4.8), yaw=74.)])


# A *center* and a front normal along -X before rotation. Each pad gives an
# accessible forecourt beyond the front steps and a margin around the eaves.
SITES = [
    dict(name="Threadmill", kind="mill", x=55., y=12.45, z=8.77, yaw=0., water=-.61),
    dict(name="Millers Row", kind="cottage", x=65., y=27., z=10.31, yaw=15.),
    dict(name="Toll House", kind="keeper", x=28., y=25., z=10.05, yaw=-160.),
    dict(name="The Corn Exchange", kind="market", x=47., y=31., z=10., yaw=7.),
    dict(name="Bell Well", kind="well", x=38., y=30., z=10., yaw=0.),
    dict(name="Salt Loft", kind="shed", x=58., y=39., z=10.4, yaw=31.),
    dict(name="Greenbank", kind="farm", x=-17., y=-48., z=9.18, yaw=-90.),
    dict(name="Thresher Barn", kind="shed", x=-30., y=-48., z=9.15, yaw=-70.),
    dict(name="Reed House", kind="cabin", x=-160., y=-71., z=8.91, yaw=-107.),
    dict(name="Shepherds Rest", kind="cabin", x=292., y=-24., z=65., yaw=70.)]
# X, Y, half lengths, heading. The dividing headland is wide enough for a cart.
FIELDS = [(6.,-53.,13.,13.,-4.),(7.,-82.,14.,11.,-4.),(-23.,-78.,11.,15.,-4.)]
# Ellipse centre and half-widths in metres, then local head count.
PASTURES = (("Greenbank",-9.,-26.,13.,4.35,10),("Rest",311.,-24.,8.5,4.5,7))
# Narrow scour grooves between the outlying toe of the rock and the bank.
# (centre, downhill unit axis, half-length, half-width, depth). Measured
# metre-grid sites at which a dry-season drop could pinch off a channel.
SCOURS=(((235.2,-49.),(-.7071,.7071),3.2,1.64,.20),
        ((69.2,-207.),(-.838,.546),3.2,1.64,.20),
        ((52.8,-200.6),(-.838,.546),3.2,1.64,.20),
          ((-58.54,-104.67),(-.450,.893),3.2,1.64,.20),
          ((158.36,-324.10),(-.578,.816),2.45,1.20,.18))
# Channels cut through interbedded stone before reaching the low glacial trough.
INCISED=("Greywash","Snowmelt")
# Modern warning bell by the high bridge, former tower on the drowned ridge.
TOWERS = [(33.,-13.6,9.384),(-200.,17.,7.53)]
# Farm boundary trees deliberately left standing when this reach was cleared.
# Name, survey position, hornbeam habit, scale and heading. Gaps frame the falls.
STANDARDS=[
    ("Rush",6.,15.4,"Field_04",.94,-42.),
    ("Silt",-1.,-18.7,"Forest_08",.81,74.),
    ("Orchard",11.,-22.7,"Field_04",1.14,155.),
    ("GrainLane",24.,-31.,"Forest_10",.95,94.),
    ("Rookery",47.,-16.5,"Forest_04",.96,15.),
    ("Footgate",52.,-28.7,"Forest_08",.81,57.),
    ("Lean",72.,11.3,"Forest_07",1.13,11.),
    ("Green",40.6,39.6,"Field_04",.89,37.),
    ("Croft",69.,34.5,"Forest_09",1.14,116.),
    ("Belfry",29.,-22.,"Forest_09",.82,-99.),
    ("FishTrap",33.,16.,"Forest_10",.84,-11.),
    ("StockRoad",25.,-95.,"Field_04",.92,101.),
    ("Sheaves",-12.,-56.,"Forest_10",.92,-92.),
    ("Rake",-31.,-60.,"Forest_09",1.12,-112.),
    ("Hayloft",-43.,-29.,"Field_04",.81,15.),
    ("Nest",-29.,14.,"Forest_07",.73,-12.),
    ("Floodplain",-63.,19.,"Field_04",1.08,-71.),
    ("GravelBar",-205.,24.,"Forest_08",.88,88.),
    ("Clerestory",-196.,13.,"Forest_09",.85,-16.)]
STOPS = [
    ("Millrace", 1., 9., -14., -4.),
    ("Seven Veils", 114., 2.5, -30., 8.),
    ("Greenbank", -13., -34., 0., -3.),
    ("Weirfold", 38., 14.5, 23., -4.),
    ("Greywood", 14., -130., 139., -5.),
    ("The Mere", -149., -55., 137., -5.),
    ("Snipe Fen", -79., 63., 49., -5.),
    ("Bell Crag", 51., 167., -107., -19.)]
BIKES = [(21.,13.,12.),(-23.,-36.5,0.),(-146.25,-55.95,14.)]
NODES = {
    "Home0":(-17.,-41.), "Home1":(59.,25.4), "Home2":(34.,27.2),
    "Mill":(48.4,12.45), "Market":(42.4,30.3), "Bank":(23.,8.5),
    "Field":(11.,-37.), "Crossing":(-27.,5.2),
    "Plaza":(38.,22.), "Cross":(38.,12.), "East":(38.,8.5), "Crown":(38.,-.6),
    "West":(38.,-9.7), "Gate":(38.,-17.), "Hedge":(26.,-34.), "Lane":(11.,-34.),
    "Fork":(-17.,-34.), "Wade":(-27.,-32.), "Flat":(-27.,-12.), "Ford":(-27.,-4.),
    "Shingle":(-27.,4.), "Hazel":(-13.,10.5), "Rise":(1.,9.), "Hollow":(12.,8.),
    "Race":(28.,10.), "Yard":(48.,21.), "Kiln":(57.,22.), "Awning":(42.,24.),
    "Stile":(29.,14.), "Shore":(-41.,6.)}
LINKS = [
    "Home0 Fork Lane Hedge Gate West Crown East Cross Plaza Awning Market",
    "Field Lane", "Fork Wade Flat Ford Shingle Crossing Hazel Rise Hollow Race Stile Cross",
    "Crossing Shore", "Bank Race", "Home2 Plaza", "Cross Mill Yard Kiln Home1",
    "Plaza Yard", "Awning Yard", "Yard Home1", "Race Cross"]
# The bridge has a mild crown. The flat low-water causeway goes under once
# runoff lifts the river by eighteen centimetres.
DECK = {"West":9.58, "Crown":10.04, "East":9.58, "Flat":6.98, "Ford":6.98, "Shingle":6.98}
# Additional footpaths, half-width and survey points. The last climb passes
# below the waterfall and reaches the tarn by the east ridge.
TRAILS = [
    (1.12, [(38,22),(34,26),(34,34),(35,38),(46,51),(65,54),(88,43),(106,24),(114,2.5),(126,-.5),(136,-2)]),
    (1.06, [(48,21),(57,21),(71,18),(84,13),(99,6),(114,2.5)]),
    (.88, [(65,54),(87,75),(91,94),(80,106),(55,110),(32,118),(29,125),
           (60,131),(85,133),(110,142),(114,151),(94,155),(69,158),(51,167)]),
    (.92, [(106,24),(120,45),(117,62),(123,70),(136,52),(145,27),(155,25),
          (164,49),(177,47),(201,21),(206,6),(224,-5),(241,7),(259,8),
          (276,-6),(284,-19),(284,-26),(290,-30),(292,-30),(305,-35)]),
    (1.03, [(38,-17),(57,-24),(75,-27),(88,-39),(96,-48),(90,-64),
            (70,-73),(55,-88),(31,-98),(24,-117),(14,-130),(-3,-119),
            (-11,-97),(-9,-70),(-9,-56),(-9,-43),(-17,-41)]),
    (.76, [(28,-34),(26,-53),(25,-79),(31,-98)]),
    (1.2, [(-27,-32),(-41,-38),(-53,-49),(-62,-60),(-67,-70),(-74,-69)]),
    (.93, [(-86,-67.5),(-90,-65),(-107,-69),(-124,-59),(-141,-53),(-149,-55),(-157,-64)]),
    (.91, [(-74,-69),(-86,-67.5)]),
    (.98, [(-27,5.2),(-41,6),(-58,4),(-67,9),(-78,23),(-86,36),(-83,51),(-79,63),
           (-67,70),(-52,64),(-36,50),(-29,34),(-10,22),(1,9)]),
    (.69, [(-149,-55),(-158,-57),(-176,-56),(-192,-62),(-213,-79),
           (-235,-85),(-260,-75),(-277,-45),(-298,-28),(-307,-9)])]


def links():
    for line in LINKS:
        points = line.split()
        yield from zip(points, points[1:])


def roads():
    for a, b in links():
        yield (1.38 if a not in DECK or b not in DECK else 1.65), [NODES[a], NODES[b]]
    yield from TRAILS
