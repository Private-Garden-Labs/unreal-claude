#include "TownSound.h"
#include "Components/AudioComponent.h"
#include "Engine/World.h"
#include "GameFramework/PlayerController.h"
#include "GameFramework/Pawn.h"
#include "Sound/SoundWaveProcedural.h"
#include "Sound/SoundSubmix.h"
#include "TimerManager.h"
#include "Misc/FileHelper.h"

namespace TownSound
{
    constexpr int Rate=24000;
#if !UE_BUILD_SHIPPING
    // Mix swimming cues against the capture clock. Writing each frame can take
    // longer than playing it back.
    static int32 Frame=0;
    static TArray<int16> Track;
    void FilmFrame(){++Frame;}
    void EndFilm()
    {
        const FString File=FPaths::ProjectSavedDir()/TEXT("Swimming.s16le");
        Track.SetNumZeroed(Frame*(Rate/24));
        FFileHelper::SaveArrayToFile(MakeArrayView(reinterpret_cast<const uint8*>(Track.GetData()),Track.Num()*2),*File);
        UE_LOG(LogTemp,Display,TEXT("Swim film %d frames"),Frame);
        Frame=0;
        Track.Reset();
    }
#endif
    // The brass bell has a pair of very close resonances. The resulting slow
    // beating survives changes of pitch as each shop's bell rings out.
    static TArray<int16> Make(ECue Cue,int32 Variant)
    {
        const float Duration=Cue>=ECue::Grass?.37f:Cue==ECue::FloodBell?7.2f:Cue==ECue::Done?3.5f:Cue==ECue::Counter?1.7f:Cue==ECue::PrintingPress?.94f:.67f;
        TArray<float> Mix;
        Mix.SetNumZeroed(int32(Rate*Duration));
        FRandomStream Noise(3254+Variant*581);
        auto Mode=[&](float Start,float Hz,float Amp,float Decay)
        {
            // Second-order resonator with an exponential envelope.
            const double Phi=2.*PI*Hz/Rate;
            const double D=FMath::Exp(-1./(Rate*Decay));
            const double C=2.*D*FMath::Cos(Phi);
            double Y=0,Prev=-Amp*FMath::Sin(Phi);
            const int32 At=int32(Start*Rate),End=FMath::Min(Mix.Num(),At+int32(7*Decay*Rate));
            for(int32 I=At;I<End;++I)
            {
                const double Next=C*Y-D*D*Prev;
                Prev=Y;Y=Next;
                Mix[I]+=Y;
            }
        };
        auto Hit=[&](float At,float Base,float Power)
        {
            Mode(At,Base,Power,.026f);
            Mode(At,Base*3.13f,Power*.44f,.039f);
            Mode(At,Base*5.49f,Power*.28f,.012f);
            for(int32 I=0;I<320;++I)
                Mix[int32(At*Rate)+I]+=Noise.FRandRange(-Power,Power)*.48f*(1.f-I/320.f);
        };
        auto Bell=[&](float At,float Base,float Power)
        {
            Hit(At,314,.08f);
            Mode(At,Base,Power,.27f);
            Mode(At,Base*1.004f,Power*.48f,.32f);
            Mode(At,Base*2.674f,Power*.37f,.14f);
            Mode(At,Base*4.86f,Power*.13f,.069f);
        };
        switch(Cue)
        {
        case ECue::Grass:
        case ECue::Stone:
        case ECue::Leaves:
        case ECue::Loam:
        case ECue::Timber:
        case ECue::Mud:
        {
            // Layer surface response under the animation sample's boot cue.
            // A heel packs down soil before the slower toe scuffs it loose.
            float Low=0,Mid=0;
            const float Start=Noise.FRandRange(.04f,.072f);
            const bool Wood=Cue==ECue::Timber;
            const bool Stone=Cue==ECue::Stone;
            const bool Leaf=Cue==ECue::Leaves;
            const bool Wet=Cue==ECue::Mud;
            for(int32 I=0;I<Mix.Num();++I)
            {
                const float T=float(I)/Rate;
                const float X=Noise.FRandRange(-1,1);
                Low+=.078f*(X-Low);
                Mid+=.41f*(X-Mid);
                const float Heel=FMath::Min(1.f,T*210)*FMath::Exp(-28.f*T);
                const float Toe=FMath::Exp(-FMath::Square((T-Start-.033f)*21.f));
                const float Brush=(Mid-Low)*.40f+(X-Mid)*(Leaf?.40f:.17f);
                Mix[I]=Low*(Heel*.81f+Toe*.48f)+Brush*(Heel*.21f+Toe*(Wood?.06f:Wet?.23f:Leaf?.89f:.47f));
            }
            if (Wood)
            {
                Hit(.003f,Noise.FRandRange(67.f,91.f),.24f);
                Mode(.007f,142.f,.102f,.063f);
                Mode(Start,381.f,.046f,.037f);
            }
            else if (Stone || Leaf)
                for(int32 I=0;I<(Leaf?29:13);++I)
                    Hit(Noise.FRandRange(.005f,.17f),Noise.FRandRange(400.f,2000.f),Noise.FRandRange(.017f,Leaf?.043f:.073f));
            else if (Wet)
                for(int32 I=0;I<19;++I)
                    Mode(Noise.FRandRange(.024f,.18f),Noise.FRandRange(180.f,1390.f),Noise.FRandRange(.017f,.046f),.009f);
            break;
        }
        case ECue::Splash:
        case ECue::Bubbles:
        {
            const bool Deep=Cue==ECue::Bubbles;
            // A broad rush followed by a softer scatter of droplets. Short
            // filtered noise bursts keep entrained air from ringing like bells.
            float Low=0,Mid=0,High=0;
            const float Swell=Noise.FRandRange(.044f,.078f);
            const float Decay=Noise.FRandRange(6.5f,9.f);
            for(int32 I=0;I<Mix.Num();++I)
            {
                const float T=float(I)/Rate;
                const float V=Noise.FRandRange(-1,1);
                Low+=.018f*(V-Low);
                Mid+=(Deep?.086f:.22f)*(V-Mid);
                High+=.62f*(V-High);
                const float Rush=FMath::SmoothStep(0.f,Swell,T)*FMath::Exp(-Decay*(T-Swell));
                const float Spray=Deep?0.f:.21f*FMath::Exp(-FMath::Square((T-Swell-.055f)*15.f))*FMath::Min(1.f,T*90.f);
                Mix[I]=(Mid-Low)*Rush*.86f+(High-Mid)*Spray;
            }
            for(int32 I=0;I<15;++I)
            {
                const int32 At=int32(Rate*Noise.FRandRange(.045f,.4f));
                const int32 Span=int32(Rate*Noise.FRandRange(.016f,.065f));
                const float Colour=Noise.FRandRange(.13f,.61f)*(Deep?.24f:1.f);
                float Drop=0.f;
                for(int32 J=0;J<Span;++J)
                {
                    Drop+=Colour*(Noise.FRandRange(-1.f,1.f)-Drop);
                    Mix[At+J]+=.19f*Drop*FMath::Square(FMath::Sin(PI*J/Span));
                }
            }
            break;
        }
        case ECue::FloodBell:
        {
            // Bronze hum, strike, tierce and nominal. Split partials beat
            // slowly as the casting decays. A late return from the east ridge
            // loses the attack and the highest partials.
            Hit(.01f,148,.125f);
            Mode(.012f,123.6f,.106f,1.81f);
            Mode(.014f,247.1f,.166f,1.14f);
            Mode(.018f,248.3f,.113f,1.47f);
            Mode(.011f,295.8f,.090f,1.36f);
            Mode(.009f,370.3f,.074f,1.28f);
            Mode(.012f,495.3f,.155f,1.08f);
            Mode(.011f,497.2f,.082f,.77f);
            Mode(.013f,739.5f,.064f,.64f);
            Mode(.007f,1063.7f,.081f,.34f);
            Mode(.008f,1553.f,.03f,.27f);
            Mode(.68f,247.1f,.047f,1.24f);
            Mode(.69f,495.3f,.027f,.85f);
            break;
        }
        case ECue::Counter:Bell(0,916,.34f);break;
        case ECue::Letter:
            for(int32 I=0;I<21;++I)Hit(.007f*I,Noise.FRandRange(712,1292),.024f);
            Hit(.22f,164,.48f);Hit(.31f,384,.16f);break;
        case ECue::PrintingPress:
            for(int32 I=0;I<2;++I)
            {
                const float T=I*.41f;
                Hit(T,89,.54f);Hit(T+.047f,366,.17f);Hit(T+.23f,122,.29f);
                Mode(T+.23f,1905,.045f,.055f);
            }
            break;
        case ECue::Telegraph:
            for(const float T:{0.f,.066f,.128f,.194f,.282f,.487f})Hit(T,774,.25f);
            break;
        case ECue::Bicycle:Bell(0,1490,.32f);Bell(.086f,1434,.21f);break;
        case ECue::Done:
            Bell(0,523,.24f);Bell(.41f,784,.23f);Bell(.87f,659,.22f);Bell(1.47f,1046,.31f);break;
        }
        TArray<int16> Samples;
        Samples.Reserve(Mix.Num());
        for(int32 I=0;I<Mix.Num();++I)
            Samples.Add(int16(FMath::Clamp(Mix[I],-.99f,.99f)*32767*FMath::Min(1.f,(Mix.Num()-I)/600.f)));
        return Samples;
    }

