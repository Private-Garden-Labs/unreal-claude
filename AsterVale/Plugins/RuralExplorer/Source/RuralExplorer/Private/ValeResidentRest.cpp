#include "ValeResidentMesh.h"

#include "Components/StaticMeshComponent.h"
#include "Engine/SkeletalMesh.h"
#include "Engine/StaticMesh.h"
#include "Materials/MaterialInterface.h"
#include "Math/RotationMatrix.h"

namespace ValeBedding
{
// Resolve the original material names. The resident may be wearing a
// private dynamic instance, and the number of sections differs by LOD.
static bool BeneathWool(const FString& Original,int32 Who)
{
    if (Who==1)
    {
        // The spectacles and the shirt are one section on this retarget.
        return Original.EndsWith(TEXT("_LowerBody")) || Original.EndsWith(TEXT("_Arms")) ||
               Original.EndsWith(TEXT("_Coat")) || Original.EndsWith(TEXT("_Head_Shirt")) ||
               Original.EndsWith(TEXT("_Pistol"));
    }
    return Original.StartsWith(TEXT("MI_Echo_")) || Original==TEXT("M_Cloth_Scarf") ||
           Original==TEXT("M_Cloth_Skirt");
}
}

void UValeResidentMesh::DrawBlanket(bool bCover)
{
    if (bCover==bTucked) return;
    if (!bCover)
    {
        // Never restore a section which was hidden before bedtime.
        for (const FIntPoint& Piece:Covered)
            ShowMaterialSection(Piece.X,INDEX_NONE,true,Piece.Y);
        Covered.Reset();
        if (Throw.IsValid()) Throw->SetVisibility(false);
        bTucked=false;
        return;
    }
    const auto* Mesh=GetSkeletalMeshAsset();
    if (!Throw.IsValid() || !Mesh || !Throw->GetStaticMesh()) return;
    Throw->SetVisibility(true);
    const auto& Materials=Mesh->GetMaterials();
    const int32 Count=Mesh->GetLODNum();
    for (int32 I=0; I<Materials.Num(); ++I)
    {
        const auto* Surface=Materials[I].MaterialInterface.Get();
        if (!Surface || !ValeBedding::BeneathWool(Surface->GetName(),Who)) continue;
        for (int32 Level=0; Level<Count; ++Level)
        {
            if (!IsMaterialSectionShown(I,Level)) continue;
            // We already have the final material slot. Passing INDEX_NONE
            // avoids remapping it a second time through the LOD section map.
            ShowMaterialSection(I,INDEX_NONE,false,Level);
            Covered.Emplace(I,Level);
        }
    }
    bTucked=true;
}

void UValeResidentMesh::CloseLids(TArray<FTransform>& Space)
{
    // Tom has no blink shape. Both pairs of lid joints lie on the orbital
    // surface, about 12 mm from the eye pivot. Rotate on that surface so
    // upper and lower margins meet, keeping the resting eye radius.
    LidGap=0.;
    const double Weight=FMath::SmoothStep(.08,1.,double(SleepWeight));
    for (int32 Side=0; Side<2; ++Side)
    {
        const int32 Eye=EyeCentre[Side].Joint;
        const FPart& Top=UpperLid[Side];
        const FPart& Bottom=LowerLid[Side];
        if (Eye<0 || Top.Joint<0 || Bottom.Joint<0) { LidGap=1.; continue; }
        const FVector Centre=Space[Eye].GetTranslation();
        const FVector High=Space[Top.Joint].GetTranslation()-Centre;
        const FVector Low=Space[Bottom.Joint].GetTranslation()-Centre;
        if (High.SizeSquared()<.1 || Low.SizeSquared()<.1) { LidGap=1.; continue; }
        const FVector Seal=FMath::Lerp(High,Low,.77).GetSafeNormal();
        if (Seal.IsNearlyZero()) { LidGap=1.; continue; }
        auto Swing=[&](const FPart& Lid,const FVector& From)
        {
            const FQuat Angle=FQuat::Slerp(FQuat::Identity,
                FQuat::FindBetweenNormals(From.GetSafeNormal(),Seal),Weight);
            Rotate(Space,Lid,Angle);
            const FVector Offset=Angle.RotateVector(From)-From;
            for (int32 J:Lid.Branch) Space[J].AddToTranslation(Offset);
        };
        Swing(Top,High);
        Swing(Bottom,Low);
        LidGap=FMath::Max(LidGap,FVector::Dist(Space[Top.Joint].GetTranslation(),
                                               Space[Bottom.Joint].GetTranslation()));
    }
}

