#include "ValeWorld.h"
#include "TownSound.h"
#include "WaterField.h"
#include "Components/SkeletalMeshComponent.h"
#include "Components/StaticMeshComponent.h"
#include "Engine/StaticMesh.h"
#include "Engine/Texture2D.h"
#include "GameFramework/Character.h"
#include "GameFramework/CharacterMovementComponent.h"
#include "GameFramework/PlayerController.h"
#include "ImageCore.h"

namespace
{
using EGround=TownSound::ECue;

EGround Footing(const FHitResult& Underfoot,const FLinearColor& Layer,float Wetness)
{
    if (const auto* C=Cast<UStaticMeshComponent>(Underfoot.GetComponent()))
    {
        const FString Name=GetNameSafe(C->GetStaticMesh());
        if (Name.Contains(TEXT("Crossing_Bell")) || Name.Contains(TEXT("Crossing_Ford")) ||
            Name.Contains(TEXT("Stone")) || Name.Contains(TEXT("Rock")) || Name.Contains(TEXT("Cliff")) ||
            Name.StartsWith(TEXT("SM_Cleft_")))
            return EGround::Stone;
        if (Name.StartsWith(TEXT("SM_WF_")) || Name.Contains(TEXT("Timber"))) return EGround::Timber;
    }
    if (Layer.A>.35f || (Wetness>.48 && Layer.R>.36f)) return EGround::Mud;
    if (Layer.B>.42f) return EGround::Stone;
    if (Layer.R>.44f) return EGround::Loam;
    return Layer.G>.45f?EGround::Leaves:EGround::Grass;
}
}

void AValeWorld::Footsteps(float Dt,bool bOnFoot)
{
    auto* Person=Player.IsValid()?Cast<ACharacter>(Player->GetPawn()):nullptr;
    auto* Movement=Person?Person->GetCharacterMovement():nullptr;
    const auto Velocity=Person?Person->GetVelocity():FVector::ZeroVector;
    const float Speed=Velocity.Size2D();
    if (!bOnFoot || !Movement || !Movement->IsMovingOnGround() || Speed<48.f || Dt<=0 || !StepSurvey)
    {
        Stance=0;
        Interval=0;
        LastSpread=LastFootSpeed=0.;
        return;
    }
    Interval+=Dt;
    const USkeletalMeshComponent* Model=Person->GetMesh();
    static const FName Feet[]={TEXT("foot_l"),TEXT("foot_r")};
    const auto A=Model->GetSocketLocation(Feet[0]);
    const auto B=Model->GetSocketLocation(Feet[1]);
    // The leading ankle slows as weight transfers. This tracks the driving
    // motion matching pose even when a retargeted body is hidden in first person.
    const double Spread=(A-B).Dot(Velocity.GetSafeNormal2D());
    const double Change=Spread-LastSpread;
    const int32 Index=Spread>0?1:-1;
    const bool Reversed=Index*Change<=0 && Index*LastFootSpeed>0 && FMath::Abs(Spread)>15.;
    LastFootSpeed=Change;
    LastSpread=Spread;
    const float Beat=FMath::GetMappedRangeValueClamped(FVector2f(100.f,700.f),FVector2f(.49f,.238f),Speed);
    if (Interval<Beat*.57f || (!(Reversed && Index!=Stance) && Interval<Beat*1.28f)) return;
    Stance=Index;
    Interval=0;
    const auto& Floor=Movement->CurrentFloor.HitResult;
    const FVector P=Floor.ImpactPoint;
    if (!Floor.IsValidBlockingHit()) return;
    const auto Image=StepSurvey->GetCPUCopy();
    if (!Image || Image->SizeX<=0 || Image->SizeY<=0) return;
    const int32 X=FMath::Clamp(FMath::RoundToInt(P.X*.01)+Image->SizeX/2,0,Image->SizeX-1);
    const int32 Y=FMath::Clamp(FMath::RoundToInt(P.Y*.01)+Image->SizeY/2,0,Image->SizeY-1);
    const FLinearColor Layer=Image->GetOnePixelLinear(X,Y);
    const EGround Type=Footing(Floor,Layer,State().Wetness);
    // The moving water subsystem already supplies detailed splashes.
    if (Type==EGround::Mud)
    {
        const auto WaterHere=ValeWater::At(GetWorld(),P);
        if (WaterHere.Wet && WaterHere.Surface>P.Z+2.) return;
    }
    const float Gain=(Person->bIsCrouched?.22f:.46f)*FMath::Clamp(Speed/230.f,.51f,1.3f);
    TownSound::Play(this,P,Type,Gain,FaultReturn,.8f*ChamberMix);
#if !UE_BUILD_SHIPPING
    static const bool Audit=FParse::Param(FCommandLine::Get(),TEXT("ValeFootfalls"));
    if (Audit)
    {
        const TCHAR* Names[]={TEXT("grass"),TEXT("stone"),TEXT("loam"),TEXT("wood"),TEXT("mud"),TEXT("leaves")};
        UE_LOG(LogTemp,Display,TEXT("VALE_STEP %s %s speed %.0f at %s"),
            Names[int32(Type)-int32(EGround::Grass)],Reversed?TEXT("plant"):TEXT("cadence"),Speed,*P.ToCompactString());
    }
#endif
}