    void Play(AActor* Owner,const FVector& Location,ECue Cue,float Gain,USoundSubmix* Return,float Amount)
    {
        auto* World=Owner->GetWorld();
        auto* PC=World?World->GetFirstPlayerController():nullptr;
        const bool Tower=Cue==ECue::FloodBell;
        if(!PC || !PC->GetPawn() || FVector::DistSquared(PC->GetPawn()->GetActorLocation(),Location)>FMath::Square(Tower?34900.:2500.))return;
        static TMap<int32,TArray<int16>> Bank;
        const bool Water=Cue==ECue::Splash || Cue==ECue::Bubbles;
        const int32 Variation=(Water || Cue>=ECue::Grass)?(GetTypeHash(Location)&3):0;
        auto& Audio=Bank.FindOrAdd(int32(Cue)*4+Variation);
        if(Audio.IsEmpty())Audio=Make(Cue,Variation);
#if !UE_BUILD_SHIPPING
        if(Frame>0 && Frame<24*60)
        {
            const int32 At=(Frame-1)*(Rate/24);
            if(Track.Num()<At+Audio.Num())Track.SetNumZeroed(At+Audio.Num());
            for(int32 I=0;I<Audio.Num();++I)
                Track[At+I]=int16(FMath::Clamp(Track[At+I]+Audio[I]*.6f*Gain,-32767.f,32767.f));
        }
#endif
        auto* Voice=NewObject<UAudioComponent>(Owner);
        Voice->bAutoActivate=false;
        Voice->bAutoDestroy=true;
        Voice->bStopWhenOwnerDestroyed=true;
        Voice->bOverrideAttenuation=true;
        FSoundAttenuationSettings Falloff;
        Falloff.bSpatialize=true;
        Falloff.AttenuationShapeExtents=FVector(Tower?1340:305,0,0);
        Falloff.FalloffDistance=Tower?33000:2100;
        Falloff.bAttenuateWithLPF=true;
        Falloff.LPFRadiusMin=330.f;
        Falloff.LPFRadiusMax=Tower?28200.f:1900.f;
        Falloff.LPFFrequencyAtMax=1450.f;
        Voice->SetAttenuationOverrides(Falloff);
        auto* Wave=NewObject<USoundWaveProcedural>(Voice);
        Wave->SetSampleRate(Rate);
        Wave->NumChannels=1;
        Wave->Duration=float(Audio.Num())/Rate;
        Wave->QueueAudio(reinterpret_cast<const uint8*>(Audio.GetData()),Audio.Num()*sizeof(int16));
        Voice->SetSound(Wave);
        Voice->SetWorldLocation(Location);
        Voice->RegisterComponent();
        Voice->SetVolumeMultiplier(.48f*Gain);
        Voice->SetPitchMultiplier(1.f+.04f*FMath::Sin(Location.X*.032));
        if (Return && Amount>.001f) Voice->SetSubmixSend(Return,FMath::Min(1.f,Amount));
        Voice->Play();
        FTimerHandle Handle;
        World->GetTimerManager().SetTimer(Handle,FTimerDelegate::CreateWeakLambda(Voice,[Voice]{Voice->Stop();}),Wave->Duration*1.08f+.08f,false);
    }
}
