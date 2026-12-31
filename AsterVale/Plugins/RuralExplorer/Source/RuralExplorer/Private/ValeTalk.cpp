#include "ValeWorld.h"
#include "ValeResidentMesh.h"
#include "ValeResidentRushes.h"

#include "Components/SkeletalMeshComponent.h"
#include "Engine/World.h"
#include "GameFramework/Pawn.h"
#include "GameFramework/PlayerController.h"

#if !UE_BUILD_SHIPPING
#include "ExplorerViewport.h"
#include "Camera/PlayerCameraManager.h"
#include "Components/CapsuleComponent.h"
#include "GameFramework/Character.h"
#include "GameFramework/CharacterMovementComponent.h"
#include "Kismet/KismetSystemLibrary.h"
#include "Misc/CommandLine.h"
#include "UnrealClient.h"

namespace Explorer::Conversation
{
    bool MindForCheck(const FString* Words, FString& OutLine, FString& OutVoice);
}
#endif

// Everything a visitor can hear, ask or be told. Movement stays in
// ValePeople.cpp and ValeVillage.cpp.

FVector AValeWorld::ResidentAt(int32 Index) const
{
    return Walkers.IsValidIndex(Index) && Walkers[Index].Mesh.IsValid() ?
        Walkers[Index].Mesh->GetComponentLocation() : FVector::ZeroVector;
}

double FValeParley::Reach(const AValeWorld& World, int32 Person, double Limit)
{
    // Distance to a head the visitor could speak to, or -1.
    if (!World.Player.IsValid() || !World.Player->GetPawn() || Person<0) return -1.;
    const int32 Local=Person-FValeVillage::FirstPerson;
    if (Local>=0)
    {
        if (Local>=World.Village.Num() || !World.Village.At(Local).bPresent || World.Village.At(Local).bAsleep) return -1.;
    }
    else if (!World.Walkers.IsValidIndex(Person) || !World.Walkers[Person].Mesh.IsValid() ||
             CastChecked<UValeResidentMesh>(World.Walkers[Person].Mesh.Get())->Asleep()) return -1.;
    const APawn* Pawn=World.Player->GetPawn();
    const FVector Here=Pawn->GetPawnViewLocation();
    const FVector Head=World.PersonAt(Person)+FVector(0,0,146);
    const FVector D=Head-Here;
    if (D.Size()>=Limit || D.GetSafeNormal2D().Dot(World.Player->GetControlRotation().Vector())<-.26) return -1.;
    const FCollisionQueryParams Query(SCENE_QUERY_STAT(ValeTalk),false,Pawn);
    return World.GetWorld()->LineTraceTestByChannel(Here,Head,ECC_Visibility,Query) ? -1. : D.Size();
}

bool FValeParley::InReach(const AValeWorld& World, int32 Person)
{
    return Reach(World,Person,315.)>=0.;
}

int32 AValeWorld::NearbyPerson() const
{
    int32 Found=INDEX_NONE;
    double Best=315.;
    for (int32 I=0; I<Folk(); ++I)
    {
        const double Distance=FValeParley::Reach(*this,I,Best);
        if (Distance<0.) continue;
        Best=Distance;
        Found=I;
    }
    return Found;
}

int32 AValeWorld::Nearby() const
{
    // A resident with goods and memories of their own. Yields to a neighbour
    // who is standing closer.
    const int32 At=NearbyPerson();
    return State().People.IsValidIndex(At) ? At : INDEX_NONE;
}

