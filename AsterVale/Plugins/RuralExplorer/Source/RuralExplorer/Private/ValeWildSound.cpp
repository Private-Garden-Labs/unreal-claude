#include "ValeWildSound.h"
#include "Components/AudioComponent.h"
#include "Sound/SoundBase.h"
#include "Engine/World.h"

void ValeWildSound::Load(TArray<TObjectPtr<USoundBase>>& Sounds,const TCHAR* Kind)
{
    for (int32 I=1; I<=3; ++I)
    {
        const FString Id=FString::Printf(TEXT("S_%s_%d"),Kind,I);
        const FString Asset=TEXT("/Game/Vale/Sound/Animals/")+Id+TEXT(".")+Id;
        auto* Wave=LoadObject<USoundBase>(nullptr,*Asset);
        ensure(Wave);
        Sounds.Add(Wave);
    }
}

float ValeWildSound::Play(USceneComponent* Source,USoundBase* Wave,const FVector& Offset,
    float Gain,float Pitch,float Reach,FName Socket)
{
    if (!Source || !Wave || !Source->GetWorld()) return 0.f;
    if (Source->GetWorld()->AllowAudioPlayback())
    {
        auto* Voice=NewObject<UAudioComponent>(Source->GetOwner());
        Voice->bAutoActivate=false;
        Voice->bAutoDestroy=true;
        Voice->bStopWhenOwnerDestroyed=true;
        Voice->bOverrideAttenuation=true;
        FSoundAttenuationSettings Falloff;
        Falloff.bSpatialize=true;
        Falloff.AttenuationShapeExtents=FVector(214.,0.,0.);
        Falloff.FalloffDistance=Reach;
        Falloff.bAttenuateWithLPF=true;
        Falloff.LPFRadiusMin=260.f;
        Falloff.LPFRadiusMax=Reach*.91f;
        Falloff.LPFFrequencyAtMax=1970.f;
        Falloff.bEnableOcclusion=true;
        Falloff.OcclusionVolumeAttenuation=.32f;
        Falloff.OcclusionLowPassFilterFrequency=1340.f;
        Falloff.OcclusionInterpolationTime=.138f;
        Voice->SetAttenuationOverrides(Falloff);
        Voice->SetSound(Wave);
        Voice->SetupAttachment(Source,Socket);
        Voice->SetRelativeLocation(Offset);
        Voice->SetVolumeMultiplier(Gain);
        Voice->SetPitchMultiplier(Pitch);
        Voice->RegisterComponent();
        Voice->Play();
    }
    return Wave->GetDuration()/Pitch;
}
