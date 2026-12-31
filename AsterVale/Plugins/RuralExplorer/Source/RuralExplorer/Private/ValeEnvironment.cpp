#include "ValeWorld.h"
#include "ValeResidentMesh.h"
#include "ValeWater.h"
#include "WaterField.h"

#include "Camera/PlayerCameraManager.h"
#include "Components/AudioComponent.h"
#include "Components/DirectionalLightComponent.h"
#include "Components/ExponentialHeightFogComponent.h"
#include "Components/InstancedStaticMeshComponent.h"
#include "Components/PointLightComponent.h"
#include "Components/SkyLightComponent.h"
#include "Components/VolumetricCloudComponent.h"
#include "Engine/GameInstance.h"
#include "ExplorerViewport.h"
#include "SoundscapeSubsystem.h"
#include "Sound/SoundSubmix.h"
#include "GameplayTagContainer.h"
#include "Engine/DirectionalLight.h"
#include "Engine/ExponentialHeightFog.h"
#include "Engine/SkyLight.h"
#include "Engine/Texture2D.h"
#include "Engine/World.h"
#include "EngineUtils.h"
#include "GameFramework/PlayerController.h"
#include "Materials/MaterialInterface.h"
#include "Materials/MaterialInstanceDynamic.h"
#include "Materials/MaterialParameterCollection.h"
#include "Materials/MaterialParameterCollectionInstance.h"
#include "ProceduralMeshComponent.h"
#include "SceneTypes.h"

namespace
{
bool ReuseCrownShadows()
{
#if !UE_BUILD_SHIPPING
    // Keep an unmodified reference for the individual layer tests. The
    // dynamic override makes an otherwise identical moving-sun control.
    int32 Site=0;
    if (FParse::Value(FCommandLine::Get(),TEXT("ValeShelter="),Site) ||
        FParse::Param(FCommandLine::Get(),TEXT("DynamicLeafShadows"))) return false;
#endif
    const auto* VSM=IConsoleManager::Get().FindConsoleVariable(TEXT("r.Shadow.Virtual.Enable"));
    return VSM && VSM->GetInt()!=0;
}
}