FText AValeWorld::Hint() const
{
    if (!Reply.IsEmpty()) return FText::FromString(Reply);
    // Stay audible at conversational distance. E, X and T remain live, and
    // a deliberate interaction immediately takes precedence over the exchange.
    if (!MarketCaption.IsEmpty() && TalkPartner==INDEX_NONE) return FText::FromString(MarketCaption);
    if (!Parley.Caption.IsEmpty() && TalkPartner==INDEX_NONE) return FText::FromString(Parley.Caption);
    const int32 At=NearbyPerson();
    if (At==INDEX_NONE)
    {
        FName Signal=NearbySignal();
        if (Signal.IsNone())
        {
            if (Edge>0 && Player.IsValid() && Player->GetPawn())
            {
                const FVector Foot=Player->GetPawn()->GetActorLocation();
                const FString Harvest=FValeRushScene::At(State(),Foot);
                if (!Harvest.IsEmpty()) return FText::FromString(Harvest);
                const FVector AtEdge=Foot.GetAbs();
                if (FMath::Max(AtEdge.X,AtEdge.Y)>Edge-425.)
                    return FText::FromString(TEXT("Edge of the Aster Vale survey"));
            }
            return FText::GetEmpty();
        }
        const TCHAR* Action=Signal==TEXT("Tower") ? TEXT("Ring the warning bell") :
            Signal==TEXT("Tally") ? TEXT("Read the corn exchange book") :
            Signal==TEXT("OldBell") ? TEXT("Read the keystone") :
              Signal==TEXT("Orchard") || Signal==TEXT("Masons") ? TEXT("Read the old toll stone") :
            Signal==TEXT("Summit") || Signal==TEXT("Tarn") ? TEXT("Read the survey disc") : TEXT("Read the water gauge");
        return FText::FromString(FString::Printf(TEXT("E   /   X     %s"),Action));
    }
    if (At==2 && State().Rush.bCanMark && Walkers[At].Node==TEXT("RushNest") &&
        !Walkers[At].bMoving && Walkers[At].Route.IsEmpty())
        return FText::FromString(TEXT("E   /   X     Mark the nesting strip with Nell before 17:30   ·   T   Ask"));
    return FText::FromString(FString::Printf(TEXT("E   /   X     Speak with %s   ·   %s     T   Ask"),
        *PersonName(At),*PersonActivity(At)));
}

bool AValeWorld::Interact()
{
    const int32 At=NearbyPerson();
    if (At>=FValeVillage::FirstPerson)
    {
        // A neighbour's greeting is always a written one. Only typed words
        // are worth a model's time.
        const FString Hello=UTF8_TO_TCHAR(Weirfold::Village::Greeting(At-FValeVillage::FirstPerson,Village.Scene()));
        Parley.Remember(At,Hello,FString(),false);
        Parley.Utter(*this,At,Hello,FMath::Max(7.,FValeParley::Reading(Hello)));
        UE_LOG(LogTemp,Display,TEXT("Vale encounter %s"),*PersonName(At));
        return true;
    }
    if (!State().People.IsValidIndex(At)) return ReadSignal(NearbySignal());
    const FString Name=State().People[At].Name;
    const bool bMark=At==2 && State().Rush.bCanMark && Walkers[At].Node==TEXT("RushNest") &&
        !Walkers[At].bMoving && Walkers[At].Route.IsEmpty();
    const FString Line=bMark ? Life.MarkRushes() : Life.Greet(At);
    Parley.Remember(At,Line,FString(),false);
    Parley.Utter(*this,At,Line,7.);
    UE_LOG(LogTemp,Display,TEXT("Vale encounter %s meetings %d grain carried %d"),
        *Name, State().People[At].Meetings, State().bCarryingGrain);
    return true;
}

FString AValeWorld::PersonId(int32 Person) const
{
    const int32 Local=Person-FValeVillage::FirstPerson;
    if (State().People.IsValidIndex(Person)) return State().People[Person].Id;
    return Local>=0 && Local<Village.Num() ? Village.At(Local).Id : FString();
}

FString AValeWorld::PersonName(int32 Person) const
{
    const int32 Local=Person-FValeVillage::FirstPerson;
    if (State().People.IsValidIndex(Person)) return State().People[Person].Name;
    return Local>=0 && Local<Village.Num() ? Village.At(Local).Name : FString();
}

FString AValeWorld::PersonActivity(int32 Person) const
{
    const int32 Local=Person-FValeVillage::FirstPerson;
    if (State().People.IsValidIndex(Person)) return State().People[Person].Activity;
    return Local>=0 && Local<Village.Num() ? Village.At(Local).Activity : FString();
}

FVector AValeWorld::PersonAt(int32 Person) const
{
    const int32 Local=Person-FValeVillage::FirstPerson;
    return Local>=0 && Local<Village.Num() ? Village.At(Local).Foot : ResidentAt(Person);
}

