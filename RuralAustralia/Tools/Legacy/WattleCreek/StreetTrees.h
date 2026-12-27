#pragma once

#include "CoreMinimal.h"
#include "Components/StaticMeshComponent.h"
#include "Engine/StaticMesh.h"
#include "GameFramework/Actor.h"

// Use the bushland's own wind-animated eucalypts. The raised sandstone beds
// in Tools/PostOffice/high_street.py provide collision around the trunks.
namespace StreetTrees
{
    inline void Plant(AActor* Owner, bool Civic)
    {
        UStaticMesh* Gum = LoadObject<UStaticMesh>(nullptr,
            TEXT("/Game/RuralAustralia/StaticMeshes/Vegetation/Tree_M_03/SM_Tree_M_03.SM_Tree_M_03"));
        UStaticMesh* Grass = LoadObject<UStaticMesh>(nullptr,
            TEXT("/Game/RuralAustralia/StaticMeshes/Vegetation/GrassTree_01/SM_GrassTree_03.SM_GrassTree_03"));
        auto Place = [Owner](UStaticMesh* Asset, double X, double Y, double Z, float Yaw, double Scale)
        {
            if (!Asset) return;
            auto* Component = NewObject<UStaticMeshComponent>(Owner);
            Component->SetupAttachment(Owner->GetRootComponent());
            Component->SetStaticMesh(Asset);
            Component->SetRelativeLocationAndRotation(FVector(-Y,-X,Z), FRotator(0,Yaw,0));
            Component->SetRelativeScale3D(FVector(Scale));
            Component->SetCollisionEnabled(ECollisionEnabled::NoCollision);
            Component->SetCullDistance(14000);
            Component->RegisterComponent();
        };
        auto Bed = [&](double X, double Y, float Angle, double Size)
        {
            Place(Gum, X, Y, 37, Angle, Size);
            for (int32 I=0; I<3; ++I)
            {
                const double T = FMath::DegreesToRadians(Angle + I*120.f);
                Place(Grass, X+35*FMath::Cos(T), Y+35*FMath::Sin(T), 37, I*91.f, .18+.023*I);
            }
        };
        if (Civic)
        {
            Place(Gum, 0, 0, 53, -32, .83);
            for (int32 I=0; I<8; ++I)
                Place(Grass, 84*FMath::Cos(I*PI/4), 84*FMath::Sin(I*PI/4), 52, I*79.f, .25);
        }
        for (int32 Side : {-1,1})
        {
            Bed(627*Side, -1614, Side*67.f, Civic ? .42 : .34);
            Bed(627*Side, 940, Side*113.f, Civic ? .39 : .31);
            if (!Civic) Bed(627*Side, -355, Side*149.f, .35);
            // Framing trees grow in the bare verge outside each arrival.
            Place(Gum, Side*1710, -2352, -8, Side*73.f, .82+.08*Side);
        }
    }
}
