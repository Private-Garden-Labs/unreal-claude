#include "ValeShelter.h"

#include "Engine/World.h"
#include "Components/StaticMeshComponent.h"

void FValeShelter::AddRoof(const UStaticMeshComponent& Kit)
{
    // The thin slate has no pawn collision. Three sockets in the roofer's
    // frame describe each pitch including porches, rotated hoists and eaves.
    if (!Kit.DoesSocketExist(TEXT("Vale_Eave00A"))) return;
    for (int32 I=0;I<16;++I)
    {
        const FString Prefix=FString::Printf(TEXT("Vale_Eave%02d"),I);
        const FName AName(*(Prefix+TEXT("A"))),BName(*(Prefix+TEXT("B"))),CName(*(Prefix+TEXT("C")));
        if (!Kit.DoesSocketExist(AName) || !Kit.DoesSocketExist(BName) || !Kit.DoesSocketExist(CName)) break;
        const FVector A=Kit.GetSocketLocation(AName);
        const FVector U=Kit.GetSocketLocation(BName)-A,V=Kit.GetSocketLocation(CName)-A;
        const FVector N=U.Cross(V);
        const double Area2=N.SizeSquared();
        if (Area2<1.) continue;
        // Dual axes also work under reflected or nonuniform site scales.
        Pitches.Add({A,N.GetSafeNormal(),V.Cross(N)/Area2,N.Cross(U)/Area2});
    }
}

double FValeShelter::Roof(const FVector& Start,const FVector& End) const
{
    const FVector Ray=End-Start;
    double Best=2.;
    for (const auto& Panel : Pitches)
    {
        const double Speed=Ray.Dot(Panel.Normal);
        if (FMath::Abs(Speed)<1.e-6) continue;
        const FVector To=Panel.A-Start;
        const double Fraction=To.Dot(Panel.Normal)/Speed;
        if (Fraction<0. || Fraction>1. || Fraction>=Best) continue;
        const FVector Offset=Ray*Fraction-To;
        const double U=Offset.Dot(Panel.Down),V=Offset.Dot(Panel.Across);
        if (U>=-1.e-5 && U<=1.00001 && V>=-1.e-5 && V<=1.00001) Best=Fraction;
    }
    return Best;
}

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
        const FVector Start=P-Fall*SkyReachCm,End=P+Fall*1700.;
        const bool bHit=World->LineTraceSingleByChannel(Contact,Start,End,ECC_Pawn,Query);
        const double Slate=Roof(Start,End);
        const double Height=bHit ? Contact.ImpactPoint.Z : End.Z;
        Hit={At,Slate<=1. ? FMath::Max(Height,FMath::Lerp(Start.Z,End.Z,Slate)) : Height,Revision};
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
