#include "ValeNature.h"
#include "ValeNature.Model.h"
#include "ValeWorld.h"
#include "WaterField.h"

#include "Camera/PlayerCameraManager.h"
#include "Components/AudioComponent.h"
#include "Components/StaticMeshComponent.h"
#include "Engine/Texture2D.h"
#include "Engine/World.h"
#include "EngineUtils.h"
#include "GameFramework/Pawn.h"
#include "GameFramework/PlayerController.h"
#include "ImageCore.h"
#include "LandscapeProxy.h"
#include "Materials/MaterialInterface.h"
#include "ProceduralMeshComponent.h"
#include "Sound/SoundWaveProcedural.h"
#include "TimerManager.h"
#include "WaterSubsystem.h"

namespace
{
namespace Song=Weirfold::Nature;
constexpr int32 Tit=int32(Song::Voice::Tit), Finch=int32(Song::Voice::Finch),
    Blackbird=int32(Song::Voice::Blackbird), Cricket=int32(Song::Voice::Cricket), Owl=int32(Song::Voice::Owl);
constexpr int32 MostTakes=3;

// One copy for the life of the process, about a megabyte.
TArray<int16>& Recording(int32 Voice,int32 Take)
{
    static TArray<int16> Bank[int32(Song::Voice::Limit)][MostTakes];
    return Bank[Voice][Take];
}

int32 LearnVoices()
{
    int32 Learned=0;
    TArray<float> Work;
    for (int32 V=0; V<int32(Song::Voice::Limit); ++V)
        for (int32 T=0; T<Song::Takes[V]; ++T)
        {
            auto& Out=Recording(V,T);
            if (Out.IsEmpty())
            {
                const int32 Count=Song::Samples(Song::Voice(V));
                Work.SetNumUninitialized(Count,EAllowShrinking::No);
                Out.SetNumZeroed(Count);
                Out.SetNum(Song::Sing(Song::Voice(V),T,Work.GetData(),Out.GetData()));
            }
            ++Learned;
        }
    return Learned;
}

float Curve(const FVector2f* Points,int32 Count,float X)
{
    if (X<=Points[0].X) return Points[0].Y;
    for (int32 I=1; I<Count; ++I)
        if (X<Points[I].X)
            return FMath::Lerp(Points[I-1].Y,Points[I].Y,(X-Points[I-1].X)/(Points[I].X-Points[I-1].X));
    return Points[Count-1].Y;
}

// The chorus peaks between five and eight, thins out by noon and comes back
// for one last hour before dusk.
float Chorus(float Hour)
{
    static const FVector2f Day[]={{4.3f,0.f},{5.f,.9f},{6.2f,1.f},{7.6f,.92f},{9.f,.5f},{11.5f,.17f},{14.8f,.15f},
        {16.8f,.34f},{18.3f,.66f},{19.6f,.58f},{20.4f,0.f}};
    return Curve(Day,UE_ARRAY_COUNT(Day),Hour);
}

// Nesting birds sing most. The year starts in spring and has 112 days.
float Spring(int32 Day)
{
    const float Turn=float((Day-1+16)%112)/112.f;
    return .42f+.58f*FMath::SmoothStep(0.f,1.f,.5f+.5f*FMath::Cos(2.f*UE_PI*(Turn-.27f)));
}

FVector Around(FRandomStream& R,double Near,double Far)
{
    const double A=R.FRandRange(0.f,2.f*UE_PI);
    const double D=FMath::Sqrt(FMath::Lerp(Near*Near,Far*Far,double(R.FRand())));
    return FVector(FMath::Cos(A)*D,FMath::Sin(A)*D,0.);
}

// Welds matching corners as they arrive. Neighbouring faces of a loft come
// close together, so a short look back finds nearly all of them.
struct FHide
{
    TArray<FVector> P,N;
    TArray<int32> Faces;
    TArray<FColor> C;
    TArray<FVector2D> UV;
    TArray<FProcMeshTangent> T;

    void Corner(const Song::Corner& In)
    {
        const FVector At(In.At.X,In.At.Y,In.At.Z), Out(In.Normal.X,In.Normal.Y,In.Normal.Z);
        const FColor Tone=FLinearColor(In.Colour.X,In.Colour.Y,In.Colour.Z,1.f).ToFColor(false);
        for (int32 I=P.Num()-1; I>=FMath::Max(0,P.Num()-60); --I)
            if (C[I]==Tone && P[I].Equals(At,1e-5) && N[I].Equals(Out,1e-4)) { Faces.Add(I); return; }
        Faces.Add(P.Num());
        P.Add(At);
        N.Add(Out);
        C.Add(Tone);
        UV.Add(FVector2D(At.X,At.Y)*.05);
        T.Add(FProcMeshTangent(FVector::CrossProduct(FVector::RightVector,Out).GetSafeNormal(),false));
    }
    void operator()(const Song::Corner& A,const Song::Corner& B,const Song::Corner& D)
    {
        Corner(A); Corner(B); Corner(D);
    }
    void Build(UProceduralMeshComponent& Mesh,int32 Section,UMaterialInterface* Finish) const
    {
        Mesh.CreateMeshSection(Section,P,Faces,N,UV,C,T,false);
        Mesh.SetMaterial(Section,Finish);
    }
};

constexpr double SightLimit=6000.;             // birds are not drawn beyond this
constexpr float BodyTrim=-18.f;             // trims the standing body for flight
const FVector WingRoot(Song::Shoulder.X,Song::Shoulder.Y,Song::Shoulder.Z);
}

