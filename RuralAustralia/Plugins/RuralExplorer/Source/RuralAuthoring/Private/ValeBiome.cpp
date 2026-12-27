#include "ValeBiome.h"

#include "AssetCompilingManager.h"
#include "Engine/World.h"
#include "PCGComponent.h"
#include "Subsystems/PCGSubsystem.h"
#include "WorldPartition/WorldPartitionHelpers.h"

bool UValeBiome::GenerateAndWait(const TArray<UPCGComponent*>& Components, float TimeoutSeconds)
{
    // Ticking an already running editor or a PIE world recursively is unsafe.
    if (!IsRunningCommandlet() || !IsInGameThread() || Components.IsEmpty() ||
        !IsValid(Components[0]) || !FMath::IsFinite(TimeoutSeconds) || TimeoutSeconds <= 0)
    {
        return false;
    }

    UWorld* World = Components[0]->GetWorld();
    UPCGSubsystem* Subsystem = World ? UPCGSubsystem::GetInstance(World) : nullptr;
    if (!Subsystem || World->IsGameWorld())
    {
        return false;
    }

    TSet<UPCGComponent*> Requested;
    for (UPCGComponent* Component : Components)
    {
        if (!IsValid(Component) || Component->GetWorld() != World || !Component->IsRegistered() ||
            !Component->bActivated || !Component->GetGraph() || Requested.Contains(Component))
        {
            return false;
        }
        Requested.Add(Component);
    }

    // Follow the engine PCG world partition builder's ordering. Newly placed actors and
    // async mesh compilation can change bounds and queue a refresh on the next tick.
    // Cold water and vegetation shaders can take minutes on the first editor launch.
    // They finish before PCG is scheduled, so exclude them from the graph timeout.
    FAssetCompilingManager::Get().FinishAllCompilation();
    FAssetCompilingManager::Get().ProcessAsyncTasks();

    const double Deadline = FPlatformTime::Seconds() + TimeoutSeconds;
    auto FlushGraphs = [World, Subsystem, Deadline]()
    {
        do
        {
            FWorldPartitionHelpers::FakeEngineTick(World);
            if (FPlatformTime::Seconds() > Deadline)
            {
                UE_LOG(LogTemp, Error, TEXT("Vale biome generation exceeded the commandlet timeout"));
                return false;
            }
        }
        while (Subsystem->IsAnyGraphCurrentlyExecuting());
        return true;
    };

    if (!FlushGraphs())
    {
        return false;
    }

    bool bScheduled = true;
    for (UPCGComponent* Component : Components)
    {
        if (!IsValid(Component) || Component->GenerateLocalGetTaskId(true) == InvalidPCGTaskId)
        {
            UE_LOG(LogTemp, Error, TEXT("Failed to schedule PCG component %s"), *GetNameSafe(Component));
            bScheduled = false;
        }
    }

    if (!FlushGraphs())
    {
        for (UPCGComponent* Component : Components)
        {
            if (IsValid(Component) && Component->IsGenerating())
            {
                Component->CancelGeneration();
            }
        }
        return false;
    }

    for (UPCGComponent* Component : Components)
    {
        if (!IsValid(Component) || !Component->bGenerated || Component->IsGenerating() || Component->IsCleaningUp())
        {
            return false;
        }
    }
    return bScheduled;
}
