#include "ValeEditorTasks.h"
#include "AssetCompilingManager.h"
#include "Components/InstancedStaticMeshComponent.h"
#include "Engine/StaticMesh.h"
#include "GameFramework/Actor.h"
#include "Engine/World.h"
#include "WorldPartition/WorldPartitionHelpers.h"

bool UValeEditorTasks::Advance(UWorld* World, bool FinishCompilation)
{
    if (!IsRunningCommandlet() || !IsInGameThread() || !IsValid(World) || World->IsGameWorld())
        return false;
    if (FinishCompilation) FAssetCompilingManager::Get().FinishAllCompilation();
    FAssetCompilingManager::Get().ProcessAsyncTasks();
    FWorldPartitionHelpers::FakeEngineTick(World);
    return true;
}

UInstancedStaticMeshComponent* UValeEditorTasks::MakeGroup(UWorld* World, UStaticMesh* Mesh,
    const TArray<FTransform>& Poses, int32 VisibleCM, bool Solid)
{
    if (!IsInGameThread() || !IsValid(World) || World->IsGameWorld() ||
        !IsValid(Mesh) || Poses.IsEmpty() || VisibleCM<0)
        return nullptr;
    for (const FTransform& Pose : Poses)
        if (!Pose.IsValid() || Pose.GetScale3D().GetMin()<=0.) return nullptr;
    AActor* Owner=World->SpawnActor<AActor>();
    if (!Owner) return nullptr;
    Owner->SetFlags(RF_Transactional);
    auto* Group=NewObject<UInstancedStaticMeshComponent>(Owner,NAME_None,RF_Transactional);
    Owner->SetRootComponent(Group);
    Owner->AddInstanceComponent(Group);
    Group->SetMobility(EComponentMobility::Static);
    Group->SetStaticMesh(Mesh);
    Group->SetCollisionProfileName(Solid?TEXT("BlockAll"):TEXT("NoCollision"));
    Group->SetCanEverAffectNavigation(Solid);
    Group->SetCullDistances(VisibleCM*9/10,VisibleCM);
    Group->AddInstances(Poses,false,true,false);
    Group->RegisterComponent();
    Owner->MarkPackageDirty();
    return Group;
}
