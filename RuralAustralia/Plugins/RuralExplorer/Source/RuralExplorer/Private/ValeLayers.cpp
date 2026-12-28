#include "ValeLayers.h"

#if !UE_BUILD_SHIPPING
#include "Components/InstancedStaticMeshComponent.h"
#include "EngineUtils.h"
#include "Misc/CommandLine.h"
#include "SceneTypes.h"

namespace
{
enum ELayer
{
    Control=0,Horizon,Sward,Evergreen,Canopy,Lower,Chutes,Stones,Forbs,
    ShadowUnderstorey,ShadowConifer,ShortConifers,ShortSward,
    CanopyShadows,CanopyRigid,Wind35,Wind18,Wind02,CanopyGI,Range150,Range300,Range500,
    NearRigid,Near300
};
const TCHAR* ValeLayerNames[]={TEXT("All"),TEXT("Horizon"),TEXT("GrassVerge"),TEXT("Spruce"),
    TEXT("Broadleaf"),TEXT("Understorey"),TEXT("Chutes"),TEXT("Stones"),TEXT("Forbs"),
    TEXT("LowShadows"),TEXT("SpruceShadows"),TEXT("SpruceRange"),TEXT("GrassRange"),
    TEXT("CanopyShadows"),TEXT("CanopyRigid"),TEXT("Wind35"),TEXT("Wind18"),TEXT("Wind02"),
    TEXT("CanopyGI"),TEXT("Range150"),TEXT("Range300"),TEXT("Range500"),TEXT("NearRigid"),TEXT("Near300")};
static_assert(UE_ARRAY_COUNT(ValeLayerNames)==Near300+1);
// Measure each effect in forward and reverse order, bracketed by references.
constexpr ELayer Sequence[]={Control,Horizon,Sward,Evergreen,Canopy,Lower,Chutes,Control,
    Stones,Forbs,ShadowUnderstorey,ShadowConifer,ShortConifers,ShortSward,Control,
    ShortSward,ShortConifers,ShadowConifer,ShadowUnderstorey,Forbs,Stones,Control,
    Chutes,Lower,Canopy,Evergreen,Sward,Horizon,Control};
constexpr ELayer Boughs[]={Control,Canopy,CanopyShadows,CanopyRigid,Wind35,Wind18,Wind02,Control,
    CanopyGI,Range150,Range300,Range500,NearRigid,Near300,Control,
    Near300,NearRigid,Range500,Range300,Range150,CanopyGI,Control,
    Wind02,Wind18,Wind35,CanopyRigid,CanopyShadows,Canopy,Control};
static_assert(UE_ARRAY_COUNT(Boughs)==UE_ARRAY_COUNT(Sequence));

int32 KindOf(UInstancedStaticMeshComponent* C,bool bHorizon)
{
    if (bHorizon) return Horizon;
    const auto Has=[&](const TCHAR* Key){ return C->ComponentHasTag(FName(Key)); };
    if (Has(TEXT("Vale_grass")) || Has(TEXT("Vale_verge"))) return Sward;
    if (Has(TEXT("Vale_conifer"))) return Evergreen;
    if (Has(TEXT("Vale_canopy"))) return Canopy;
    if (Has(TEXT("Vale_sapling")) || Has(TEXT("Vale_shrub")) || Has(TEXT("Vale_fern"))) return Lower;
    if (Has(TEXT("Vale_thicket")) || Has(TEXT("Vale_scrub")) || Has(TEXT("Vale_moss")) ||
        Has(TEXT("Vale_heath")) || Has(TEXT("Vale_bracken"))) return Chutes;
    if (Has(TEXT("Vale_scree")) || Has(TEXT("Vale_rock"))) return Stones;
    if (Has(TEXT("Vale_flower")) || Has(TEXT("Vale_crop")) || Has(TEXT("Vale_reed"))) return Forbs;
    return INDEX_NONE;
}
}