void AValeWorld::BindEnvironment()
{
    StepSurvey=LoadObject<UTexture2D>(nullptr,TEXT("/Game/Vale/Sound/T_AsterFooting.T_AsterFooting"));
    FaultReturn=LoadObject<USoundSubmix>(nullptr,TEXT("/Game/Vale/Sound/SUB_Greywash.SUB_Greywash"));
    Weather = LoadObject<UMaterialParameterCollection>(nullptr,TEXT("/Game/Vale/Climate/MPC_Vale.MPC_Vale"));
    const bool bCache=ReuseCrownShadows();
    int32 Crowns=0,Groups=0;
    for (TActorIterator<AActor> It(GetWorld()); It; ++It)
    {
        BindExchange(*It);
        if (bCache && It->Tags.ContainsByPredicate([](FName T){ return T.ToString().StartsWith(TEXT("ValeBiome.")); }))
        {
            // Keep every tree, the full wind radius, GI and casting distance.
            // Wind alone can reuse the previous shadow page. A changed light
            // or transform still updates it. Retain animated shadows on lower
            // plants, field standards and the individual river assemblies.
            TInlineComponentArray<UInstancedStaticMeshComponent*> Batch(*It);
            for (auto* C:Batch)
            {
                if (!C || !C->CastShadow || !C->ComponentHasTag(TEXT("Vale_canopy"))) continue;
                C->ShadowCacheInvalidationBehavior=EShadowCacheInvalidationBehavior::Rigid;
                C->MarkRenderStateDirty();
                ++Groups;
                Crowns+=C->GetInstanceCount();
            }
        }
        if (auto* Light=Cast<ADirectionalLight>(*It))
        {
            if (It->ActorHasTag(TEXT("Vale.Moon"))) Moon=Light;
            else Sun=Light;
        }
        else if (auto* Skylight=Cast<ASkyLight>(*It)) Sky=Skylight;
        else if (auto* Fog=Cast<AExponentialHeightFog>(*It)) Mist=Fog;
        else if (auto* Reach=Cast<AValeWaterInteractions>(*It)) Water=Reach;
        if (auto* Front=It->FindComponentByClass<UVolumetricCloudComponent>())
        {
            if (auto* Source=Front->GetMaterial())
            {
                Clouds=UMaterialInstanceDynamic::Create(Source,this);
                BaseCoverage=Clouds->K2_GetScalarParameterValue(TEXT("Cloud_GlobalCoverage"));
                BaseDensity=Clouds->K2_GetScalarParameterValue(TEXT("Cloud_GlobalDensity"));
                Front->SetMaterial(Clouds);
                UE_LOG(LogTemp,Display,TEXT("Vale cloud material %s coverage %.3f density %.3f"),
                    *Source->GetName(),BaseCoverage,BaseDensity);
            }
        }
        if (It->ActorHasTag(TEXT("Vale.Wheel"))) Wheels.Add(*It);
        if (It->ActorHasTag(TEXT("Vale.Generated.Hamlet")))
        {
            if (auto* Kit=Cast<UStaticMeshComponent>(It->GetRootComponent()))
            {
                RainCover.AddRoof(*Kit);
                if (auto* Pit=FValeMillDrive::FitPit(*this,*Kit)) PitWheels.Add(Pit);
                FValeMillDrive Site;
                if (FValeMillDrive::Fit(*this,*Kit,Site)) Drives.Add(MoveTemp(Site));
            }
        }
        if (It->ActorHasTag(TEXT("Vale.Lamp")))
            if (auto* Lamp=It->FindComponentByClass<UPointLightComponent>()) Lamps.Add(Lamp);
        if (It->ActorHasTag(TEXT("Vale.DayBounce")))
            if (auto* Bounce=It->FindComponentByClass<UPointLightComponent>())
                WindowBounces.Add({Bounce,Bounce->Intensity});
        for (const FName Tag : It->Tags)
        {
            FString Kind=Tag.ToString();
            if (Kind.RemoveFromStart(TEXT("Vale.Signal.")))
            {
                Signals.Add(FName(*Kind),*It);
                continue;
            }
            if (!Kind.RemoveFromStart(TEXT("Vale.Audio."))) continue;
            if (auto* Sound=It->FindComponentByClass<UAudioComponent>())
            {
                Beds.Add({Sound,*Kind,Sound->VolumeMultiplier});
                if (!Sound->IsPlaying()) Sound->Play();
            }
        }
    }

    UE_LOG(LogTemp,Display,TEXT("VALE_CROWNS cache %d groups %d trees %d"),bCache,Groups,Crowns);
    RainSheet=NewObject<UProceduralMeshComponent>(this);
    RainSheet->SetupAttachment(GetRootComponent());
    RainSheet->SetCollisionEnabled(ECollisionEnabled::NoCollision);
    RainSheet->SetCastShadow(false);
    RainSheet->SetCanEverAffectNavigation(false);
    RainSheet->SetMaterial(0,LoadObject<UMaterialInterface>(nullptr,TEXT("/Game/Vale/Climate/M_Rain.M_Rain")));
    RainSheet->RegisterComponent();
    UE_LOG(LogTemp,Display,TEXT("Vale environment sun %d, sky %d, mist %d, water %d, audio %d, windows %d, daylight %d"),
        Sun.IsValid(),Sky.IsValid(),Mist.IsValid(),Water.IsValid(),Beds.Num(),Lamps.Num(),WindowBounces.Num());
}

