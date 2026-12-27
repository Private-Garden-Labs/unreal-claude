#pragma once
#include "CoreMinimal.h"
#include "Components/StaticMeshComponent.h"
#include "Components/PointLightComponent.h"
#include "Engine/StaticMesh.h"
#include "GameFramework/Actor.h"

namespace WorkspaceMeshes
{
    inline void Section(AActor* Owner,const TCHAR* Group,const TCHAR* Material,FVector Offset=FVector::ZeroVector)
    {
        const FString Name=FString::Printf(TEXT("SM_%s_%s"),Group,Material);
        auto* Asset=LoadObject<UStaticMesh>(nullptr,*FString::Printf(TEXT("/Game/PostOffice/%s.%s"),*Name,*Name));
        if(!ensure(Asset))return;
        auto* Mesh=NewObject<UStaticMeshComponent>(Owner);
        Mesh->SetupAttachment(Owner->GetRootComponent());
        Mesh->SetRelativeLocation(Offset);
        Mesh->SetStaticMesh(Asset);
        Mesh->SetCollisionProfileName(TEXT("BlockAllDynamic"));
        Mesh->SetCullDistance(14000);
        Mesh->RegisterComponent();
    }
    inline void Light(AActor* Owner,FVector Position,float Power,float Radius,bool Shadows=false)
    {
        auto* Lamp=NewObject<UPointLightComponent>(Owner);
        Lamp->SetupAttachment(Owner->GetRootComponent());
        Lamp->SetRelativeLocation(Position);
        Lamp->SetIntensityUnits(ELightUnits::Lumens);
        Lamp->SetIntensity(Power);
        Lamp->SetAttenuationRadius(Radius);
        Lamp->SetSourceRadius(34);
        Lamp->SetLightColor(FLinearColor(1,.79f,.58f));
        Lamp->SetSpecularScale(.28f);
        Lamp->SetCastShadows(Shadows);
        Lamp->RegisterComponent();
    }
}
