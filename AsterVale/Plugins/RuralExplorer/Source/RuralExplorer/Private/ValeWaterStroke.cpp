#include "ValeWater.h"

#include "Engine/World.h"
#include "HAL/PlatformTime.h"
#include "ProceduralMeshComponent.h"
#include "WaterBodyComponent.h"

// Follow the path through the water. Samples travel with the current after
// the swimmer has turned, and decay independently of the next stroke.
struct AValeWaterInteractions::FSwimWake
{
    static constexpr int32 Capacity = 22;
    static constexpr int32 Bands = 4;
    static constexpr int32 Width = 5;
    static constexpr double Lifetime = 1.15;
    struct FRow
    {
        FVector Point = FVector::ZeroVector;
        FVector Forward = FVector::ZeroVector;
        FVector Flow = FVector::ZeroVector;
        double Phase = 0., Strength = 0., Age = 0.;
        int32 Index = INDEX_NONE;
    };

    TArray<FRow, TInlineAllocator<Capacity>> Rows;
    FRow Head;
    bool bDriven = false, bVisible = false;
    double Interval = 0., Clock = 0.;
    TArray<FVector> P, N;
    TArray<FColor> C;
    TArray<int32> I;

    FSwimWake()
    {
        P.Reserve(Capacity*Bands*Width);
        N.Reserve(Capacity*Bands*Width);
        C.Reserve(Capacity*Bands*Width);
        // Fixed connectivity keeps the procedural section alive between
        // strokes. Unused rows collapse into the last fully faded row.
        I.Reserve((Capacity-1)*Bands*(Width-1)*6);
        for (int32 J = 1; J < Capacity; ++J)
            for (int32 B = 0; B < Bands; ++B)
                for (int32 K = 1; K < Width; ++K)
                {
                    const int32 V = (J*Bands+B)*Width+K;
                    const int32 U = V-Bands*Width;
                    I.Append({U-1,V-1,V, U-1,V,U});
                }
    }

    void Push(AValeWaterInteractions& Water, double Dt)
    {
        Clock = FMath::Fmod(Clock+Dt, UE_TWO_PI*2.);
        Interval += Dt;
        for (auto& Row : Rows)
        {
            Row.Point += Row.Flow*Dt;
            Row.Age += Dt;
        }
        while (!Rows.IsEmpty() && Rows[0].Age >= Lifetime)
            Rows.RemoveAt(0, 1, EAllowShrinking::No);
        if (!bDriven) return;
        bDriven = false;
        if (Interval < .06) return;
        Interval = 0.;
        const auto Field = ValeWater::At(Water.GetWorld(), Head.Point);
        if (!Field.Wet) return;
        Head.Point.Z = Field.Surface;
        Head.Index = Field.BodyIndex;
        Head.Flow = Water.SurfaceCurrent(Head.Point, Field);
        if (!Rows.IsEmpty())
        {
            const FRow& Previous = Rows.Last();
            // A teleport, jump between volumes or abrupt reversal must
            // never bridge dry land with a triangle from the previous wake.
            if (Previous.Index != Head.Index || Previous.Age > .19 ||
                FVector::DistSquared(Previous.Point, Head.Point) > 48.*48. ||
                FVector::DotProduct(Previous.Forward, Head.Forward) < .68)
                Rows.Reset();
        }
        if (Rows.Num() == Capacity) Rows.RemoveAt(0, 1, EAllowShrinking::No);
        Rows.Add(Head);
    }