void AValeWorld::WeatherTick(float Seconds)
{
    const FValeState& S=State();
    const double Turn=S.bFordClosed || S.bFeedChoked ? 0. :
        FMath::DegreesToRadians(double(Seconds)*(8.+16.*S.River));
    if (Turn>0.)
    {
        const FQuat Rotation(FVector::YAxisVector,Turn);
        for (auto& Wheel : Wheels)
            if (Wheel.IsValid()) Wheel->AddActorLocalRotation(Rotation);
        for (auto& Pit : PitWheels)
            if (Pit.IsValid()) Pit->AddLocalRotation(Rotation);
    }
    if (!Drives.IsEmpty())
    {
        const auto* Miller=Walkers.IsValidIndex(1) ? Cast<UValeResidentMesh>(Walkers[1].Mesh.Get()) : nullptr;
        const bool bAtMill=S.People.IsValidIndex(1) && S.People[1].Place==EValePlace::Mill;
        const FVector View=Player.IsValid() && Player->PlayerCameraManager ?
            Player->PlayerCameraManager->GetCameraLocation() : FVector::ZeroVector;
        for (auto& Drive : Drives) Drive.Step(Seconds,Turn,View,bAtMill,Miller);
    }
    // Both the stock board and the sky use the same quarter-second gate.
    // The barriers and wheels still interpolate on every frame.
    AtmosphereTimer-=Seconds;
    UpdateExchange(Seconds);
    UpdateRain(Seconds);
    const float YearDay = float((S.Day-1+16)%112)+S.Hour/24.f;
    NightSky(YearDay,S.Daylight);
    if (AtmosphereTimer>0.f) return;
    AtmosphereTimer=.27f;

    // Southern arc in a northern catchment. Elevation changes smoothly through
    // sunrise/sunset. Limit invalidation of the virtual shadow map cache.
    const float Summer=FMath::Cos(2.f*PI*(YearDay-42.f)/112.f);
    const float Civil=FMath::Fmod(S.Hour+18.f,24.f);
    const float Phase = PI*(Civil<=14.f?Civil/14.f:1.f+(Civil-14.f)/10.f);
    const float Altitude = (55.f+10.f*Summer)*FMath::Sin(Phase);
    const float Warm = 1.f-FMath::SmoothStep(0.f,34.f,Altitude);
    const float Strength = FMath::SmoothStep(-2.f,14.f,Altitude);
    const float Azimuth = 92.f+FMath::RadiansToDegrees(Phase);
    const float Night = 1.f-FMath::SmoothStep(-6.f,6.f,Altitude);
    const float Twilight=FMath::SmoothStep(-2.f,4.f,Altitude)*(1.f-FMath::SmoothStep(6.f,17.f,Altitude));
    const float Front=FMath::SmoothStep(.18f,.98f,FMath::Max(S.Cloud,S.Rain));
    // Both the volumetric layer and the realtime sky capture already
    // attenuate the sun. Keep scattered daylight under a closed front.
    const float Diffuse=FMath::Clamp(1.f-.48f*S.Cloud-.235f*S.Rain,.27f,1.f);
    if (Clouds)
    {
        // The engine adds coverage to both global mask channels. Its
        // default is negative, so scaling it clears the sky during rain.
        Clouds->SetScalarParameterValue(TEXT("Cloud_GlobalCoverage"),BaseCoverage+.398f*Front);
        Clouds->SetScalarParameterValue(TEXT("Cloud_GlobalDensity"),BaseDensity*(.91f+.51f*Front));
        Clouds->SetScalarParameterValue(TEXT("StormClouds"),.56f*S.Rain*S.Rain);
    }
    if (Sun.IsValid())
    {
        Sun->SetActorRotation(FRotator(-Altitude,Azimuth-180.f,0.f));
        auto* Beam = Sun->FindComponentByClass<UDirectionalLightComponent>();
        Beam->SetIntensity(Strength*(10.5f+6.5f*Strength)*Diffuse);
        Beam->SetLightSourceAngle(.67f+4.4f*Front);
        const auto Clear=FMath::Lerp(FLinearColor(1.f,.975f,.94f),FLinearColor(1.f,.624f,.406f),Warm);
        Beam->SetLightColor(FMath::Lerp(Clear,FLinearColor(.85f,.9f,.955f),.69f*Front));
    }
    if (Moon.IsValid())
    {
        auto* Beam=Moon->FindComponentByClass<UDirectionalLightComponent>();
        // The second disk rises on the far side of the sky at sunset.
        // A slow cycle in lux keeps the midnight path legible.
        const float Cycle=.87f+.13f*FMath::Cos(2.f*PI*(YearDay-17.f)/28.f);
        const float MoonHeight=28.f-23.f*FMath::Sin(Phase);
        Moon->SetActorRotation(FRotator(-MoonHeight,Azimuth,0));
        Beam->SetIntensity(.60f*Cycle*(Night+.09f*Twilight)*(1.f-.54f*S.Cloud));
    }
    if (Sky.IsValid())
        Sky->GetLightComponent()->SetIntensity(.96f+.38f*Strength+.24f*S.Cloud+Night*.74f+.59f*Twilight+
            .76f*Front*Strength);
    if (Mist.IsValid())
    {
        auto* Fog=Mist->GetComponent();
        // Keep mist in the valley floor at first light. The higher walks
        // should see over it once the sun is up.
        Fog->SetFogDensity(.0184f+.030f*S.Fog+.044f*S.Rain);
        Fog->SetFogHeightFalloff(.168f+.21f*S.Fog-.07f*Front);
        Fog->SetVolumetricFogExtinctionScale(.58f+.40f*S.Fog+.25f*Front);
        Fog->SetStartDistance(450.f-300.f*S.Fog);
    }
    if (Water.IsValid())
    {
        Water->RainIntensity=S.Rain;
        Water->RiverGauge=S.River;
        Water->Wind=S.Wind;
    }
    for (auto& Lamp:Lamps)
        if (Lamp.IsValid()) Lamp->SetVisibility(Altitude<6.f);
    Hearths.Update(.27f,Altitude);
    // Narrow windows leave little room for indirect sky samples. Match
    // the local, wall-bounded fill to the sky over each occupied room.
    const float RoomLight=FMath::SmoothStep(-3.f,23.f,Altitude)*(.26f+.74f*Diffuse);
    for (const FWindowBounce& Window:WindowBounces)
        if (auto* Fill=Window.Light.Get())
        {
            const float Candela=Window.NoonCandela*RoomLight;
            if (!FMath::IsNearlyEqual(Fill->Intensity,Candela,.012f)) Fill->SetIntensity(Candela);
            const bool bLit=Candela>.01f;
            if (Fill->IsVisible()!=bLit) Fill->SetVisibility(bLit);
        }
    if (Weather)
    {
        auto* Params=GetWorld()->GetParameterCollectionInstance(Weather);
        Params->SetVectorParameterValue(TEXT("Weather"),FLinearColor(S.Rain,S.Wetness,S.Wind,S.Daylight));
        Params->SetVectorParameterValue(TEXT("Watershed"),FLinearColor(S.Hour,S.TemperatureC,S.River,S.Cloud));
        const float Height=FMath::SmoothStep(3.f,20.f,YearDay)*(1.f-FMath::SmoothStep(54.f,73.f,YearDay));
        const float Dry=FMath::SmoothStep(40.f,67.f,YearDay)*(1.f-FMath::SmoothStep(93.f,112.f,YearDay));
        const float Frost=(1.f-FMath::SmoothStep(-2.f,3.8f,S.TemperatureC))*(.36f+.64f*S.Wetness);
        const float Bloom=FMath::SmoothStep(2.f,19.f,YearDay)*(1.f-FMath::SmoothStep(31.f,55.f,YearDay));
        Params->SetVectorParameterValue(TEXT("Harvest"),FLinearColor(Height,Dry,Frost,Bloom));
    }
    UpdateSound(.27f);
}