void FValeNature::Start(AValeWorld& InWorld)
{
    World=&InWorld;
    Random.Initialize(InWorld.State().Seed^0x2F6E1);
    Trees.Reset();
    Buildings.Reset();
    for (TActorIterator<AActor> It(InWorld.GetWorld()); It; ++It)
    {
        const bool bKit=It->ActorHasTag(TEXT("Vale.Generated.Hamlet"));
        if (!bKit && !It->Tags.ContainsByPredicate([](FName T){ return T.ToString().StartsWith(TEXT("Vale.Standard.")); })) continue;
        FVector Middle,Half;
        It->GetActorBounds(false,Middle,Half);
        if (!bKit) { Trees.Add(FVector(Middle.X,Middle.Y,Middle.Z+Half.Z*.35)); continue; }
        const auto* Kit=Cast<UStaticMeshComponent>(It->GetRootComponent());
        // Smoke, lamps and small props do not keep a bird away.
        if (!Kit || Half.X>3000. || Half.Y>3000. || Half.Z<90. || FMath::Max(Half.X,Half.Y)<150.) continue;
        Buildings.Add(FBox2D(FVector2D(Middle-Half),FVector2D(Middle+Half)).ExpandBy(420.));
    }
    const double Began=FPlatformTime::Seconds();
    const int32 Learned=LearnVoices();
    const double Took=(FPlatformTime::Seconds()-Began)*1000.;
    BuildFinches();
    SongTimer=.4f;
    OwlAt=Random.FRandRange(12.f,40.f);
    for (FSinger& One:Choir) One.Next=Random.FRandRange(1.f,7.f);
    UE_LOG(LogTemp,Display,TEXT("VALE_NATURE voices %d birds %d trees %d buildings %d, learned in %.1f ms"),
        Learned,bFinches?Finches:0,Trees.Num(),Buildings.Num(),Took);
#if !UE_BUILD_SHIPPING
    bNarrate=FParse::Param(FCommandLine::Get(),TEXT("ValeNature"));
#endif
}

void FValeNature::BuildFinches()
{
    // A plain material that already covers cloth in the kit. It multiplies the vertex colour.
    auto* Finish=LoadObject<UMaterialInterface>(nullptr,TEXT("/Game/Vale/Hamlet/Finishes/M_WF_Cloth.M_WF_Cloth"));
    if (!Finish) Finish=LoadObject<UMaterialInterface>(nullptr,TEXT("/Game/Vale/Hamlet/Finishes/M_WF_Lime.M_WF_Lime"));
    if (!Finish) return;
    FHide Bodies[2][2], Open[2][2];
    for (int32 Cock=0; Cock<2; ++Cock)
        for (int32 K=0; K<2; ++K)
        {
            Song::Body(Cock>0,K>0,Bodies[Cock][K]);
            Song::Wing(Cock>0,K?-1:1,Open[Cock][K]);
        }
    auto Add=[this]()
    {
        auto* Mesh=NewObject<UProceduralMeshComponent>(World);
        Mesh->SetMobility(EComponentMobility::Movable);
        Mesh->SetCollisionEnabled(ECollisionEnabled::NoCollision);
        Mesh->SetGenerateOverlapEvents(false);
        Mesh->SetCanEverAffectNavigation(false);
        Mesh->SetCullDistance(float(SightLimit));
        Mesh->SetVisibility(false);
        return Mesh;
    };
    for (int32 I=0; I<Finches; ++I)
    {
        FFinch& Bird=Birds[I];
        const int32 Cock=I%2==0;
        const float Size=Random.FRandRange(.94f,1.05f);
        auto* Body=Add();
        Body->SetWorldScale3D(FVector(Size));
        Body->RegisterComponent();
        Bodies[Cock][0].Build(*Body,0,Finish);
        Bodies[Cock][1].Build(*Body,1,Finish);
        Body->SetMeshSectionVisible(1,false);
        Bird.Body=Body;
        for (int32 K=0; K<2; ++K)
        {
            auto* Wing=Add();
            Wing->SetCastShadow(false);
            Wing->SetupAttachment(Body);
            Wing->SetRelativeLocation(FVector(WingRoot.X,K?-WingRoot.Y:WingRoot.Y,WingRoot.Z));
            Wing->RegisterComponent();
            Open[Cock][K].Build(*Wing,0,Finish);
            Bird.Wings[K]=Wing;
        }
    }
    Groups[0].First=0;
    Groups[0].Count=5;
    Groups[1].First=5;
    Groups[1].Count=Finches-5;
    Groups[1].Rest=9.f;
    bFinches=true;
}

