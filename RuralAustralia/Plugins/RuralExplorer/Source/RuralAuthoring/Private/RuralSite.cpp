#include "RuralSite.h"
#include "EngineUtils.h"
#include "InstancedFoliageActor.h"
#include "FoliageType.h"
#include "Modules/ModuleManager.h"

IMPLEMENT_MODULE(FDefaultModuleImpl, RuralAuthoring)

int32 URuralSite::ClearGround(UWorld* World,const TArray<FVector>& Disks)
{
    if (!World || World->IsGameWorld() || Disks.IsEmpty()) return 0;
    int32 Count=0;
    for (TActorIterator<AInstancedFoliageActor> It(World); It; ++It)
    {
        It->Modify();
        It->ForEachFoliageInfo([&](UFoliageType* Type, FFoliageInfo& Info)
        {
            const FString Name=Type->GetName();
            const double Pad=Name.Contains(TEXT("_Tree_")) ? 325 : Name.Contains(TEXT("_Log_")) ? 195 : 0;
            TArray<int32> Remove;
            for (int32 I=0; I<Info.Instances.Num(); ++I)
            {
                const auto& P = Info.Instances[I].Location;
                for (const FVector& D : Disks)
                    if (FVector::DistSquared2D(P,D) < FMath::Square(D.Z+Pad))
                    {
                        Remove.Add(I);
                        break;
                    }
            }
            if (!Remove.IsEmpty())
            {
                Count+=Remove.Num();
                Info.RemoveInstances(Remove,true);
            }
            return true;
        });
    }
    return Count;
}

void URuralSite::RefreshFence(AActor* Fence)
{
    if (IsValid(Fence) && !Fence->GetWorld()->IsGameWorld()) Fence->RerunConstructionScripts();
}
