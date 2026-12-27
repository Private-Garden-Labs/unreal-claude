#pragma once

#include "CoreMinimal.h"

class UPoseableMeshComponent;
class USceneComponent;
struct FAgentSession;

// Local, cosmetic behaviour. Never starts a provider turn or consumes its output.
struct FStationPerformance
{
    bool Update(const FAgentSession& Session, float Dt, float Time, bool Reading,
        bool InSight, FVector Visitor, float Look, float Lift);
    void Pose(UPoseableMeshComponent& Body, USceneComponent& Pad, bool Tall) const;
    float Facing = 0;
private:
    void Pivot(float Target, float Dt);
    float Feet[2] = {};
    float StepFrom = 0, StepTo = 0, Stride = 0;
    int32 Stepping = INDEX_NONE;
    float Present = 0, Absent = 10, Welcome = 0, Reaction = 0, NodTime = 1;
    bool Met = false, WasBusy = false;
    float Gaze = 0, Eyes = 0, Pitch = 0, Lean = 0, Tilt = 0;
    float Hold = 0, Reach = 0, Tap = 0, Motion = 0;
};