    void Append(const FRow& Row, const FWaterField& Field, bool bEnd)
    {
        const double T = Row.Age/Lifetime;
        const double Fade = bEnd || !Field.Wet || Row.Index != Field.BodyIndex ? 0. :
            Row.Strength * FMath::SmoothStep(0., .13, T) * (1.-FMath::SmoothStep(.25, 1., T));
        FSurfacePatch Patch;
        Patch.Sample(Row.Point, Field, 2.2);
        const auto* WaveBody = Field.Waves.Get();
        if (WaveBody) Patch.Origin.Z = Field.Level+2.2;
        const FVector Normal = (FVector::UpVector+Patch.Slope).GetSafeNormal();
        const FVector Right = FVector::CrossProduct(FVector::UpVector, Row.Forward);
        // The hands open at three eighths of a stroke. Heels open after
        // the catch, matching the breaststroke phase in SwimPose.inl.
        const double Reach = FMath::Square(.5+.5*FMath::Cos(Row.Phase-2.33));
        const double Kick = FMath::Pow(.5+.5*FMath::Cos(Row.Phase-4.39), 3.);
        for (int32 B = 0; B < Bands; ++B)
        {
            const bool bHeel = B >= 2;
            const double Side = (B % 2) ? 1. : -1.;
            const double Turn = 29.*T+Row.Phase*2.+3.7*B;
            const double Curl = FMath::Sin(Turn-3.*Clock)+.56*FMath::Cos(1.71*Turn+2.*Clock);
            const double Offset = bHeel ? 12.+17.*Kick+29.*T : 19.+7.*Reach+74.*T*(1.-.26*T);
            const double Along = bHeel ? -76.+7.*Kick : 36.+5.*Reach;
            const FVector Across = Right*Side;
            FVector Point = Row.Point + Row.Forward*Along + Across*(Offset+2.75*Curl);
            Point.Z = Field.Wet ? Patch.Height(Point) : Row.Point.Z;
            if (WaveBody)
            {
                FWaveInfo Wave;
                WaveBody->GetWaveInfoAtPosition(Point, Field.WaveDepth, true, Wave);
                Point.Z += Wave.Height;
            }
            const double Weight = bHeel ? .08+.92*Kick : .54+.46*Reach;
            const double Glint = .08+.92*FMath::SmoothStep(-.97,.91,Curl+.31*FMath::Sin(2.4*Turn));
            const double Power = Fade*Weight*Glint;
            const double Span = (bHeel ? 7.8 : 5.2)*(.72+.24*Curl+.71*T);
            const double Bias = -FVector::DotProduct(Across, Patch.Slope);
            auto Emit = [&](double Ratio, uint8 R, uint8 G, uint8 Blue, double Opacity)
            {
                const FVector V = Point+(Across+FVector(0.,0.,Bias))*(Span*Ratio);
                const double Alpha = Power * Patch.Coverage(V)*Opacity;
                P.Add(V);
                N.Add(Normal);
                C.Emplace(R,G,Blue,uint8(FMath::Clamp(Alpha,0.,255.)));
            };
            Emit(-1.3,  18, 59, 57,   0.);
            Emit(-.46,  11, 42, 44,  79.);
            Emit(-.05, 186,225,222, 129.);
            Emit( .34,  93,162,165,  64.);
            Emit(1.15,  75,131,129,   0.);
        }
    }

    void Draw(AValeWaterInteractions& Water)
    {
        if (Rows.Num() < 3)
        {
            if (bVisible) Water.Wake->ClearMeshSection(TrailSection);
            bVisible = false;
            return;
        }
        P.Reset();
        N.Reset();
        C.Reset();
        for (int32 J = 0; J < Rows.Num(); ++J)
        {
            const auto& Row = Rows[J];
            const auto Field = ValeWater::At(Water.GetWorld(), Row.Point);
            Append(Row, Field, J == 0 || J+1 == Rows.Num());
        }
        while (P.Num() < Capacity*Bands*Width)
        {
            const int32 Last = P.Num()-Bands*Width;
            const FVector Point = P[Last];
            P.Add(Point);
            N.Add(FVector::UpVector);
            C.Emplace(0,0,0,0);
        }
        if (bVisible) Water.Wake->UpdateMeshSection(TrailSection, P, N, {}, C, {});
        else Water.Wake->CreateMeshSection(TrailSection, P, I, N, {}, C, {}, false);
        bVisible = true;
    }
};

void AValeWaterInteractions::SwimWake(const FVector& Hips, const FVector& Relative,
    double Cycle, double Effort)
{
    // Transport by a river alone produces no propulsive trail.
    if (Effort < .1 || !RippleMaterial || !Covers(Hips)) return;
    const double Strength = FMath::SmoothStep(.1,.76,Effort)*FMath::SmoothStep(28.,111.,Relative.Size2D());
    if (Strength < .025) return;
    if (!Trail) Trail = MakeShared<FSwimWake>();
    Trail->Head.Point = Hips;
    Trail->Head.Forward = Relative.GetSafeNormal2D();
    Trail->Head.Phase = Cycle*UE_TWO_PI;
    Trail->Head.Strength = Strength;
    Trail->bDriven = true;
}

void AValeWaterInteractions::DrawSwimWake(double Dt)
{
    if (!Trail || (!Trail->bDriven && Trail->Rows.IsEmpty())) return;
#if UE_BUILD_DEVELOPMENT
    const double Start = bRiverCheck ? FPlatformTime::Seconds() : 0.;
#endif
    Trail->Push(*this, Dt);
    Trail->Draw(*this);
#if UE_BUILD_DEVELOPMENT
    if (bRiverCheck) WakeMicros = (FPlatformTime::Seconds()-Start)*1.e6;
#endif
}