void AValeWorld::ListenIn([[maybe_unused]] float Seconds)
{
    Parley.Tick(*this);
#if !UE_BUILD_SHIPPING
    int32 Case=0;
    static const bool bMinds=FParse::Value(FCommandLine::Get(),TEXT("ValeMinds="),Case);
    if (bMinds) Parley.Review(*this,Seconds);
#endif
}

const FValeParley& FValeParley::Of(const AValeWorld& World) { return World.Parley; }
const FValeLife& FValeParley::Life(const AValeWorld& World) { return World.Life; }

const TArray<FValeParley::FTurn>& FValeParley::With(int32 Person) const
{
    static const TArray<FTurn> Nobody;
    return Person>=0 && Person<Everyone ? Said[Person] : Nobody;
}

int32 FValeParley::Turns(int32 Person) const
{
    return Person>=0 && Person<Everyone ? Total[Person] : 0;
}

void FValeParley::Remember(int32 Person, const FString& Line, const FString& Voice, bool bVisitor)
{
    if (Person<0 || Person>=Everyone || Line.IsEmpty()) return;
    auto& Turns=Said[Person];
    // Pressing E twice repeats the greeting. It is still one thing said.
    if (!Turns.IsEmpty() && !bVisitor && !Turns.Last().bVisitor && Voice.IsEmpty() && Turns.Last().Line==Line) return;
    if (Turns.Num()==Kept) Turns.RemoveAt(0,1,EAllowShrinking::No);
    Turns.Add({Line,Voice,bVisitor});
    ++Total[Person];
}

// Roughly how long the words take to say, and to read on screen.
double FValeParley::Saying(const FString& Line) { return 2.2+.045*Line.Len(); }
double FValeParley::Reading(const FString& Line) { return FMath::Clamp(3.2+.058*Line.Len(),5.,14.); }

void FValeParley::Utter(AValeWorld& World, int32 Person, const FString& Line, double Seconds)
{
    const double Now=World.GetWorld()->GetTimeSeconds();
    // Whoever speaks to the visitor has stopped speaking to anyone else.
    if (Pair[0]!=INDEX_NONE) End(World,Now);
    World.Speaker=Person;
    World.Reply=World.PersonName(Person)+TEXT("    ")+Line;
    World.TalkUntil=Now+Seconds;
    const int32 Local=Person-FValeVillage::FirstPerson;
    if (Local>=0 && Local<World.Village.Num() && World.Player.IsValid() && World.Player->GetPawn())
        World.Village.Speak(Local,World.Player->GetPawn()->GetActorLocation(),float(FMath::Min(Seconds,Saying(Line))));
}

void FValeParley::Tick(AValeWorld& World)
{
    const double Now=World.GetWorld()->GetTimeSeconds();
    // A provider without minds answers through the world, which allows eight
    // seconds and names nobody. Turn the right head and leave time to read.
    if (!World.Reply.IsEmpty() && World.TalkUntil==Now+8.)
        for (int32 I=0; I<World.State().People.Num(); ++I)
        {
            const FString& Name=World.State().People[I].Name;
            if (!World.Reply.StartsWith(Name,ESearchCase::CaseSensitive)) continue;
            World.Speaker=I;
            World.TalkUntil=Now+FMath::Max(8.,Reading(World.Reply.Mid(Name.Len()+4)));
        }
    FValeWords Words;
    while (World.Life.TakeWords(Words)) Hear(World,Words);

    // Neighbours face an open conversation, or whoever they just answered.
    int32 Facing=World.TalkPartner-FValeVillage::FirstPerson;
    if (World.TalkPartner==INDEX_NONE && World.Speaker>=FValeVillage::FirstPerson &&
        FVector::DistSquared2D(World.PersonAt(World.Speaker),World.Player->GetPawn()->GetActorLocation())<FMath::Square(520.))
        Facing=World.Speaker-FValeVillage::FirstPerson;
    if (Facing<0 || Facing>=World.Village.Num()) Facing=INDEX_NONE;
    if (Facing!=Attending)
    {
        World.Village.Attend(Facing);
        Attending=Facing;
    }

    if (Pair[0]!=INDEX_NONE) Follow(World,Now);
    else if (Now>=NextLook) Seek(World,Now);
}

