#include "ValeWorld.h"

#include "Camera/PlayerCameraManager.h"
#include "GameFramework/PlayerController.h"
#include "Materials/MaterialInterface.h"
#include "ProceduralMeshComponent.h"

// A seeded sky for the fictional catchment. Keep Epic's atmosphere and
// cloud rendering. Only the tiny solid angle of each star needs shading.
void AValeWorld::NightSky(float YearDay,float Daylight)
{
    if (Daylight>.28f || State().Cloud>=.85f || !Player.IsValid() || !Player->PlayerCameraManager)
    {
        if (Stars && Stars->IsVisible()) Stars->SetVisibility(false);
        return;
    }
    if (!Stars)
    {
        auto* Material=LoadObject<UMaterialInterface>(nullptr,TEXT("/Game/Vale/Climate/M_Sidereal.M_Sidereal"));
        if (!Material) return;
        Stars=NewObject<UProceduralMeshComponent>(this);
        Stars->SetupAttachment(GetRootComponent());
        Stars->SetCollisionEnabled(ECollisionEnabled::NoCollision);
        Stars->SetCanEverAffectNavigation(false);
        Stars->SetCastShadow(false);
        Stars->SetVisibleInRayTracing(false);
        Stars->SetMaterial(0,Material);
        Stars->RegisterComponent();
        FRandomStream R(471202);
        TArray<FVector> P,N;
        TArray<FVector2D> UV;
        TArray<FLinearColor> C;
        TArray<int32> I;
        constexpr int32 Count=7450;
        P.Reserve(4*Count); N.Reserve(4*Count); UV.Reserve(4*Count);
        C.Reserve(4*Count); I.Reserve(6*Count);
        const FQuat Tilt(FVector(.84,.33,-.43).GetSafeNormal(),1.137);
        for (int32 J=0; J<Count; ++J)
        {
            // A diffuse band of dimmer stars crosses the equatorial field.
            FVector D=R.VRand();
            const bool Band=J>4400;
            if (Band) D=Tilt.RotateVector(FVector(D.X,D.Y,D.Z*.103).GetSafeNormal());
            const float Flux=FMath::Pow(R.FRand(),6.f)*(Band?.14f:1.f);
            const double Width=790000.*(.00102+.00116*Flux);
            const FVector X=FVector::CrossProduct(D,FVector::UpVector).GetSafeNormal()*Width;
            const FVector Y=FVector::CrossProduct(D,X);
            const FVector B=D*790000.;
            const FLinearColor Tint=FMath::Lerp(FLinearColor(1.f,.67f,.42f),FLinearColor(.6f,.78f,1.f),
                FMath::Sqrt(R.FRand()));
            const FLinearColor Light=Tint*((Band?.052f:.092f)+Flux*.89f);
            const int32 V=P.Num();
            P.Append({B-X-Y,B+X-Y,B+X+Y,B-X+Y});
            UV.Append({{0,0},{1,0},{1,1},{0,1}});
            for (int32 Corner=0; Corner<4; ++Corner) { C.Add(Light); N.Add(-D); }
            I.Append({V,V+1,V+2,V,V+2,V+3});
        }
        Stars->CreateMeshSection_LinearColor(0,P,I,N,UV,C,{},false,false);
        UE_LOG(LogTemp,Display,TEXT("Vale night field %d stars"),Count);
    }
    if (!Stars->IsVisible()) Stars->SetVisibility(true);
    // Rotate around a northern pole 53 degrees above the horizon. One extra
    // turn per agricultural year preserves the seasonal sky across reloads.
    const FQuat Polar(FVector::RightVector,FMath::DegreesToRadians(37.));
    const FQuat Spin(FVector::UpVector,-2.*UE_DOUBLE_PI*(State().Hour/24.+YearDay/112.));
    Stars->SetWorldLocationAndRotation(Player->PlayerCameraManager->GetCameraLocation(),Polar*Spin);
}
