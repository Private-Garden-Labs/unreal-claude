#pragma once

#include "CoreMinimal.h"
#include "ValeLife.h"
#include "ValeVillage.Model.h"

class ACameraActor;
class AValeWorld;
class UAnimSequence;
class UValeNeighbourMesh;

// Read by the talk code, the conversation panel and the review modes.
struct FValeNeighbour
{
    FString Id, Name, Job, Activity;
    FVector Foot = FVector::ZeroVector;
    bool bPresent = false;   // spawned with a mesh and a valid path
    bool bAsleep = false, bIndoors = false, bMoving = false;
};

// The four neighbours. Their routine comes from ValeVillage.Model.h. This
// class gives it bodies, paths, clothes and manners. Local indices run from
// 0 to 3. The rest of the game uses one index for everyone, where 0 to 2 are
// the kernel's residents and neighbours start at FirstPerson.
class FValeVillage final
{
public:
    static constexpr int32 FirstPerson = Weirfold::Village::First;

    // Leaves the village empty in the review modes with fixed staging.
    void Start(AValeWorld& World);
    void Update(float Seconds);
    void Stop();

    int32 Num() const { return Neighbours.Num(); }
    const FValeNeighbour& At(int32 Index) const { return Neighbours[Index]; }
    Weirfold::Village::Scene Scene() const;

    // Keep facing this visitor while a conversation is open. INDEX_NONE ends it.
    void Attend(int32 Index);
    // Gesture and mouth movement for one line. Toward is the listener's position.
    void Speak(int32 Index, const FVector& Toward, float Seconds);
    // Carry out something agreed in conversation. Checked again here.
    bool Agree(int32 Index, Weirfold::Village::Wish What);

    // What the living village asks of one person this frame. Takes the shared
    // index, so the residents in ValePeople.cpp follow the same manners. An
    // empty village asks for nothing and leaves every proof as it was.
    struct FRegard
    {
        FVector Eye = FVector::ZeroVector;   // where to look
        bool bBell = false, bNod = false;
        bool bChat = false, bSpeaking = false;
        bool bFresh = false;                 // the first frame of a new line
        float Hurry = 1.f;
    };
    FRegard Regard(int32 Person) const;

private:
    static constexpr int32 Everyone = FirstPerson + Weirfold::Village::Count;

    struct FSpot
    {
        FName Node;
        float Yaw = 0.f;
        bool bSeat = false;
        bool bHide = false;      // out of sight behind a wall for the night
        bool bBed = false;
    };
    struct FBody
    {
        TWeakObjectPtr<UValeNeighbourMesh> Mesh;
        TWeakObjectPtr<UAnimSequence> Walk, Rest;
        FName Node, Goal;        // the last path node reached, and the one asked for
        FSpot Spot;
        TArray<FName> Route;
        FVector Path = FVector::ZeroVector;      // on the path itself
        FVector2D Shift = FVector2D::ZeroVector; // a step aside from it
        FVector2D Ahead = FVector2D(1., 0.);
        double Floor = 0., Ground = 0.;          // the sole, and what it is settling onto
        const char* Words = nullptr;             // the activity last shown
        float Delay = 0.f, Pause = 0.f, Blocked = 0.f, Sight = 0.f, Rate = 0.f;
        bool bGrounded = false, bHidden = false, bHeld = false, bTurned = false;
        Weirfold::Village::Wish Wish = Weirfold::Village::Wish::Continue;
        int32 WishEnds = 0;
        FVector Follow = FVector::ZeroVector;    // nearest path point to the visitor
        float FollowDelay = 0.f;
        double SpeakUntil = -100., Greeted = -1000.;
        FVector Listener = FVector::ZeroVector;
    };
    struct FPassing
    {
        double Until = -100.;
        int32 Other = INDEX_NONE;
    };

    AValeWorld* World = nullptr;
    TArray<FValeNeighbour> Neighbours;
    TArray<FBody> Bodies;
    TArray<TPair<FName,FName>> Edges;            // where a companion may walk
    TSet<FName> Narrow, Rooms;                   // no room to step aside, and under a roof of their own
    FPassing Passing[Everyone];
    double Met[Everyone][Everyone] = {};
    double BellAt = -100., BellLast = -100.;     // the first and last stroke of one hour
    double LineEnds = 0.;                        // the overheard line last acted on
    int32 Attended = INDEX_NONE;
    float MannersDelay = 0.f;
    bool bFlooded = false;

    static bool Welcome();
    double Now() const;
    void Pave();
    bool House(const TCHAR* Prefix, const TCHAR* Interior, const FVector& Site, FName From, FTransform& Bed);
    bool Spawn(int32 Who, const FTransform* Bed);
    void Place(int32 Who, const FSpot& Spot);
    FSpot SpotFor(int32 Who, const Weirfold::Village::Errand& Task) const;
    // INDEX_NONE is the visitor in these four.
    FVector FootOf(int32 Person) const;
    FVector HeadOf(int32 Person) const;
    bool Moving(int32 Person, FVector2D& Heading) const;
    bool Resting(int32 Person) const;
    bool Observed(const FVector& Foot) const;
    void Seek(int32 Who, FName Node);
    void Pursue(int32 Who, float Dt);
    void Avoid(int32 Who, float Dt, double& Travel, bool& bWait);
    void Live(int32 Who, const Weirfold::Village::Scene& Present, float Seconds);
    void Manners();

#if !UE_BUILD_SHIPPING
    // ValeVillageReview.cpp drives this with -ValeVillage=1. It chooses the
    // hour for the neighbours and moves them there. The kernel's own clock
    // only runs forward, for the light.
    struct FReview
    {
        bool bOn = false, bStaged = false, bShot = false, bPass = true;
        int32 Step = 0;
        float Time = 0.f, Total = 0.f, Window = 0.f;
        Weirfold::Village::Scene Scene;
        TWeakObjectPtr<ACameraActor> Camera;
        TWeakObjectPtr<AActor> Before;
        FVector From[Weirfold::Village::Count];
        bool bSteady[Weirfold::Village::Count] = {};
        double Slowest = 1.e9, Fastest = 0., Deepest = 0., Highest = 0.;
    } Review;
    void Stage(int32 Minute, int32 Rain, bool bMove);
    void Measure(float Seconds);
    bool Frame(const FVector& Subject, const FVector& Front, double Distance, double Rise, float Lens);
    void Stand(FName Node, const FVector& Toward, bool bShown);
    void Witness(float Seconds);
#endif
};