void AValeWorld::ListenToRoof(FVector Ear,float Seconds)
{
    // Measure the portion of the sky blocked near the listener. Only
    // surfaces from an overhanging rock formation return the cave impulse.
    // The lee of a cottage or the plankway muffles rain independently.
    FCollisionQueryParams Query(SCENE_QUERY_STAT(ValeRoom),false);
    Query.MobilityType=EQueryMobilityType::Static;
    int32 Stone=0,Covered=0;
    Ear.Z+=31.;
    for (const FVector& Ray:{FVector(0,0,1320),FVector(540,0,1020),FVector(-540,0,1020),
        FVector(0,540,1020),FVector(0,-540,1020)})
    {
        FHitResult Hit;
        const bool bHit=GetWorld()->LineTraceSingleByChannel(Hit,Ear,Ear+Ray,ECC_Pawn,Query);
        const double Roof=RainCover.Roof(Ear,Ear+Ray);
        if (Roof<=(bHit ? Hit.Time : 1.))
        {
            ++Covered;
            continue;
        }
        if (!bHit) continue;
        const auto* Object=Hit.GetActor();
        if (!Object) continue;
        if (Object->ActorHasTag(TEXT("Vale.Generated.Cleft"))) ++Stone;
        ++Covered;
    }
    const float Room=FMath::SmoothStep(.11f,.86f,Stone*.2f);
    ChamberMix=FMath::FInterpTo(ChamberMix,Room,Seconds,1.94f);
    ShelterMix=FMath::FInterpTo(ShelterMix,FMath::SmoothStep(.33f,.92f,Covered*.2f),Seconds,1.82f);
    if (ChamberMix<.002f) ChamberMix=0.f;
}