bool FValeLayerComparison::Begin(UWorld* World)
{
    bBoughs=FParse::Param(FCommandLine::Get(),TEXT("MeasureBoughs"));
    Rows.Reset();
    for (TActorIterator<AActor> It(World); It; ++It)
    {
        const bool bHorizon=It->ActorHasTag(TEXT("Vale.Generated.Horizon"));
        if (!bHorizon && !It->Tags.ContainsByPredicate([](FName T)
            { return T.ToString().StartsWith(TEXT("ValeBiome.Aster.")); })) continue;
        TInlineComponentArray<UInstancedStaticMeshComponent*> Batch(*It);
        for (auto* C:Batch)
        {
            if (!C || !C->IsVisible()) continue;
            const int32 Kind=KindOf(C,bHorizon);
            if (Kind==INDEX_NONE || (bBoughs && Kind!=Canopy)) continue;
            Rows.Add({C,Kind,bool(C->CastShadow),C->InstanceStartCullDistance,C->InstanceEndCullDistance,
                C->GetWorldPositionOffsetDisableDistance(),uint8(C->ShadowCacheInvalidationBehavior),
                bool(C->bAffectDistanceFieldLighting)});
        }
    }
    return Rows.Num()>0;
}

void FValeLayerComparison::Select(int32 Step)
{
    Finish();
    const ELayer Target=bBoughs?Boughs[Step]:Sequence[Step];
    int32 Groups=0,Instances=0;
    for (const auto& Row:Rows)
    {
        auto* C=Row.Mesh.Get();
        if (!C) continue;
        if (Target==Row.Kind) C->SetVisibility(false);
        else if (bBoughs && Target!=Control)
        {
            if (Target==CanopyShadows) C->SetCastShadow(false);
            if (Target==CanopyGI) C->SetAffectDistanceFieldLighting(false);
            if (Target==CanopyRigid || Target==NearRigid)
            {
                C->ShadowCacheInvalidationBehavior=EShadowCacheInvalidationBehavior::Rigid;
                C->MarkRenderStateDirty();
            }
            if (Target==Wind35 || Target==Wind18 || Target==Wind02 || Target==NearRigid || Target==Near300)
                C->SetWorldPositionOffsetDisableDistance(Target==Wind35 ? 3500 : Target==Wind02 ? 200 : 1800);
            if (Target==Range150 || Target==Range300 || Target==Range500 || Target==Near300)
            {
                const int32 Distance=Target==Range150 ? 15000 : Target==Range500 ? 50000 : 30000;
                if (!Row.End || Distance<Row.End) C->SetCullDistances(84*Distance/100,Distance);
            }
        }
        else if (Target==ShadowUnderstorey && (Row.Kind==Lower || Row.Kind==Chutes) && Row.bShadow)
            C->SetCastShadow(false);
        else if (Target==ShadowConifer && Row.Kind==Evergreen && Row.bShadow)
            C->SetCastShadow(false);
        else if (Target==ShortConifers && Row.Kind==Evergreen && Row.End>53000)
            C->SetCullDistances(45500,53000);
        else if (Target==ShortSward && Row.Kind==Sward && Row.End>4200)
            C->SetCullDistances(3550,4200);
        else continue;
        ++Groups;
        Instances+=C->GetInstanceCount();
    }
    UE_LOG(LogTemp,Display,TEXT("VALE_LAYER step %d variant %s groups %d count %d"),
        Step+1,Label(Step),Groups,Instances);
}

int32 FValeLayerComparison::Size() const { return UE_ARRAY_COUNT(Sequence); }
const TCHAR* FValeLayerComparison::Label(int32 Step) const { return ValeLayerNames[bBoughs?Boughs[Step]:Sequence[Step]]; }

void FValeLayerComparison::Finish()
{
    for (const auto& Row:Rows)
    {
        auto* C=Row.Mesh.Get();
        if (!C) continue;
        if (!C->IsVisible()) C->SetVisibility(true);
        if (C->CastShadow!=Row.bShadow) C->SetCastShadow(Row.bShadow);
        if (C->bAffectDistanceFieldLighting!=Row.bDistanceLighting)
            C->SetAffectDistanceFieldLighting(Row.bDistanceLighting);
        if (uint8(C->ShadowCacheInvalidationBehavior)!=Row.Invalidation)
        {
            C->ShadowCacheInvalidationBehavior=EShadowCacheInvalidationBehavior(Row.Invalidation);
            C->MarkRenderStateDirty();
        }
        if (C->GetWorldPositionOffsetDisableDistance()!=Row.Wind)
            C->SetWorldPositionOffsetDisableDistance(Row.Wind);
        if (C->InstanceEndCullDistance!=Row.End || C->InstanceStartCullDistance!=Row.Start)
            C->SetCullDistances(Row.Start,Row.End);
    }
}
#endif