void FValeNature::Stop()
{
    for (FFinch& Bird:Birds) Bird=FFinch();
    for (FCharm& Charm:Groups) Charm=FCharm();
    for (FSinger& One:Choir) One=FSinger();
    for (FCricket& One:Bed) One=FCricket();
    Trees.Reset();
    Buildings.Reset();
    bFinches=false;
    World=nullptr;
}

void FValeNature::Update(float Seconds)
{
    if (!World || Seconds<=0.f || !World->Player.IsValid() || !World->Player->GetPawn()) return;
    Clock+=Seconds;
    Hush=FMath::Max(0.f,Hush-Seconds);
    SongTimer-=Seconds;
    if (SongTimer<=0.f)
    {
        SongTimer=.25f;
        Sing(.25f);
    }
    if (bFinches) Flit(FMath::Min(Seconds,.1f));
}

// ---- Voices

void FValeNature::Call(int32 Voice,int32 Take,const FVector& At,float Gain,float Pitch,float Reach)
{
    UWorld* Scene=World->GetWorld();
    const TArray<int16>& Samples=Recording(Voice,Take);
    // Without a device a component never finishes, so it would never be freed.
    if (!Scene->GetAudioDeviceRaw() || !Scene->AllowAudioPlayback() || Scene->IsPaused() || Samples.IsEmpty() || Gain<.002f) return;
    auto* Source=NewObject<UAudioComponent>(World);
    Source->bAutoDestroy=true;
    Source->bAutoActivate=false;
    Source->bStopWhenOwnerDestroyed=true;
    Source->bOverrideAttenuation=true;
    FSoundAttenuationSettings Fall;
    Fall.bSpatialize=true;
    Fall.AttenuationShapeExtents=FVector(214.,0.,0.);
    Fall.FalloffDistance=Reach;
    Fall.bAttenuateWithLPF=true;
    Fall.LPFRadiusMin=Reach*.3f;
    Fall.LPFRadiusMax=Reach;
    Fall.LPFFrequencyAtMax=3400.f;
    // No occlusion. A trace for every cricket would buy very little, and the
    // caller already fades these voices under a roof.
    Source->SetAttenuationOverrides(Fall);
    auto* Wave=NewObject<USoundWaveProcedural>(Source);
    Wave->SetSampleRate(Song::Rate);
    Wave->NumChannels=1;
    Wave->Duration=float(Samples.Num())/Song::Rate;
    Wave->QueueAudio(reinterpret_cast<const uint8*>(Samples.GetData()),Samples.Num()*sizeof(int16));
    Source->SetSound(Wave);
    Source->SetWorldLocation(At);
    Source->SetVolumeMultiplier(Gain);
    Source->SetPitchMultiplier(Pitch);
    Source->RegisterComponent();
    Source->Play();
    FTimerHandle Timeout;
    Scene->GetTimerManager().SetTimer(Timeout,FTimerDelegate::CreateWeakLambda(Source,[Source]{Source->Stop();}),
        Wave->Duration/Pitch+.12f,false);
#if !UE_BUILD_SHIPPING
    if (bNarrate)
        UE_LOG(LogTemp,Display,TEXT("VALE_NATURE %s %d gain %.3f pitch %.3f at %s"),
            ANSI_TO_TCHAR(Song::Voices[Voice]),Take,Gain,Pitch,*At.ToCompactString());
#endif
}

bool FValeNature::PerchFor(FSinger& One,const FVector& Ear)
{
    // A few standing trees near the lanes make good song posts. Elsewhere
    // the bird is somewhere in the wood around the visitor.
    const int32 First=Trees.Num()?Random.RandRange(0,Trees.Num()-1):0;
    for (int32 I=0; I<Trees.Num(); ++I)
    {
        const FVector& Tree=Trees[(First+I)%Trees.Num()];
        const double D=FVector::DistSquared2D(Tree,Ear);
        if (D<FMath::Square(850.) || D>FMath::Square(4300.) || Random.FRand()<.35f) continue;
        bool bTaken=false;
        for (const FSinger& Other:Choir)
            bTaken|=&Other!=&One && Other.Phrases>0 && FVector::DistSquared2D(Other.Perch,Tree)<FMath::Square(700.);
        if (bTaken) continue;
        One.Perch=Tree;
        return true;
    }
    One.Perch=Ear+Around(Random,1500.,3900.)+FVector(0,0,Random.FRandRange(420.f,900.f));
    return true;
}

