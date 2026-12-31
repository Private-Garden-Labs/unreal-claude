#pragma once

#include "CoreMinimal.h"
#include "ValeResidentMesh.h"
#include "ValeVillage.Model.h"
#include "ValeNeighbourMesh.generated.h"

// A neighbour wears one of the two installed rigs and shares the residents' joint solver.
UCLASS(Transient, NotBlueprintable)
class UValeNeighbourMesh final : public UValeResidentMesh
{
    GENERATED_BODY()
public:
    // Everything the body needs to know about this frame.
    struct FConduct
    {
        Weirfold::Village::Deed Work = Weirfold::Village::Deed::Rest;
        Weirfold::Village::Spot Where = Weirfold::Village::Spot::Home;
        double Distance = 0.;
        FVector Gaze = FVector::ZeroVector;
        bool bGaze = false;      // look there. Otherwise the task decides
        bool bSettled = false, bWalking = false, bSpeaking = false;
        bool bEngaged = false, bSeat = false, bInBed = false;
    };

    void Settle(int32 Local, bool bEcho, const FTransform* Room);
    void Live(const FConduct& Now, const FValeState& State, float Dt, const FHitResult* Foot);
    // A nod to somebody passing. The raised hand is for a friend or a visitor.
    void Greet(bool bHand);
    void Address() { SpokeAt = Clock; }
    // Still getting up from a seat or a bed.
    bool Rising() const { return Seated > .02f || Asleep(); }
    bool SeesVisitor() const { return bVisibleEye; }
    double HeadHeight() const { return Eyes*GetComponentScale().Z; }
    float WalkRate(double CentimetresPerSecond) const;

private:
    void Work(const FConduct& Now, float Dt);
    void Talk(const FConduct& Now, float Dt);
    void Look(const FConduct& Now, float Dt);
    void Layer(int32 Side, const FVector& Point, double Curl, double Weight,
               const FVector& Along, const FVector& Thumb);
    void Knock(const FVector& Contact, double Pulse);
    void Stoop(double Limit);
    void PutDown();

    // The shepherd's crook, or the fisher's rod with its line.
    TWeakObjectPtr<class UProceduralMeshComponent> Pole, Line;
    int32 Local = 0;
    // Measured from this rig's reference pose, in mesh centimetres.
    double Hip = 95., Waist = 103., Shoulder = 140., Wide = 17., Front = -2., Eyes = 160., Reach = 52.;
    Weirfold::Village::Deed Doing = Weirfold::Village::Deed::Rest;
    Weirfold::Village::Spot Site = Weirfold::Village::Spot::Home;
    float Seated = 0.f, Voice = 0.f, Heed = 0.f;
    double LookYaw = 0., LookPitch = 0., NodAt = -100., SpokeAt = -100.;
    bool bWave = false, bToolHand = false;
};