void FValeParley::Hear(AValeWorld& World, const FValeWords& Words)
{
    if (Words.Listener!=INDEX_NONE)
    {
        const bool bOurs=bAsked && ((Words.Person==Pair[0] && Words.Listener==Pair[1]) ||
                                    (Words.Person==Pair[1] && Words.Listener==Pair[0]));
        if (bOurs) Lines.Add(Words);
        return;
    }
    Remember(Words.Person,Words.Line,Words.Voice,false);
    const int32 Local=Words.Person-FValeVillage::FirstPerson;
    if (Local>=0 && Local<World.Village.Num() && !Words.Wish.IsEmpty())
        for (int32 I=0; I<int32(Weirfold::Village::Wish::Limit); ++I)
        {
            const FString Wish=UTF8_TO_TCHAR(Weirfold::Village::Wishes[I]);
            if (!Words.Wish.Equals(Wish,ESearchCase::CaseSensitive)) continue;
            const bool bAgreed=World.Village.Agree(Local,Weirfold::Village::Wish(I));
            UE_LOG(LogTemp,Display,TEXT("VALE_WISH %s %s %s"),*World.PersonId(Words.Person),*Wish,
                bAgreed?TEXT("agreed"):TEXT("declined"));
        }
    // The answer may come after the visitor has walked away. It is remembered,
    // but nobody shouts it across a field.
    if (FVector::DistSquared(World.PersonAt(Words.Person),World.Player->GetPawn()->GetActorLocation())<FMath::Square(1600.))
        Utter(World,Words.Person,Words.Line,Reading(Words.Line));
}

bool FValeParley::Standing(const AValeWorld& World, int32 Person)
{
    const int32 Local=Person-FValeVillage::FirstPerson;
    if (Local>=0)
    {
        if (Local>=World.Village.Num()) return false;
        const FValeNeighbour& Who=World.Village.At(Local);
        return Who.bPresent && !Who.bAsleep && !Who.bIndoors && !Who.bMoving;
    }
    return World.Walkers.IsValidIndex(Person) && World.Walkers[Person].Mesh.IsValid() && !World.Walkers[Person].bMoving &&
        !CastChecked<UValeResidentMesh>(World.Walkers[Person].Mesh.Get())->Asleep();
}

bool FValeParley::Settled(const AValeWorld& World, int32 Person)
{
    if (!Standing(World,Person)) return false;
    if (Person>=FValeVillage::FirstPerson) return true;
    // Not on the way somewhere, busy with a load or behind their own door.
    const auto* Body=CastChecked<UValeResidentMesh>(World.Walkers[Person].Mesh.Get());
    return World.Walkers[Person].Route.IsEmpty() && !Body->Unloading() && !Body->Collecting() &&
        World.State().People.IsValidIndex(Person) && World.State().People[Person].Place!=EValePlace::Home;
}

void FValeParley::Seek(AValeWorld& World, double Now)
{
    // Look round once a second at most. Distances come first, so an empty
    // field costs nothing and a sight line is only drawn to a likely pair.
    NextLook=Now+1.;
    if (NextTalk==0.)
    {
        NextTalk=Now+FMath::FRandRange(12.,30.);
        Rounds=FMath::RandRange(0,99);
    }
#if !UE_BUILD_SHIPPING
    if (World.Life.ReviewsMinds()) return;
#endif
    // The reviews with fixed staging have no neighbours and expect silence.
    if (Now<NextTalk || !World.Village.Num() || World.TalkPartner!=INDEX_NONE || World.Speaker!=INDEX_NONE ||
        !World.State().MarketLine.IsEmpty()) return;
    const APawn* Pawn=World.Player->GetPawn();
    const FVector Here=Pawn->GetPawnViewLocation();
    TArray<int32,TInlineAllocator<Everyone>> Close;
    for (int32 I=0; I<World.Folk(); ++I)
        if (FVector::DistSquared(World.PersonAt(I),Here)<FMath::Square(1400.) && Settled(World,I)) Close.Add(I);
    int32 First=INDEX_NONE,Second=INDEX_NONE,Fits=0;
    for (int32 A=0; A<Close.Num(); ++A)
        for (int32 B=A+1; B<Close.Num(); ++B)
            if (FVector::DistSquared(World.PersonAt(Close[A]),World.PersonAt(Close[B]))<FMath::Square(450.) &&
                FMath::RandHelper(++Fits)==0)
            {
                First=Close[A];
                Second=Close[B];
            }
    if (!Fits) return;
    if (FMath::RandBool()) Swap(First,Second);
    const FCollisionQueryParams Query(SCENE_QUERY_STAT(ValeOverhear),false,Pawn);
    auto Heard=[&](int32 Person)
    {
        const FVector Head=World.PersonAt(Person)+FVector(0,0,146);
        return FVector::DistSquared(Head,Here)<FMath::Square(600.) ||
            !World.GetWorld()->LineTraceTestByChannel(Here,Head,ECC_Visibility,Query);
    };
    if (Heard(First) || Heard(Second)) Begin(World,First,Second,Now);
}