void UValeResidentMesh::Night(float Dt,bool bRest)
{
    const float Previous=SleepWeight;
    const float Goal=bRest && bHasRoom && Throw.IsValid()?1.f:0.f;
    SleepWeight=bFirst?Goal:FMath::FInterpConstantTo(Previous,Goal,Dt,.75f);
    if (SleepWeight<=0.f && Previous<=0.f) return;
    if (Hat.IsValid()) Hat->SetVisibility(SleepWeight<.26f);
    DrawBlanket(SleepWeight>.91f);
    if (Who!=1 && (bFirst || SleepWeight!=Previous))
    {
        SetMorphTarget(TEXT("eyeBlinkLeft"),SleepWeight);
        SetMorphTarget(TEXT("eyeBlinkRight"),SleepWeight);
        if (SleepWeight>.25f)
        {
            SetMorphTarget(TEXT("mouthSmileLeft"),0.f);
            SetMorphTarget(TEXT("mouthSmileRight"),0.f);
            SetMorphTarget(TEXT("jawOpen"),0.f);
            SetMorphTarget(TEXT("mouthFunnel"),0.f);
        }
    }
    if (SleepWeight<=0.f) return;
    const double S=FMath::SmoothStep(0.,1.,double(SleepWeight));
    // The local mattress X axis points to the pillow. The backbone stays
    // parallel to the bed. The head turns independently at the neck.
    const FVector Length=Bed.GetUnitAxis(EAxis::X);
    const FQuat Facing=FRotationMatrix::MakeFromYZ(FVector::ZAxisVector,Length).ToQuat();
    const double Height=(Who==1?168.:152.)*GetComponentScale().Z;
    const FVector Feet=Bed.GetLocation()+(65.5-Height)*Length+FVector(0,0,Who==1?9.8:12.9);
    const FTransform& MeshSpace=GetComponentTransform();
    const FVector Move=MeshSpace.InverseTransformPosition(Feet)*S;
    const FQuat TurnIn=FQuat::Slerp(FQuat::Identity,MeshSpace.GetRotation().Inverse()*Facing,S);
    Pose.Body=FTransform(TurnIn,Move);
    Pose.HeadYaw=S*(Who==0?-32.:Who==1?-37.:27.);
    Pose.HeadPitch=S*(-4.8+.84*FMath::Sin(Clock*1.41));
    Pose.Lean=-S*.54*FMath::Sin(Clock*1.41);
    // Keep an ordinary coherent pose under the blanket during the transition.
    for (int32 Side=0; Side<2; ++Side)
        SetGrip(Side,FVector(Side==0?24.:-21.,5.,Who==1?94.:84.),.1,S,
                FVector(0,.12,-1),FVector(0,1,.12));
}

#if !UE_BUILD_SHIPPING
bool UValeResidentMesh::CheckBlanket()
{
    if (!bTucked || Covered.IsEmpty() || !Throw.IsValid() || !Throw->IsVisible()) return false;
    const auto* Mesh=GetSkeletalMeshAsset();
    if (!Mesh || !Throw->GetStaticMesh()) return false;
    const auto& Materials=Mesh->GetMaterials();
    int32 Hidden=0;
    for (int32 I=0; I<Materials.Num(); ++I)
    {
        const auto* Surface=Materials[I].MaterialInterface.Get();
        if (!Surface || !ValeBedding::BeneathWool(Surface->GetName(),Who)) continue;
        for (int32 Level=0; Level<Mesh->GetLODNum(); ++Level)
        {
            if (IsMaterialSectionShown(I,Level)) return false;
            ++Hidden;
        }
    }
    const bool bLids=Who==1?LidGap<.13:
        GetMorphTarget(TEXT("eyeBlinkLeft"))>.975f && GetMorphTarget(TEXT("eyeBlinkRight"))>.975f;
    UE_LOG(LogTemp,Display,TEXT("VALE_COVER resident %d %s slots %d lids %d gap %.3f cm"),
        Who,*Throw->GetStaticMesh()->GetName(),Hidden,bLids,LidGap);
    return Hidden>=4 && bLids;
}
#endif
