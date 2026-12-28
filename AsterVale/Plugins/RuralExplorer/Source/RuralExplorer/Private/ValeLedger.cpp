#include "ValeLedger.h"

#include "ValeLedger.Hand.h"
#include "ValeLife.h"
#include "GameFramework/Actor.h"
#include "Materials/MaterialInterface.h"
#include "ProceduralMeshComponent.h"

namespace ValeLedger
{
    UProceduralMeshComponent* Mount(AActor& Owner, USceneComponent* Board)
    {
        if (!Board) return nullptr;

        // Both finishes are already on village buildings. Lime keeps the
        // chalk matte and catches filtered daylight on the same rough grain
        // as the slate. No emissive strokes, extra lights or render targets.
        auto* Finish=LoadObject<UMaterialInterface>(nullptr,TEXT("/Game/Vale/Hamlet/Finishes/M_WF_Lime.M_WF_Lime"));
        if (!Finish)
            Finish=LoadObject<UMaterialInterface>(nullptr,TEXT("/Game/PostOffice/M_PO_flat.M_PO_flat"));
        if (!Finish) return nullptr;

        auto* Surface=NewObject<UProceduralMeshComponent>(&Owner);
        Surface->SetupAttachment(Board);
        Surface->SetCollisionEnabled(ECollisionEnabled::NoCollision);
        Surface->SetCanEverAffectNavigation(false);
        Surface->SetGenerateOverlapEvents(false);
        Surface->SetCastShadow(false);
        Surface->SetVisibleInRayTracing(false);
        Surface->SetCullDistance(2600.f);
        Surface->SetMaterial(0,Finish);
        Surface->RegisterComponent();
        return Surface;
    }

    FString Account(const FValeState& S)
    {
        const TCHAR* Crossing=S.bFordClosed?TEXT("HIGH WATER  /  BRIDGE ONLY"):TEXT("FORD OPEN");
        return FString::Printf(TEXT("W E I R F O L D\n%s   -   DAY  %d\nFarm  %d     Mill  %d\nFlour  %d     Sold  %d\n%s\n%s\n%s"),
            *S.Season,S.Day,S.Grain,S.MillStock,S.Flour,S.Sold,Crossing,
            S.bFeedChoked?TEXT("Wheel race obstructed"):TEXT("Mill feed clear"),
            S.bBridgeLit?TEXT("Bridge lamps installed"):S.bBridgeFunded?TEXT("Lamps in the works"):
                S.BridgeRequested?TEXT("Lamps requested"):TEXT(""));
    }

    static FProcMeshSection PageMesh(const FValeState& S,bool bMill=false)
    {
        const auto Season=StringCast<ANSICHAR>(*S.Season);
        const Hand::Page Sheet{Season.Get(),S.Day,S.Grain,S.MillStock,S.Flour,S.Sold,
            S.bFordClosed,S.bFeedChoked,S.bBridgeLit?3:S.bBridgeFunded?2:S.BridgeRequested?1:0};
        FProcMeshSection Section;
        Section.ProcVertexBuffer.Reserve(bMill?900:5200);
        Section.ProcIndexBuffer.Reserve(bMill?1350:7800);
        auto DrawMark=[&Section,bMill](const Hand::Mark& M)
        {
            const uint32 Start=uint32(Section.ProcVertexBuffer.Num());
            const FColor Ink=FLinearColor(float(M.Colour.R),float(M.Colour.G),float(M.Colour.B),1.f).ToFColor(false);
            for (const Hand::Point P : {M.A,M.B,M.C,M.D})
            {
                auto& V=Section.ProcVertexBuffer.AddDefaulted_GetRef();
                // Looking inward at the +X face, right is -Y and down is -Z.
                V.Position=FVector(M.Depth-(bMill?5.76:0.),-P.X,(bMill?0.:139.)-P.Y);
                V.Normal=FVector::ForwardVector;
                V.Tangent=FProcMeshTangent(0.f,-1.f,0.f);
                V.UV0=FVector2D(P.X/38.,P.Y/38.);
                V.Color=Ink;
                Section.SectionLocalBox+=V.Position;
            }
            // Reverse mathematical winding once at the Unreal mesh boundary.
            Section.ProcIndexBuffer.Append({Start,Start+2,Start+1,Start,Start+3,Start+2});
        };
        if (bMill) Hand::DrawMill(S.MillStock,S.Flour,DrawMark);
        else Hand::Draw(Sheet,DrawMark);
        return Section;
    }

    void Write(UProceduralMeshComponent& Surface, const FValeState& S)
    {
        Surface.SetProcMeshSection(0,PageMesh(S));
    }

    void WriteMill(UProceduralMeshComponent& Surface,const FValeState& S)
    {
        Surface.SetProcMeshSection(0,PageMesh(S,true));
    }

#if !UE_BUILD_SHIPPING
    static bool MatchesGeometry(UProceduralMeshComponent* Surface,const FValeState& S,bool bMill)
    {
        // Market observations check the actual registered section. Recreating
        // the expected vertices here must never refresh a stale in-world sign.
        if (!Surface || !Surface->IsRegistered() || !Surface->ShouldRender() ||
            !Surface->GetMaterial(0) || Surface->GetCollisionEnabled()!=ECollisionEnabled::NoCollision) return false;
        const auto* Actual=Surface->GetProcMeshSection(0);
        if (!Actual || !Actual->bSectionVisible || Actual->bEnableCollision) return false;
        const auto Expected=PageMesh(S,bMill);
        if (Actual->ProcIndexBuffer!=Expected.ProcIndexBuffer ||
            Actual->ProcVertexBuffer.Num()!=Expected.ProcVertexBuffer.Num()) return false;
        for (int32 I=0; I<Actual->ProcVertexBuffer.Num(); ++I)
        {
            const auto& A=Actual->ProcVertexBuffer[I];
            const auto& B=Expected.ProcVertexBuffer[I];
            if (A.Color!=B.Color || !A.Position.Equals(B.Position,.001) ||
                !A.Normal.Equals(FVector::ForwardVector)) return false;
        }
        return true;
    }

    bool Matches(UProceduralMeshComponent* Surface, const FValeState& S, const FString& LastAccount)
    {
        return LastAccount==Account(S) && MatchesGeometry(Surface,S,false);
    }

    bool MillMatches(UProceduralMeshComponent* Surface,const FValeState& S)
    {
        return MatchesGeometry(Surface,S,true);
    }
#endif
}