bool FValeParley::Begin(AValeWorld& World, int32 First, int32 Second, double Now)
{
    Pair[0]=First;
    Pair[1]=Second;
    Lines.Reset();
    Next=0;
    AskedAt=Now;
    bAsked=Now>=MindsFrom && World.Life.Overhear(First,Second);
    if (bAsked || Script(World)) return true;
    Pair[0]=Pair[1]=INDEX_NONE;
    return false;
}

bool FValeParley::Script(AValeWorld& World)
{
    const Weirfold::Village::Talk* Talk=Weirfold::Village::Chatter(Pair[0],Pair[1],World.Village.Scene(),Rounds);
    if (!Talk) return false;
    ++Rounds;
    constexpr int32 Most=UE_ARRAY_COUNT(Talk->Lines);
    for (int32 I=0; I<Most && Talk->Lines[I]; ++I)
    {
        FValeWords& W=Lines.AddDefaulted_GetRef();
        W.Person=I%2 ? Talk->B : Talk->A;
        W.Listener=I%2 ? Talk->A : Talk->B;
        W.Line=UTF8_TO_TCHAR(Talk->Lines[I]);
        W.bLast=I+1==Most || !Talk->Lines[I+1];
    }
    return true;
}

void FValeParley::Follow(AValeWorld& World, double Now)
{
    const FVector Here=World.Player->GetPawn()->GetPawnViewLocation();
    const FVector One=World.PersonAt(Pair[0]),Two=World.PersonAt(Pair[1]);
    if (World.TalkPartner!=INDEX_NONE || World.Speaker!=INDEX_NONE || !World.State().MarketLine.IsEmpty() ||
        !Standing(World,Pair[0]) || !Standing(World,Pair[1]) || FVector::DistSquared(One,Two)>FMath::Square(600.) ||
        FMath::Min(FVector::DistSquared(One,Here),FVector::DistSquared(Two,Here))>FMath::Square(1600.))
        return End(World,Now);
    if (Now<World.Overheard.Until) return;
    Caption.Reset();
    if (!Lines.IsValidIndex(Next))
    {
        if (Next>0)
        {
            // Give the other mind a while to find its answer, then let it be.
            if (!bAsked || Lines.Last().bLast || !World.Life.Overhearing() || Now>World.Overheard.Until+25.) End(World,Now);
            return;
        }
        const bool bRefused=!World.Life.Overhearing();
        if (!bRefused && Now-AskedAt<Patience) return;
        // Neither mind spoke up in time. The written exchange is always there.
        World.Life.DropOverheard();
        bAsked=false;
        MindsFrom=Now+(bRefused?300.:120.);
        if (!Script(World)) End(World,Now);
        return;
    }
    const FValeWords& W=Lines[Next++];
    const double Length=Saying(W.Line);
    World.Overheard.Speaker=W.Person;
    World.Overheard.Listener=W.Listener;
    World.Overheard.Line=W.Line;
    World.Overheard.Until=Now+Length;
    Caption=World.PersonName(W.Person)+TEXT("    ")+W.Line;
    const int32 Local=W.Person-FValeVillage::FirstPerson;
    if (Local>=0 && Local<World.Village.Num()) World.Village.Speak(Local,World.PersonAt(W.Listener),float(Length));
    UE_LOG(LogTemp,Display,TEXT("VALE_OVERHEARD %s to %s turn %d voice %s"),*World.PersonId(W.Person),
        *World.PersonId(W.Listener),Next,W.Voice.IsEmpty()?TEXT("written"):*W.Voice);
#if !UE_BUILD_SHIPPING
    if (!W.Voice.IsEmpty())
    {
        if (!Look.Heard++) Look.Asked=Now-AskedAt;
        if (!Look.Voices.Contains(W.Voice)) Look.Voices+=(Look.Voices.IsEmpty()?TEXT(""):TEXT(" and "))+W.Voice;
    }
#endif
}

