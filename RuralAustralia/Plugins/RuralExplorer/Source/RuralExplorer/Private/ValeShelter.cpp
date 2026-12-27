#include "ValeShelter.h"

#include "Engine/World.h"

void FValeShelter::Begin(UWorld* World,const FVector& Eye,const FVector& Velocity,float Dt)
{
    // Accumulate wind instead of multiplying the current speed by the age
    // of the world. The latter moved the whole rain field at every gust.
    Phase+=Velocity*Dt;
    Phase.X=FMath::Fmod(Phase.X,2800.);
    Phase.Y=FMath::Fmod(Phase.Y,2800.);
    Phase.Z=FMath::Fmod(Phase.Z,1480.);
    if (Order.IsEmpty())
    {
        Terrain.SetNum(64*64);
        Order.Reserve(Side*Side);
        for (int32 I=-Half;I<=Half;++I)
            for (int32 J=-Half;J<=Half;++J)
                if (I*I+J*J<=Half*Half) Order.Add({I,J});
        Order.Sort([](const FIntPoint& A,const FIntPoint& B){
            return A.X*A.X+A.Y*A.Y<B.X*B.X+B.Y*B.Y;
        });
    }
    const FVector Drift=Velocity/(-Velocity.Z);
    const bool bNewHeight=Revision==0 || FMath::Abs(Eye.Z-Datum)>625.;
    if (bNewHeight || FMath::Abs(Fall.Y-Drift.Y)>.0125)
    {
        // Keep terrain samples in world space. Only a change of more than
        // 12.5 cm over a ten-metre fall makes the previous slope stale.
        if (bNewHeight) Datum=Eye.Z;
        Fall=Drift;
        ++Revision;
    }
    Cast=0;
    const int32 U=FMath::RoundToInt((Eye.X+(Eye.Z-Datum)*Fall.X)/Step);
    const int32 V=FMath::RoundToInt((Eye.Y+(Eye.Z-Datum)*Fall.Y)/Step);
    FCollisionQueryParams Query(SCENE_QUERY_STAT(ValeShelter),false);
    Query.MobilityType=EQueryMobilityType::Static;
    // Near samples first. Even a camera cut or travel to the other side of
    // the valley never submits the full grid of collision queries at once.
    for (const FIntPoint& Offset:Order)
    {
        const FIntPoint At(U+Offset.X,V+Offset.Y);
        FSample& Hit=Terrain[Slot(At.X,At.Y)];
        if (Hit.Address==At && Hit.Revision==Revision) continue;
        const FVector P(At.X*Step,At.Y*Step,Datum);
        FHitResult Contact;
        const bool bHit=World->LineTraceSingleByChannel(Contact,P-Fall*SkyReachCm,P+Fall*1700.,ECC_Pawn,Query);
        Hit={At,bHit?Contact.ImpactPoint.Z:Datum-1700.,Revision};
        if (++Cast>=64) break;
    }
#if !UE_BUILD_SHIPPING
    UntilReport-=Dt;
#endif
}

double FValeShelter::StopHeight(const FVector& Head) const
{
    const int32 X=FMath::FloorToInt((Head.X+(Head.Z-Datum)*Fall.X)/Step);
    const int32 Y=FMath::FloorToInt((Head.Y+(Head.Z-Datum)*Fall.Y)/Step);
    // A conservative footprint at eaves, clerestories and narrow ledges.
    // Avoid interpolating between the altitude of a roof and the street.
    double Highest=Datum-1700.;
    for (int32 J=Y;J<=Y+1;++J)
        for (int32 I=X;I<=X+1;++I)
        {
            const FSample& Hit=Terrain[Slot(I,J)];
            if (!Hit.Revision || Hit.Address!=FIntPoint(I,J)) return Datum+SkyReachCm;
            Highest=FMath::Max(Highest,Hit.Z);
        }
    return Highest;
}

void FValeShelter::Report(const FVector& Eye,int32 Count,int32 Hidden,int32 Nearby,int32 Exposed,double TimeMs)
{
#if !UE_BUILD_SHIPPING
    static const bool bLog=FParse::Param(FCommandLine::Get(),TEXT("RoofAudit"));
    if (!bLog) return;
    MaxTraces=FMath::Max(MaxTraces,Cast);
    MaxMs=FMath::Max(MaxMs,TimeMs);
    ++Frames;
    SumMs+=TimeMs;
    if (UntilReport<=0.f)
    {
        UE_LOG(LogTemp,Display,TEXT("VALE_SHELTER eye %.2f %.2f %.2f ceiling %.2f hidden %d/%d near_visible %d/%d rays %d ms %.4f high %.4f"),
            Eye.X*.01,Eye.Y*.01,Eye.Z*.01,(StopHeight(Eye)-Eye.Z)*.01,
            Hidden,Count,Exposed,Nearby,MaxTraces,SumMs/Frames,MaxMs);
        UntilReport=.5f;
        MaxMs=SumMs=0.;
        Frames=MaxTraces=0;
    }
#endif
}