void FValeNature::Sing(float Dt)
{
    const FValeState& S=World->State();
    const FVector Ear=World->Player->GetPawn()->GetActorLocation();
    const float Open=(1.f-World->ShelterMix)*(1.f-World->ChamberMix);
    const float Dry=1.f-FMath::SmoothStep(.14f,.35f,S.Rain);
    const auto* Water=UWaterSubsystem::GetWaterSubsystem(World->GetWorld());
    const bool bDived=Water && Water->GetCameraUnderwaterDepth()>2.f;
    const float Free=Open<.3f || bDived?0.f:Open;
    const float Day=Chorus(S.Hour)*Spring(S.Day)*Dry*Free*FMath::SmoothStep(-4.f,5.f,S.TemperatureC);
    if (Day>.03f && Hush<=0.f)
    {
        const int32 Voices=Day>.55f?3:Day>.24f?2:1;
        for (int32 I=0; I<Singers; ++I)
        {
            FSinger& One=Choir[I];
            One.Next-=Dt;
            if (One.Next>0.f) continue;
            if (I>=Voices) { One.Phrases=0; continue; }
            if (One.Phrases<=0 || FVector::DistSquared2D(One.Perch,Ear)>FMath::Square(5200.))
            {
                // A slow song belongs to the ends of the day.
                const bool bEdge=S.Hour<8.6f || S.Hour>17.f;
                One.Voice=I==0 && bEdge ? Blackbird : (Random.FRand()<.5f)==(I==1) ? Tit : Finch;
                One.Phrases=Random.RandRange(3,7);
                PerchFor(One,Ear);
            }
            One.Take=(One.Take+Random.RandRange(1,MostTakes-1))%Song::Takes[One.Voice];
            const float Gain=One.Voice==Blackbird?.135f:One.Voice==Finch?.088f:.08f;
            const float Pitch=Random.FRandRange(.972f,1.028f);
            Call(One.Voice,One.Take,One.Perch,Gain*Free*(.55f+.45f*Dry),Pitch,One.Voice==Blackbird?7400.f:5900.f);
            --One.Phrases;
            const float Length=Recording(One.Voice,One.Take).Num()/(Song::Rate*Pitch);
            // Denser when many sing. A new perch takes a longer break.
            One.Next=Length+Random.FRandRange(1.6f,4.6f)/FMath::Clamp(Day,.2f,1.f)+(One.Phrases?0.f:Random.FRandRange(3.f,9.f));
        }
    }

    const float Dark=1.f-FMath::SmoothStep(.12f,.42f,S.Daylight);
    const float Warm=FMath::SmoothStep(7.5f,12.f,S.TemperatureC);
    const float Night=Dark*Warm*Free*(1.f-FMath::SmoothStep(.05f,.2f,S.Rain))*(1.f-.6f*FMath::SmoothStep(.4f,.8f,S.Wetness));
    if (Night>.06f && Hush<=0.f)
        for (FCricket& One:Bed)
        {
            const double D=FVector::DistSquared2D(One.At,Ear);
            One.Next-=Dt;
            if (!One.bPlaced || D>FMath::Square(1700.))
            {
                // Listen for grass before placing one. Stone, bare earth and
                // wet banks stay silent, so the bed follows the meadow.
                const FVector Try=Ear+Around(Random,420.,1250.);
                FLinearColor Layer;
                One.bPlaced=Tread(Try,Layer) && Layer.R<.32f && Layer.B<.36f && Layer.A<.45f && Layer.G<.72f;
                One.At=Try-FVector(0,0,70.);
                One.Next=Random.FRandRange(.1f,1.9f);
                One.Take=Random.RandRange(0,Song::Takes[Cricket]-1);
                One.Pitch=Random.FRandRange(.955f,1.045f);
                continue;
            }
            // One stops when it feels a step close by.
            if (D<FMath::Square(210.)) { One.Next=FMath::Max(One.Next,Random.FRandRange(4.f,8.f)); continue; }
            if (One.Next>0.f) continue;
            Call(Cricket,One.Take,One.At,.036f*Night,One.Pitch,1900.f);
            One.Next=Recording(Cricket,One.Take).Num()/(Song::Rate*One.Pitch)+Random.FRandRange(.12f,.5f)+
                (Random.FRand()<.12f?Random.FRandRange(2.f,6.f):0.f);
        }

    if (S.Daylight<.12f && Dry>.5f && Free>0.f)
    {
        OwlAt-=Dt;
        if (OwlAt<=0.f)
        {
            // From the nearest wood that has its own sound bed.
            FVector Wood=Ear+Around(Random,5200.,8200.);
            double Best=FMath::Square(14000.);
            for (const auto& Sound:World->Beds)
            {
                if (Sound.Kind!=TEXT("Forest") || !Sound.Voice.IsValid()) continue;
                const FVector At=Sound.Voice->GetComponentLocation();
                const double D=FVector::DistSquared2D(At,Ear);
                if (D<Best && D>FMath::Square(1800.)) { Best=D; Wood=At+Around(Random,0.,900.); }
            }
            Wood.Z+=800.;
            Call(Owl,0,Wood,.21f*Free*Dry,Random.FRandRange(.96f,1.035f),17500.f);
            OwlAt=Random.FRandRange(48.f,130.f);
        }
    }
}

// ---- Finches

// Red is trodden or tilled ground, green litter, blue bare stone and alpha a wet bank.
bool FValeNature::Tread(const FVector& At,FLinearColor& Layer) const
{
    if (!World->StepSurvey) return false;
    const auto Image=World->StepSurvey->GetCPUCopy();
    if (!Image || Image->SizeX<=0 || Image->SizeY<=0) return false;
    const int32 X=FMath::RoundToInt(At.X*.01)+Image->SizeX/2, Y=FMath::RoundToInt(At.Y*.01)+Image->SizeY/2;
    if (X<0 || Y<0 || X>=Image->SizeX || Y>=Image->SizeY) return false;
    Layer=Image->GetOnePixelLinear(X,Y);
    return true;
}