void AValeWorld::UpdateSound(float Seconds)
{
    const FValeState& S=State();
    const FVector Ear=Player.IsValid() && Player->GetPawn() ? Player->GetPawn()->GetActorLocation() : FVector::ZeroVector;
    const float LastMix=ChamberMix;
    ListenToRoof(Ear,Seconds);
    bool bWetland=false;
    bool bCanopy=false;
    bool bBank=false;
    for (const FBed& Bed:Beds)
    {
        if (!Bed.Voice.IsValid()) continue;
        auto* Voice=Bed.Voice.Get();
        const double D=FVector::DistSquared(Ear,Voice->GetComponentLocation());
        bWetland |= Bed.Kind==TEXT("Frog") && D<FMath::Square(5100.);
        bCanopy |= Bed.Kind==TEXT("Forest") && D<FMath::Square(6300.);
        bBank |= Bed.Kind==TEXT("River") && D<FMath::Square(2300.);
        float Gain=1.f;
        if (Bed.Kind==TEXT("Rain")) Gain=S.Rain*(1.f-.61f*ShelterMix)*(1.f-.7f*ChamberMix);
        else if (Bed.Kind==TEXT("Wind") || Bed.Kind==TEXT("Forest")) Gain=(.22f+.78f*S.Wind)*(1.f-.84f*ChamberMix);
        else if (Bed.Kind==TEXT("Storm")) Gain=FMath::SmoothStep(.48f,.9f,S.Rain)*(1.f-.63f*ChamberMix);
        else if (Bed.Kind==TEXT("River")) Gain=.71f+.62f*S.River;
        else if (Bed.Kind==TEXT("Jet")) Gain=.67f+.48f*S.River;
        else if (Bed.Kind==TEXT("Seep")) Gain=.69f+.48f*S.Wetness;
        else if (Bed.Kind==TEXT("Bird")) Gain=S.Daylight*(1.f-.95f*S.Rain)*(1.f-ChamberMix);
        else if (Bed.Kind==TEXT("Frog")) Gain=(1.f-.66f*S.Daylight)*(.62f+.38f*S.Wetness);
        else if (Bed.Kind==TEXT("Mill")) Gain=(S.bFordClosed || S.bFeedChoked)?.01f:.8f*S.Daylight;
        else if (Bed.Kind==TEXT("Mooring")) Gain=.57f+.74f*S.Wind;
        Voice->SetVolumeMultiplier(FMath::FInterpTo(Voice->VolumeMultiplier,Gain*Bed.Gain,Seconds,1.8f));
        if (FaultReturn && (ChamberMix>0.f || LastMix>0.f) &&
            (Bed.Kind==TEXT("Jet") || Bed.Kind==TEXT("Seep") || Bed.Kind==TEXT("River")))
        {
            // Only voices near the observer can feed this return. The
            // final zero clears the send when they walk out into daylight.
            if (D<FMath::Square(7000.) || ChamberMix==0.f)
            {
                const float Send=Bed.Kind==TEXT("Seep")?.92f:Bed.Kind==TEXT("Jet")?.67f:.41f;
                Voice->SetSubmixSend(FaultReturn,ChamberMix*Send);
            }
        }
    }
    // The sample's own Soundscape queries choose intermittent wildlife and
    // wood sounds. Rushing water, rain and machinery remain spatial voices.
    FName Next=TEXT("Soundscape.OpenAir");
    if (bWetland || bBank) Next=bCanopy?TEXT("Soundscape.RiverbedCanopyDense"):TEXT("Soundscape.RiverbedCanopyLight");
    else if (bCanopy) Next=TEXT("Soundscape.TrenchCanopyDense");
    if (S.Daylight<.16f || S.Rain>.62f || ChamberMix>.39f) Next=NAME_None;
    if (Next!=SoundState && GetGameInstance())
    {
        if (auto* Audio=GetGameInstance()->GetSubsystem<USoundscapeSubsystem>())
        {
            if (!SoundState.IsNone()) Audio->ClearState(FGameplayTag::RequestGameplayTag(SoundState,false));
            if (!Next.IsNone()) Audio->SetState(FGameplayTag::RequestGameplayTag(Next,false));
            SoundState=Next;
            UE_LOG(LogTemp,Verbose,TEXT("Vale soundscape %s"),*SoundState.ToString());
        }
    }
}