void FValeParley::End(AValeWorld& World, double Now)
{
    if (bAsked) World.Life.DropOverheard();
    Pair[0]=Pair[1]=INDEX_NONE;
    Lines.Reset();
    Next=0;
    bAsked=false;
    Caption.Reset();
    World.Overheard={};
    NextTalk=Now+FMath::FRandRange(45.,90.);
}

#if !UE_BUILD_SHIPPING
void FValeParley::Review(AValeWorld& World, float Seconds)
{
    // A live rehearsal with the real command line tools. It asks one fixed
    // question of each voice through the ordinary panel, then listens to one
    // exchange. The words appear on screen and never in the log.
    static const TCHAR* const Checks[]{ TEXT("MindClaude"), TEXT("MindCodex"), TEXT("MindNeighbour"), TEXT("MindOverheard") };
    static const FString Question=TEXT("What would you like to have finished before winter?");
    constexpr int32 Closed=99,Attempts=12;
    if (Look.Step==Closed) return;
    APlayerController* PC=World.Player.Get();
    auto* Person=Cast<ACharacter>(PC->GetPawn());
    auto* Client=Cast<UExplorerViewport>(World.GetWorld()->GetGameViewport());
    const double Now=World.GetWorld()->GetTimeSeconds();
    Look.Time+=Seconds;
    auto Turn=[&](int32 Step){ Look.Step=Step; Look.Time=0.; };
    auto Report=[&](const TCHAR* Check,bool bPass,const FString& Voice,double Wait,const FString& Note)
    {
        Look.bFailed|=!bPass;
        UE_LOG(LogTemp,Display,TEXT("VALE_CHECK %s %s voice %s after %.1f s%s%s"),Check,bPass?TEXT("PASS"):TEXT("FAIL"),
            Voice.IsEmpty()?TEXT("none"):*Voice,Wait,Note.IsEmpty()?TEXT(""):TEXT("   "),*Note);
    };
    auto Capture=[](const FString& Name)
    {
        UE_LOG(LogTemp,Display,TEXT("VALE_SHOT %s"),*Name);
        FScreenshotRequest::RequestScreenshot(Name+TEXT(".png"),true,false);
    };
    auto Finish=[&]
    {
        Look.Step=Closed;
        if (Client) Client->CloseConversation();
        UE_LOG(LogTemp,Display,TEXT("VALE_RUN %s"),Look.bFailed?TEXT("FAIL"):TEXT("PASS"));
        UKismetSystemLibrary::QuitGame(&World,PC,EQuitPreference::Quit,false);
    };
    auto Forward=[&]
    {
        if (Client) Client->CloseConversation();
        ++Look.Case;
        Look.Person=INDEX_NONE;
        Look.Tries=0;
        Turn(Look.Case<3?1:6);
    };
    auto Place=[&](const FVector& Stand,const FVector& Aim,double Pitch,double Aside)
    {
        const double Yaw=(Aim-Stand).Rotation().Yaw;
        auto* Motion=Person->GetCharacterMovement();
        Motion->StopMovementImmediately();
        if (!Person->TeleportTo(Stand,FRotator(0.,Yaw,0.),false,false)) return false;
        Motion->SetMovementMode(MOVE_Falling);
        PC->SetControlRotation(FRotator(Pitch,Yaw-Aside,0.));
        if (PC->PlayerCameraManager) PC->PlayerCameraManager->SetGameCameraCutThisFrame();
        return true;
    };
    auto Approach=[&]
    {
        // Known footing beside the three residents first, then a ring of
        // spots with level ground and a clear view of the face.
        static const FVector Known[]{ FVector(0,203,109), FVector(-205,0,108), FVector(-205,40,153) };
        const FVector Foot=World.PersonAt(Look.Person);
        const int32 Try=Look.Tries++;
        if (!Try && Look.Person<UE_ARRAY_COUNT(Known)) return Place(Foot+Known[Look.Person],Foot,-10.,13.);
        const double Angle=FMath::DegreesToRadians(45.*(Try*3%8)+(Try>=8?22.5:0.));
        const FVector Side=Foot+205.*FVector(FMath::Cos(Angle),FMath::Sin(Angle),0.);
        const FCollisionQueryParams Query(SCENE_QUERY_STAT(ValeMindReview),false,Person);
        FHitResult Ground;
        if (!World.GetWorld()->LineTraceSingleByChannel(Ground,Side+FVector(0,0,150),Side-FVector(0,0,150),ECC_Pawn,Query) ||
            Ground.ImpactNormal.Z<.7 || FMath::Abs(Ground.ImpactPoint.Z-Foot.Z)>60.) return false;
        const FVector Stand=Ground.ImpactPoint+FVector(0,0,Person->GetCapsuleComponent()->GetScaledCapsuleHalfHeight()+12.);
        if (World.GetWorld()->LineTraceTestByChannel(Stand+FVector(0,0,66),Foot+FVector(0,0,146),ECC_Visibility,Query)) return false;
        return Place(Stand,Foot,-10.,13.);
    };
    if (!Person || !Client)
    {
        Look.bFailed=true;
        return Finish();
    }
    if (Look.Step==0)
    {
        if (World.Life.ReviewsMinds() && (Look.Time<3.6 || (!World.Life.HasMinds() && Look.Time<45.))) return;
        Report(TEXT("MindLink"),World.Life.HasMinds(),FString(),Look.Time,FString());
        if (Look.bFailed) return Finish();
        if (!Client->IsFirstPerson()) Client->ExplorerCamera();
        return Turn(1);
    }
    if (Look.Step==1)
    {
        const TCHAR* Voice=Look.Case==0?TEXT("Claude"):TEXT("Codex");
        if (Look.Person==INDEX_NONE)
        {
            if (Look.Case<2)
            {
                // Iona speaks through Claude and Tom through Codex, unless
                // only one of the tools is installed.
                for (const int32 I : {Look.Case,1-Look.Case,2})
                    if (Look.Person==INDEX_NONE && World.Life.VoiceOf(I)==Voice) Look.Person=I;
            }
            else if (!World.Village.Num())
            {
                UE_LOG(LogTemp,Display,TEXT("VALE_NOTE MindNeighbour skipped. No neighbours in this village."));
                return Forward();
            }
            else for (const int32 I : {5,6,4,3})
                if (Look.Person==INDEX_NONE && !World.Life.VoiceOf(I).IsEmpty() && Settled(World,I)) Look.Person=I;
            if (Look.Person==INDEX_NONE)
            {
                if (Look.Case==2 && Look.Time<120.) return;
                Report(Checks[Look.Case],false,FString(),0.,TEXT("Nobody to ask."));
                return Forward();
            }
        }
        if (!Standing(World,Look.Person) && Look.Time<60.) return;
        if (Approach()) return Turn(2);
        if (Look.Tries<=Attempts) return;
        Report(Checks[Look.Case],false,FString(),0.,TEXT("No clear footing."));
        return Forward();
    }
    if (Look.Step==2)
    {
        if (Look.Time<2.1) return;
        if (World.NearbyPerson()!=Look.Person || !Person->GetCharacterMovement()->IsMovingOnGround())
        {
            if (Look.Tries<=Attempts) return Turn(1);
            Report(Checks[Look.Case],false,FString(),0.,TEXT("Out of reach."));
            return Forward();
        }
        FString Shown,Voice;
        if (!Client->OpenConversation() || !Explorer::Conversation::MindForCheck(&Question,Shown,Voice))
        {
            Report(Checks[Look.Case],false,FString(),0.,TEXT("The panel did not take the question."));
            return Forward();
        }
        return Turn(3);
    }
    if (Look.Step==3)
    {
        if (World.Life.ThinkingOf(Look.Person) && Look.Time<60.) return;
        Look.Asked=Look.Time;
        return Turn(4);
    }
    if (Look.Step==4)
    {
        // Read the line back from the panel after its own refresh.
        if (Look.Time<.6) return;
        FString Shown,Voice;
        const bool bShown=Explorer::Conversation::MindForCheck(nullptr,Shown,Voice);
        const auto& Turns=With(Look.Person);
        const bool bAnswer=bShown && !Turns.IsEmpty() && !Turns.Last().bVisitor && Turns.Last().Line==Shown &&
            !Voice.IsEmpty() && Turns.Last().Voice==Voice;
        const bool bVoice=Look.Case==2 || Voice==(Look.Case==0?TEXT("Claude"):TEXT("Codex"));
        Report(Checks[Look.Case],bAnswer && bVoice,Voice,Look.Asked,World.Life.MindNotice());
        Capture(FString::Printf(TEXT("Vale_Mind_%s"),Checks[Look.Case]+4));
        return Turn(5);
    }
    if (Look.Step==5)
    {
        if (Look.Time>.9 && !FScreenshotRequest::IsScreenshotRequested()) Forward();
        return;
    }
    // The last case brings the farmer and the miller to their two marks in
    // the square and holds them there. Their own errands wait.
    auto* Square=World.Places.Find(TEXT("Market"));
    if (Look.Step==6)
    {
        for (int32 I=0; I<2; ++I)
        {
            const auto* Body=World.Walkers.IsValidIndex(I) ? CastChecked<UValeResidentMesh>(World.Walkers[I].Mesh.Get()) : nullptr;
            if (Body && (Body->Unloading() || Body->Collecting() || Body->Asleep()) && Look.Time<90.) return;
        }
        if (!Square || !World.Walkers.IsValidIndex(1) || World.Life.VoiceOf(0).IsEmpty() || World.Life.VoiceOf(1).IsEmpty() ||
            !Place(Square->Foot+FVector(-420,225,120),Square->Foot,-4.,0.))
        {
            Report(Checks[3],false,FString(),0.,TEXT("The square was not ready."));
            Look.bFailed=true;
            return Turn(9);
        }
        for (int32 I=0; I<2; ++I)
        {
            World.Walkers[I].Mesh->SetWorldLocation(Square->Foot+(I?FVector(-24,117,0):FVector(-23,-119,0)));
            World.Walkers[I].Stride=0.f;
        }
        Turn(7);
    }
    if (Look.Step==7 || Look.Step==8)
        for (int32 I=0; I<2; ++I)
        {
            auto& Walker=World.Walkers[I];
            Walker.Node=TEXT("Market");
            Walker.Destination=World.PlaceFor(I);
            Walker.Route.Reset();
        }
    if (Look.Step==7)
    {
        if (Look.Time<2.5 || (World.Speaker!=INDEX_NONE && Look.Time<20.)) return;
        if (Pair[0]!=INDEX_NONE) End(World,Now);
        Look.Heard=Look.Shot=0;
        Look.Asked=0.;
        Look.Voices.Reset();
        MindsFrom=0.;
        Patience=60.;
        Begin(World,0,1,Now);
        return Turn(8);
    }
    if (Look.Step==8)
    {
        const double Shown=Now-(World.Overheard.Until-Saying(World.Overheard.Line));
        if (Look.Shot<FMath::Min(Look.Heard,2) && !Caption.IsEmpty() && Shown>.5 && !FScreenshotRequest::IsScreenshotRequested())
            Capture(FString::Printf(TEXT("Vale_Mind_Overheard%d"),++Look.Shot));
        if (Pair[0]!=INDEX_NONE && Look.Time<180.) return;
        const bool bBoth=Look.Voices.Contains(World.Life.VoiceOf(0)) && Look.Voices.Contains(World.Life.VoiceOf(1));
        Report(Checks[3],Look.Heard>=2 && bBoth,Look.Voices,Look.Asked,FString::Printf(TEXT("%d turns"),Look.Heard));
        return Turn(9);
    }
    if (Look.Step==9 && Look.Time>1.2 && !FScreenshotRequest::IsScreenshotRequested()) Finish();
}
#endif