bool FValeNature::Ground(const FVector& At,double Above,FVector& Hit,FVector& Normal) const
{
    FHitResult Found;
    FCollisionQueryParams Query(SCENE_QUERY_STAT(ValeFinch),false,World);
    Query.AddIgnoredActor(World->Player->GetPawn());
    if (!World->GetWorld()->LineTraceSingleByChannel(Found,At+FVector(0,0,Above),At-FVector(0,0,1500.),ECC_Visibility,Query))
        return false;
    // A roof, wall, boulder or cart in the way rules the place out.
    if (Found.ImpactNormal.Z<.9 || !Cast<ALandscapeProxy>(Found.GetActor())) return false;
    Hit=Found.ImpactPoint;
    Normal=Found.ImpactNormal;
    return true;
}

bool FValeNature::FindGround(const FVector& About,double Near,double Far,const FVector* Away,
    const FVector& Eye,const FVector& View,const FVector& Visitor,bool bUnseen,FVector& Place)
{
    // Long grass would hide a bird this small, so they feed on worn lanes.
    // Read the ground image first and trace one winner.
    float Best=0.f;
    FVector Pick=FVector::ZeroVector;
    for (int32 I=0; I<26; ++I)
    {
        const FVector Try=About+Around(Random,Near,Far);
        const double Range=FVector::Dist2D(Try,Visitor);
        if (Range<1250. || Range>5300.) continue;
        if (Away && ((Try-About)|*Away)<0.) continue;
        if (bUnseen && Range<4100. &&
            (Try-Eye).GetSafeNormal2D().Dot(View.GetSafeNormal2D())>.42) continue;
        FLinearColor Layer;
        if (!Tread(Try,Layer) || Layer.R<.45f || Layer.A>.38f || Layer.B>.6f) continue;
        const float Score=Layer.R+Random.FRand()*.2f;
        if (Score<=Best) continue;
        // Open soil on every side is a field with a crop standing on it.
        int32 Tilled=0;
        for (const FVector& Step:{FVector(350,0,0),FVector(-350,0,0),FVector(0,350,0),FVector(0,-350,0)})
            Tilled+=Tread(Try+Step,Layer) && Layer.R>.5f;
        if (Tilled>3) continue;
        const FVector2D Flat(Try);
        if (Buildings.ContainsByPredicate([&](const FBox2D& Wall){ return Wall.IsInside(Flat); })) continue;
        Best=Score;
        Pick=Try;
    }
    if (Pick.IsZero()) return false;
    for (int32 I=0; I<World->Folk(); ++I)
        if (FVector::DistSquared2D(World->PersonAt(I),Pick)<FMath::Square(1000.)) return false;
    FVector Normal;
    if (!Ground(Pick,1100.,Place,Normal)) return false;
    const auto Pool=ValeWater::At(World->GetWorld(),Place);
    return !Pool.Wet || Pool.Surface<Place.Z-12.;
}

// The barest of a few spots, so nobody lands in the verge.
FVector FValeNature::Scatter(const FVector& Centre,double Reach)
{
    FVector Best=Centre;
    float Bare=-1.f;
    for (int32 I=0; I<4; ++I)
    {
        const FVector Try=Centre+Around(Random,0.,Reach);
        FLinearColor Layer;
        if (!Tread(Try,Layer) || Layer.R<=Bare+.08f) continue;
        Bare=Layer.R;
        Best=Try;
    }
    return Best;
}

void FValeNature::Stand(FFinch& Bird,const FVector& At,const FVector& Normal)
{
    Bird.Act=EAct::Ground;
    Bird.Foot=Bird.Anchor=At;
    Bird.Normal=Normal;
    Bird.Pause=Random.FRandRange(.15f,1.4f);
    Bird.Hop=Bird.Peck=-1.f;
    Bird.Hops=Bird.Pecks=0;
    Bird.Tilt=0.f;
    if (auto* Body=Bird.Body.Get())
    {
        Body->SetMeshSectionVisible(0,true);
        Body->SetMeshSectionVisible(1,false);
        Body->SetWorldLocationAndRotation(At,FRotator(0.,Bird.Heading,0.));
        Body->SetVisibility(true);
    }
    for (auto& Wing:Bird.Wings) if (Wing.IsValid()) Wing->SetVisibility(false);
}

void FValeNature::Hide(FFinch& Bird)
{
    Bird.Act=EAct::Away;
    if (Bird.Body.IsValid()) Bird.Body->SetVisibility(false);
    for (auto& Wing:Bird.Wings) if (Wing.IsValid()) Wing->SetVisibility(false);
}

