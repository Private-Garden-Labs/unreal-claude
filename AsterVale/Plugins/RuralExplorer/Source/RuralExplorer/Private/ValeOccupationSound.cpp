#include "ValeOccupationSound.h"

#include "Components/AudioComponent.h"
#include "Engine/World.h"
#include "GameFramework/Pawn.h"
#include "GameFramework/PlayerController.h"
#include "Sound/SoundWaveProcedural.h"
#include "TimerManager.h"

namespace ValeOccupationSound
{
constexpr int32 Rate=24000;

// The staff rings briefly, grain rolls across a membrane, a tied sheaf
// crackles, and the sack hits the wooden skid before the filling settles.
static TArray<int16> ContactSamples(int32 Kind,int32 Variant)
{
    FRandomStream Random(33801+91*Kind+Variant);
    TArray<float> Wave;
    Wave.SetNumZeroed(Kind==2?5664:Kind==3?12480:10800);
    auto Knock=[&](double Start,double Pitch,double Fall,double Gain)
    {
        const int32 At=FMath::RoundToInt(Start*Rate);
        for (int32 I=At;I<Wave.Num();++I)
        {
            const double T=double(I-At)/Rate;
            Wave[I]+=float(FMath::Sin(2.*UE_DOUBLE_PI*Pitch*T)*Gain*FMath::Exp(-T/Fall));
        }
    };
    float Slow=0.f,Fast=0.f,Air=0.f;
    for (int32 I=0;I<Wave.Num();++I)
    {
        const float T=float(I)/Rate;
        const float Raw=Random.FRandRange(-1.f,1.f);
        Slow+=.067f*(Raw-Slow);
        Fast+=.43f*(Raw-Fast);
        Air+=.74f*(Raw-Air);
        const float Hiss=.34f*(Air-Fast)+.66f*(Fast-Slow);
        const float A=FMath::Min(1.f,T*380.f);
        const float Swirl=FMath::Square(FMath::Sin(7.06f*T));
        if (Kind==0) Wave[I]=Hiss*A*.68f*Swirl*(.68f+.31f*FMath::Sin(65.f*T));
        if (Kind==1) Wave[I]=(.14f*Hiss+.86f*Slow)*.82f*Swirl;
        if (Kind==2) Wave[I]=A*(.44f*Slow+.32f*Hiss)*FMath::Exp(-54.f*T);
        if (Kind==3) Wave[I]=A*(1.71f*Slow+.34f*Hiss)*FMath::Exp(-10.7f*T);
    }
    if (Kind==2)
    {
        Knock(.002,394.+11.*Variant,.025,.32);
        Knock(.004,1147.,.042,.17);
        Knock(.005,2615.,.019,.089);
        Knock(.052,320.,.029,.11);
    }
    else if (Kind==3)
    {
        Knock(.003,91.,.048,.48);
        Knock(.012,147.,.089,.265);
        Knock(.015,281.,.018,.12);
        Knock(.09,142.,.054,.165);
    }
    else
    {
        for (int32 I=0;I<(Kind==1?92:19);++I)
        {
            const double Start=Random.FRandRange(.04f,.374f);
            const double Pitch=Kind==1?Random.FRandRange(510.f,1720.f):Random.FRandRange(1090.f,3600.f);
            Knock(Start,Pitch,Kind==1?.0054:.0033,Random.FRandRange(.036f,.107f));
        }
        if (Kind==1) Knock(.029,247.,.04,.082);
    }
    TArray<int16> Result;
    Result.Reserve(Wave.Num());
    for (int32 I=0;I<Wave.Num();++I)
        Result.Add(int16(FMath::Clamp(Wave[I],-.97f,.97f)*32767.f*FMath::Min(1.f,(Wave.Num()-I)/456.f)));
    return Result;
}

void Play(USceneComponent* Body,int32 Action,const FVector& Contact)
{
    if (!Body || Action<0 || Action>3) return;
    auto* World=Body->GetWorld();
    if (!World || !World->AllowAudioPlayback()) return;
    const auto* PC=World->GetFirstPlayerController();
    const FVector P=Body->GetComponentTransform().TransformPosition(Contact);
    if (!PC || !PC->GetPawn() ||
        FVector::DistSquared(P,PC->GetPawn()->GetActorLocation())>FMath::Square(1370.)) return;
    const int32 Variant=int32(World->GetTimeSeconds()*3.41)&3;
    static TArray<int16> Bank[4][4];
    auto& Samples=Bank[Action][Variant];
    if (Samples.IsEmpty()) Samples=ContactSamples(Action,Variant);

    auto* Voice=NewObject<UAudioComponent>(Body->GetOwner());
    Voice->bAutoDestroy=true;
    Voice->bAutoActivate=false;
    Voice->bStopWhenOwnerDestroyed=true;
    Voice->bOverrideAttenuation=true;
    FSoundAttenuationSettings Fall;
    Fall.bSpatialize=true;
    Fall.AttenuationShapeExtents=FVector(170.,0.,0.);
    Fall.FalloffDistance=1180.f;
    Fall.bAttenuateWithLPF=true;
    Fall.LPFRadiusMin=185.f;
    Fall.LPFRadiusMax=1110.f;
    Fall.LPFFrequencyAtMax=1870.f;
    Fall.bEnableOcclusion=true;
    Fall.OcclusionVolumeAttenuation=.22f;
    Fall.OcclusionLowPassFilterFrequency=1160.f;
    Fall.OcclusionInterpolationTime=.07f;
    Voice->SetAttenuationOverrides(Fall);
    auto* Wave=NewObject<USoundWaveProcedural>(Voice);
    Wave->SetSampleRate(Rate);
    Wave->NumChannels=1;
    Wave->Duration=float(Samples.Num())/Rate;
    Wave->QueueAudio(reinterpret_cast<const uint8*>(Samples.GetData()),Samples.Num()*sizeof(int16));
    Voice->SetSound(Wave);
    Voice->SetWorldLocation(P);
    static constexpr float Levels[]={.137f,.181f,.129f,.226f};
    Voice->SetVolumeMultiplier(Levels[Action]);
    Voice->SetPitchMultiplier(.965f+.025f*Variant);
    Voice->RegisterComponent();
    Voice->Play();
    FTimerHandle Timeout;
    World->GetTimerManager().SetTimer(Timeout,FTimerDelegate::CreateWeakLambda(Voice,[Voice]{Voice->Stop();}),
                                      Wave->Duration*1.1f+.03f,false);
}
}
