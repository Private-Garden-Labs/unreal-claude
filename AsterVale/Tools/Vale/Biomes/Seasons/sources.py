"""The two temperate leaf families and shared MegaScans foliage functions."""

ROOT = "/Game/Vale/Biomes/Seasons"
CLIMATE = "/Game/Vale/Climate/MPC_Vale"
PLANTS = "/Game/Megascans/3D_Plants/"
HORNBEAM = PLANTS+"EuropeanHornbeam/"
TIMBER = HORNBEAM+"Geometry/SimpleWind/SM_EuropeanHornbeam_"
ELDER = PLANTS+"Elderberry/"
LEAF = HORNBEAM+"Materials/SimpleWind/MI_EuropeanHornbeam_TwoSided"
WOOD = HORNBEAM+"Materials/SimpleWind/MI_EuropeanHornbeam_01"
SHRUB = ELDER+"MI_Elderberry_01"
PRESET = "/Game/MSPresets/MS_Foliage_Material_LATEST/"
TREES = PRESET+"MasterMaterials/M_Foliage"
FUNCTIONS = PRESET+"MaterialFunctions/Foliage/"
GLOBAL = PRESET+"MaterialParameterCollection/MPC_GlobalFoliageActor"
CUSTOM = "/Game/Custom/CustomMaterials/Materials/Master_Materials/Custom_MS_Master/M_MS_Foliage_Overwrite/"
SHRUBS = CUSTOM+"M_MS_CustomFoliageNoOpacity"


def managed(path):
    return path.startswith((TIMBER, ELDER+"SM_Elderberry_"))