void AValeWorld::UpdateRain(float Seconds)
{
    if (!RainSheet || !Player.IsValid() || !Player->PlayerCameraManager) return;
    const float Amount=State().Rain;
    if (Amount<.02f)
    {
        if (RainSheet->IsVisible()) RainSheet->SetVisibility(false);
        return;
    }
    // Include the actual exploration boom, first-person eye, ride, swim
    // and fixed test views. The default camera can be far from this lens.
    FMinimalViewInfo Lens;
    if (auto* Local=Cast<UExplorerLocalPlayer>(Player->GetLocalPlayer())) Local->GetViewPoint(Lens);
    else Player->GetPlayerViewPoint(Lens.Location,Lens.Rotation);
    const FVector Eye=Lens.Location;
    const FWaterField Surface=ValeWater::At(GetWorld(),Eye);
    const bool Submerged=Surface.Wet && Eye.Z<Surface.Surface;
    if (RainSheet->IsVisible()==Submerged) RainSheet->SetVisibility(!Submerged);
    if (Submerged) return;
    const double Started=FPlatformTime::Seconds();
    const FVector Side=Lens.Rotation.Quaternion().GetRightVector();
    const int32 Count=FMath::CeilToInt(16*Amount)*258;
    const FVector Down=FValeShelter::RainVelocity(State().Wind);
    RainCover.Begin(GetWorld(),Eye,Down,Seconds);
    int32 Hidden=0, Nearby=0, Exposed=0;
    TArray<FVector> P;
    TArray<int32> T;
    TArray<FVector2D> UV;
    P.Reserve(Count*3); T.Reserve(Count*3); UV.Reserve(Count*3);
    FRandomStream R(847);
    auto Wrap=[](double A,double Cell){return A-Cell*FMath::FloorToDouble(A/Cell+.5);};
    for (int32 I=0;I<Count;++I)
    {
        const double X=Wrap(R.FRand()*2800.+RainCover.Phase.X-Eye.X,2800.);
        const double Y=Wrap(R.FRand()*2800.+RainCover.Phase.Y-Eye.Y,2800.);
        const double Z=Wrap(R.FRand()*1480.+RainCover.Phase.Z-Eye.Z,1480.);
        const FVector Head=FVector(X,Y,Z);
        const double Fraction=R.FRand();
        const double Distance=Head.Size();
        const bool Near=Distance<220. && Distance>85.;
        const double Room=Eye.Z+Head.Z-RainCover.StopHeight(Eye+Head)-2.;
        Nearby+=Near;
        if (Room<=0.) ++Hidden;
        else Exposed+=Near;
        const double Flight=FMath::Clamp(Room/-Down.Z,0.,.006+.012*Fraction);
        const FVector Tail=Head+Down*Flight;
        // A sub-pixel drop is easily lost to temporal reconstruction.
        // Widen at distance and fade out before the simulation cell wraps.
        // A collapsed triangle keeps the buffer size and index order stable.
        const double Scale=FMath::SmoothStep(85.,205.,Distance)*(1.-FMath::SmoothStep(1090.,1480.,Distance))*
            FMath::SmoothStep(0.,6.,Room);
        const FVector Half=Side*((.084+.00032*Distance)*(.65+.83*Fraction)*Scale);
        const int32 Index=P.Num();
        P.Add(Head-Half); P.Add(Head+Half); P.Add(Tail);
        UV.Add({0,0}); UV.Add({1,0}); UV.Add({.5,1});
        T.Add(Index); T.Add(Index+1); T.Add(Index+2);
    }
    RainSheet->SetWorldLocation(Eye);
    if (const auto* Old=RainSheet->GetProcMeshSection(0); Old && Old->ProcVertexBuffer.Num()==P.Num())
        RainSheet->UpdateMeshSection(0,P,{},UV,{},{});
    else RainSheet->CreateMeshSection(0,P,T,{},UV,{},{},false);
    RainCover.Report(Eye,Count,Hidden,Nearby,Exposed,(FPlatformTime::Seconds()-Started)*1000.);
}