void FValeNature::Settle(FCharm& Charm,const FVector& Eye,const FVector& View,const FVector& Visitor,float Pace)
{
    // Somebody on the move meets them ahead, far enough off to go unnoticed.
    const bool bAhead=Pace>90.f && Random.FRand()<.7f;
    FVector Centre;
    const FVector About=bAhead?Visitor+View.GetSafeNormal2D()*4700.:Visitor;
    if (!FindGround(About,bAhead?0.:1300.,bAhead?1000.:4600.,nullptr,Eye,View,Visitor,true,Centre)) return;
    int32 Placed=0;
    for (int32 I=0; I<Charm.Count; ++I)
    {
        FFinch& Bird=Birds[Charm.First+I];
        FVector At,Normal;
        if (!Ground(Scatter(Centre,I?230.:40.),300.,At,Normal) || FMath::Abs(At.Z-Centre.Z)>90.) { Hide(Bird); continue; }
        Bird.Heading=Random.FRandRange(-180.f,180.f);
        Stand(Bird,At,Normal);
        ++Placed;
    }
    if (!Placed) return;
    Charm.Centre=Centre;
    Charm.bOut=true;
#if !UE_BUILD_SHIPPING
    if (bNarrate)
        UE_LOG(LogTemp,Display,TEXT("VALE_NATURE finches %d feeding at %s, %.1f m away"),Placed,*Centre.ToCompactString(),
            FVector::Dist2D(Centre,Visitor)*.01);
#endif
}

void FValeNature::Launch(FFinch& Bird,const FVector& To,const FVector& Normal)
{
    const FVector Along=To-Bird.Foot;
    const double Flat=Along.Size2D();
    const FVector Way=Along.GetSafeNormal2D();
    const FVector Side(-Way.Y,Way.X,0.);
    const double Height=Random.FRandRange(170.f,330.f)+Flat*.06;
    Bird.Path[0]=Bird.Foot;
    Bird.Path[1]=Bird.Foot+Way*(Flat*.22)+Side*Random.FRandRange(-160.f,160.f)+FVector(0,0,Height);
    Bird.Path[2]=To-Way*(Flat*.26)+Side*Random.FRandRange(-190.f,190.f)+FVector(0,0,Bird.bGone?0.:Height*.9);
    Bird.Path[3]=To;
    Bird.Landing=Normal;
    Bird.Time=0.f;
    Bird.Span=float(Flat/Random.FRandRange(790.f,940.f))+.45f;
    Bird.Beat=Random.FRand();
    Bird.Tilt=0.f;
}

void FValeNature::Flush(FCharm& Charm,const FVector& Source,const TCHAR* Cause)
{
    if (!Charm.bOut) return;
    // Birds already on the wing finish that flight first.
    bool bFeeding=false;
    for (int32 I=0; I<Charm.Count; ++I) bFeeding|=Birds[Charm.First+I].Act==EAct::Ground;
    if (!bFeeding) return;
    const APlayerController* PC=World->Player.Get();
    const FVector Visitor=PC->GetPawn()->GetActorLocation();
    const FVector Eye=PC->PlayerCameraManager?PC->PlayerCameraManager->GetCameraLocation():Visitor;
    const FVector Away=(Charm.Centre-Source).GetSafeNormal2D();
    const FValeState& S=World->State();
    FVector Next;
    // Bad light or weather sends them to roost instead of to the next lane.
    bool bAgain=S.Rain<.25f && S.Daylight>.25f;
    if (bAgain)
    {
        bAgain=false;
        for (int32 I=0; I<3 && !bAgain; ++I)
            bAgain=FindGround(Charm.Centre,1700.,3900.,&Away,Eye,FVector::ForwardVector,Visitor,false,Next);
    }
    if (!bAgain) Next=Charm.Centre+Away.RotateAngleAxis(Random.FRandRange(-35.f,35.f),FVector::UpVector)*5200.+FVector(0,0,1100.);
    int32 Up=0;
    for (int32 I=0; I<Charm.Count; ++I)
    {
        FFinch& Bird=Birds[Charm.First+I];
        if (Bird.Act!=EAct::Ground) continue;
        FVector To=Scatter(Next,I?230.:50.),Normal=FVector::UpVector;
        Bird.bGone=!bAgain;
        if (bAgain)
        {
            FVector Hit;
            if (Ground(To,300.,Hit,Normal) && FMath::Abs(Hit.Z-Next.Z)<90.) To=Hit;
            else To=Next;
        }
        else To+=FVector(0,0,Random.FRandRange(-150.f,250.f));
        Launch(Bird,To,Normal);
        // The nearest one breaks first and the rest follow within a third of a second.
        Bird.Wait=FMath::Clamp(float(FVector::Dist2D(Bird.Foot,Source)-FVector::Dist2D(Charm.Centre,Source))*.0008f+.12f,0.f,.3f)+
            Random.FRandRange(0.f,.1f);
        Bird.Act=EAct::Leaving;
        ++Up;
    }
    Charm.Centre=Next;
    if (!bAgain)
    {
        Charm.bOut=false;
        Charm.Rest=Random.FRandRange(14.f,40.f);
    }
#if !UE_BUILD_SHIPPING
    if (Up) UE_LOG(LogTemp,Display,TEXT("VALE_NATURE finches flushed %d by %s, %s"),Up,Cause,bAgain?TEXT("new ground"):TEXT("gone"));
#else
    (void)Up;
    (void)Cause;
#endif
}

