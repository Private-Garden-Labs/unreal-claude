#include "ValeResidentMesh.h"

// Positions are in centimetres relative to Iona’s feet, before retarget
// scale. The fresh and cured bundles share the same two lashings at -14
// and +12 cm along local X. The palms brace the stalks just outside them.
FTransform UValeResidentMesh::Rushes(EValeWork Task,double T,double Weight,double Energy,double& Pulse)
{
    auto Stroke=[](double Beat,double Rise,double Peak,double End,double Fall)
    {
        return FMath::SmoothStep(Rise,Peak,Beat)-FMath::SmoothStep(End,Fall,Beat);
    };
    const double Breath=FMath::Sin(1.65*T+.3);
    FTransform Bundle;
    double Right=-17.,Left=17.,Draw=0.,Tug=0.;
    if (Task==EValeWork::Cut)
    {
        // Reach down along the near edge of a clump, lean back to draw
        // the culms out, then turn the handful and cinch the red cord.
        const double Beat=FMath::Fmod(T+.14*Breath,6.14);
        const double Gather=Stroke(Beat,.28,1.52,1.97,3.43)*Energy;
        const double Rise=Stroke(Beat,2.23,3.51,3.94,4.59)*Energy;
        Tug=Stroke(Beat,4.14,4.79,4.94,5.63)*Energy;
        Draw=Stroke(Beat,1.08,1.87,2.32,2.95)*Energy;
        Pose.Squat=Weight*(24.5*Gather+4.4*Draw);
        Pose.Lunge=Weight*7.6*Gather;
        Pose.Lean+=Weight*(5.+36.*Gather-4.*Rise);
        Pose.HeadPitch+=Weight*(11.*Gather-14.*Energy+5.*Rise);
        Pose.HeadYaw+=Weight*Energy*(8.*Draw-12.*Tug);
        Pose.Turn+=Weight*(3.+8.*Draw-6.*Tug);
        Pose.Roll=Weight*(3.*Gather-4.*Rise);
        Bundle=FTransform(FRotator(14.-12.*Gather+19.*Rise,6.-8.*Gather,4.*Tug),
            FVector(2.+5.*Tug,31.+15.*Gather-3.*Tug,101.-49.*Gather+8.8*Rise+Breath));
        Right+=6.*Tug-3.*Gather;
        Left+=4.*Draw;
        Pulse=Tug;
    }
    else if (Task==EValeWork::Weave)
    {
        // Brace the upright bundle against the drying rail, comb the
        // upper stems clear of the lower wrapping and draw them across.
        const double Beat=FMath::Fmod(T+.077*Breath,4.23);
        Draw=Stroke(Beat,.34,1.61,1.92,2.97)*Energy;
        Tug=Stroke(Beat,2.14,2.77,3.01,3.68)*Energy;
        Pose.Lean+=Weight*(3.+8.*Draw);
        Pose.Turn+=Weight*(4.+12.*Tug-6.*Draw);
        Pose.Roll=Weight*3.*Draw;
        Pose.HeadPitch-=Weight*Energy*(13.+9.*Draw);
        Pose.HeadYaw+=Weight*Energy*(11.*Tug-8.*Draw);
        Bundle=FTransform(FRotator(27.+31.*Draw-14.*Tug,7.-17.*Tug,9.*Draw),
            FVector(2.+4.*Tug,32.+9.*Draw,106.-8.7*Draw+4.*Tug+Breath));
        Right+=4.*Tug;
        Left+=7.*Draw;
        Pulse=Tug;
    }
    else
    {
        // The stems travel lengthwise at waist height. A slight lift on
        // each stride keeps their cut ends away from the visitor's shins.
        const double Step=FMath::Sin(12.26*T);
        Pose.Lean+=Weight*3.2;
        Pose.Roll=Weight*(1.9*Step);
        Pose.HeadPitch-=Weight*Energy*(3.+2.6*Breath);
        Bundle=FTransform(FRotator(19.+1.2*Step,14.-1.9*Breath,2.*Step),
            FVector(1.4*Step,29.+.9*Breath,98.+1.25*Step+Breath));
        Left=20.;
        Right=-18.;
    }
    const FVector Up=Bundle.GetUnitAxis(EAxis::Z);
    const FVector Forward=Bundle.GetUnitAxis(EAxis::Y);
    SetGrip(0,Bundle.TransformPosition(FVector(Left,-1.7,-5.1)),.765,Weight,
            (Forward+.21*Up).GetSafeNormal(),Up);
    SetGrip(1,Bundle.TransformPosition(FVector(Right,-3.1,3.6+1.3*Tug)),.69+.12*Tug,Weight,
            (Forward-.3*Up).GetSafeNormal(),Up);
    return Bundle;
}