void FValeNature::Startle(const FVector& Source,float Reach)
{
    if (!World || !World->Player.IsValid() || !World->Player->GetPawn()) return;
    // Everything holds its breath for a moment after the stroke.
    if (FVector::DistSquared(Source,World->Player->GetPawn()->GetActorLocation())<FMath::Square(double(Reach))) Hush=4.5f;
    if (!bFinches) return;
    for (FCharm& Charm:Groups)
        if (Charm.bOut && FVector::DistSquared2D(Charm.Centre,Source)<FMath::Square(double(Reach))) Flush(Charm,Source,TEXT("bell"));
}

void FValeNature::Forage(FFinch& Bird,float Dt)
{
    auto* Body=Bird.Body.Get();
    if (!Body) return;
    float Dip=0.f;
    double Lift=0.;
    if (Bird.Hop>=0.f)
    {
        Bird.Hop+=Dt/.135f;
        const float T=FMath::Min(Bird.Hop,1.f);
        Bird.Foot=FMath::Lerp(Bird.HopFrom,Bird.HopTo,T);
        Lift=12.4*T*(1.f-T);
        Dip=-9.f*FMath::Sin(T*2.f*UE_PI);
        if (Bird.Hop>=1.f)
        {
            Bird.Hop=-1.f;
            Bird.Foot=Bird.HopTo;
            Bird.Pause=--Bird.Hops>0?Random.FRandRange(.03f,.12f):Random.FRandRange(.25f,1.1f);
        }
    }
    else if (Bird.Peck>=0.f)
    {
        Bird.Peck+=Dt/.26f;
        const float T=FMath::Min(Bird.Peck,1.f);
        Dip=-50.f*FMath::Square(FMath::Sin(T*UE_PI));
        if (Bird.Peck>=1.f)
        {
            Bird.Peck=-1.f;
            Bird.Pause=--Bird.Pecks>0?Random.FRandRange(.04f,.16f):Random.FRandRange(.3f,1.5f);
        }
    }
    else
    {
        Bird.Pause-=Dt;
        if (Bird.Pause>0.f) return;
        const float Choice=Bird.Hops>0?0.f:Bird.Pecks>0?.5f:Random.FRand();
        if (Choice<.42f)
        {
            if (Bird.Hops<=0)
            {
                Bird.Hops=Random.RandRange(1,5);
                Bird.Heading+=Random.FRandRange(-60.f,60.f);
            }
            // Stay with the others and on the patch of ground that was checked.
            const FVector Out=Bird.Foot-Bird.Anchor;
            if (Out.SizeSquared2D()>FMath::Square(85.)) Bird.Heading=float(FMath::RadiansToDegrees(FMath::Atan2(-Out.Y,-Out.X)));
            Bird.HopFrom=Bird.Foot;
            FVector To=Bird.Foot+FRotator(0.,Bird.Heading,0.).Vector()*Random.FRandRange(6.f,13.f);
            const FVector D=To-Bird.Anchor;
            To.Z=Bird.Anchor.Z-(Bird.Normal.X*D.X+Bird.Normal.Y*D.Y)/Bird.Normal.Z;
            Bird.HopTo=To;
            Bird.Hop=0.f;
        }
        else if (Choice<.8f)
        {
            if (Bird.Pecks<=0) Bird.Pecks=Random.RandRange(1,4);
            Bird.Peck=0.f;
        }
        else
        {
            // A quick look around. Small birds turn in jerks.
            Bird.Heading+=Random.FRandRange(-48.f,48.f);
            Bird.Pause=Random.FRandRange(.2f,1.3f);
        }
    }
    Body->SetWorldLocationAndRotation(Bird.Foot+FVector(0,0,Lift),FRotator(Dip,Bird.Heading,0.f));
}

void FValeNature::Fly(FFinch& Bird,float Dt)
{
    auto* Body=Bird.Body.Get();
    if (!Body) return;
    if (Bird.Act==EAct::Leaving)
    {
        Bird.Wait-=Dt;
        if (Bird.Wait>0.f) return;
        Bird.Act=EAct::Flight;
        Body->SetMeshSectionVisible(0,false);
        Body->SetMeshSectionVisible(1,true);
        for (auto& Wing:Bird.Wings) if (Wing.IsValid()) Wing->SetVisibility(true);
    }
    Bird.Time+=Dt;
    // The first few beats gather speed.
    const float U=FMath::Min((Bird.Time-.15f*(1.f-FMath::Exp(-Bird.Time/.15f)))/Bird.Span,1.f);
    if (U>=1.f)
    {
        Bird.Foot=Bird.Path[3];
        if (Bird.bGone) Hide(Bird);
        else Stand(Bird,Bird.Path[3],Bird.Landing);
        return;
    }
    const double Late=1.-FMath::Pow(1.-double(U),1.42), Left=1.-Late;
    const FVector* P=Bird.Path;
    FVector At=P[0]*(Left*Left*Left)+P[1]*(3.*Left*Left*Late)+P[2]*(3.*Left*Late*Late)+P[3]*(Late*Late*Late);
    const FVector Along=(P[1]-P[0])*(Left*Left)+(P[2]-P[1])*(2.*Left*Late)+(P[3]-P[2])*(Late*Late);
    // Bursts of beats with the wings closed between them, so the line rises
    // and sinks. Take-off and landing beat all the way through.
    const float Cruise=FMath::SmoothStep(.16f,.3f,U)*(1.f-FMath::SmoothStep(.7f,.84f,U));
    const float Wave=FMath::Sin(Bird.Time*11.5f+Bird.Beat*6.28f);
    const float Closed=Cruise*FMath::SmoothStep(.05f,.55f,Wave);
    At.Z+=24.*Cruise*FMath::Sin(Bird.Time*11.5f+Bird.Beat*6.28f-.9f);
    const float Flare=FMath::SmoothStep(.86f,.97f,U);
    const FRotator Course=Along.Rotation();
    const float Pitch=FMath::Lerp(FMath::Clamp(float(Course.Pitch),-32.f,46.f)+BodyTrim,24.f,Flare);
    Bird.Tilt=FMath::FInterpTo(Bird.Tilt,Pitch,Dt,14.f);
    Bird.Heading=float(Course.Yaw);
    Body->SetWorldLocationAndRotation(At,FRotator(Bird.Tilt,Bird.Heading,0.f));
    const float Beat=FMath::Sin((Bird.Time*11.3f+Bird.Beat)*2.f*UE_PI);
    const float Raise=(12.f+58.f*Beat)*(1.f-Closed);
    for (int32 K=0; K<2; ++K)
        if (auto* Wing=Bird.Wings[K].Get())
        {
            // Positive roll drops the right wing in Unreal, so mirror the sign.
            const FRotator Turn(4.f-9.f*Beat,(K?-1.f:1.f)*52.f*Closed,(K?1.f:-1.f)*Raise);
            Wing->SetRelativeRotation(Turn);
            Wing->SetRelativeScale3D(FVector(1.,1.-.52*Closed,1.));
        }
}

void FValeNature::Flit(float Dt)
{
    const APlayerController* PC=World->Player.Get();
    const APawn* Pawn=PC->GetPawn();
    const FVector Visitor=Pawn->GetActorLocation();
    const FVector Eye=PC->PlayerCameraManager?PC->PlayerCameraManager->GetCameraLocation():Visitor;
    const FVector View=PC->PlayerCameraManager?PC->PlayerCameraManager->GetCameraRotation().Vector():Pawn->GetActorForwardVector();
    const float Pace=float(Pawn->GetVelocity().Size2D());
    ScareTimer-=Dt;
    const bool bLook=ScareTimer<=0.f;
    if (bLook) ScareTimer=.2f;
    const FValeState& S=World->State();
    const bool bFair=S.Rain<.2f && S.Daylight>.32f;
    for (FCharm& Charm:Groups)
    {
        if (!Charm.bOut)
        {
            Charm.Rest-=Dt;
            bool bBusy=false;
            for (int32 I=0; I<Charm.Count; ++I)
            {
                const FFinch& Bird=Birds[Charm.First+I];
                bBusy|=Bird.Act!=EAct::Away;
                if (Bird.Act!=EAct::Ground) continue;
                // A straggler came down after the others left. The next look finds it.
                Charm.bOut=true;
                Charm.Centre=Bird.Foot;
            }
            if (!bBusy && Charm.Rest<=0.f && bFair)
            {
                Charm.Rest=.35f;
                Settle(Charm,Eye,View,Visitor,Pace);
            }
        }
        else if (bLook)
        {
            const double Range=FVector::DistSquared2D(Charm.Centre,Visitor);
            if (Range>FMath::Square(SightLimit+700.))
            {
                // Out of sight. Look for a new place around the visitor.
                for (int32 I=0; I<Charm.Count; ++I) Hide(Birds[Charm.First+I]);
                Charm.bOut=false;
                Charm.Rest=Random.FRandRange(1.f,5.f);
                continue;
            }
            const TCHAR* Cause=nullptr;
            FVector Source=Visitor;
            const float Wary=520.f+180.f*FMath::Clamp(Pace/650.f,0.f,1.f);
            for (int32 I=0; I<Charm.Count && !Cause; ++I)
            {
                const FFinch& Bird=Birds[Charm.First+I];
                if (Bird.Act!=EAct::Ground) continue;
                if (FVector::DistSquared2D(Bird.Foot,Visitor)<FMath::Square(Wary)) Cause=TEXT("visitor");
                for (int32 K=0; K<World->Folk() && !Cause; ++K)
                {
                    const FVector Near=World->PersonAt(K);
                    if (Near.IsZero()) continue; // nobody standing there yet
                    if (FVector::DistSquared2D(Bird.Foot,Near)>=FMath::Square(500.)) continue;
                    Cause=K<FValeVillage::FirstPerson?TEXT("resident"):TEXT("neighbour");
                    Source=Near;
                }
            }
            if (!Cause && !bFair) { Cause=S.Rain>=.2f?TEXT("rain"):TEXT("dusk"); Source=Charm.Centre-View.GetSafeNormal2D()*600.; }
            if (Cause) Flush(Charm,Source,Cause);
        }
        for (int32 I=0; I<Charm.Count; ++I)
        {
            FFinch& Bird=Birds[Charm.First+I];
            if (Bird.Act==EAct::Ground) Forage(Bird,Dt);
            else if (Bird.Act!=EAct::Away) Fly(Bird,Dt);
        }
    }
}
