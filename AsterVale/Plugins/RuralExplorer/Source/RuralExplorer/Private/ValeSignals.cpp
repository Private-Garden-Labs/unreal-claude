#include "ValeWorld.h"
#include "TownSound.h"

#include "Engine/World.h"
#include "GameFramework/Pawn.h"
#include "GameFramework/PlayerController.h"

void AValeWorld::Ring(int32 Count)
{
    Chimes=FMath::Clamp(Count,1,3);
    NextStrike=GetWorld()->GetTimeSeconds()+.44;
}

void AValeWorld::TickSignals()
{
    const auto& S=State();
    const int32 Hour=FMath::FloorToInt(S.Hour);
    if (bClosed!=S.bFordClosed) Ring(S.bFordClosed?3:2);
    else if (Hour!=LastHour && LastHour!=INDEX_NONE && (Hour==7 || Hour==12 || Hour==18))
        Ring(1);
    LastHour=Hour;
    auto* Bell=Signals.FindRef(TEXT("Bell")).Get();
    if (!Bell) return;
    const double Now=GetWorld()->GetTimeSeconds();
    if (auto* Vane=Signals.FindRef(TEXT("Vane")).Get())
    {
        // The tail follows the same horizontal current as the rain. Small
        // gusts arrive out of phase. Damping keeps the vane quiet in a lull.
        const double Current=42.+190.*S.Wind;
        const double Burst=FMath::Sin(.82*Now)+.46*FMath::Sin(2.07*Now+1.3);
        const double Target=FMath::RadiansToDegrees(FMath::Atan2(Current,31.))+Burst*(.73+6.6*S.Wind);
        const double Here=Vane->GetActorRotation().Yaw;
        const double Delta=FMath::FindDeltaAngleDegrees(Here,Target);
        if (FMath::Abs(Delta)>.13)
        {
            const double Response=1.-FMath::Exp(-GetWorld()->GetDeltaSeconds()*(1.9+3.1*S.Wind));
            Vane->SetActorRotation(FRotator(0.,Here+Response*Delta,0.));
        }
    }
    if (Chimes>0 && Now>=NextStrike)
    {
        StrikeTime=Now;
        NextStrike=Now+1.66;
        TownSound::Play(this,Bell->GetActorLocation(),TownSound::ECue::FloodBell,.89f);
        Nature.Startle(Bell->GetActorLocation(),26000.f);
        --Chimes;
        UE_LOG(LogTemp,Display,TEXT("Vale bronze chime. Ford %s, %d strikes left"),S.bFordClosed?TEXT("closed"):TEXT("open"),Chimes);
    }
    const double T=Now-StrikeTime;
    if (T<7. || Chimes>0 || !FMath::IsNearlyZero(Bell->GetActorRotation().Pitch))
    {
        // Pivot at the yoke. The clapper strikes as the bell reverses.
        double Swing=33.*FMath::Cos(T*2.*PI/1.66)*FMath::Exp(-T*.83);
        if (Chimes>0 && NextStrike-Now<.44)
            Swing=FMath::Lerp(Swing,33.,FMath::SmoothStep(.0,.44,.44+Now-NextStrike));
        if (T>=6.9 && !Chimes) Swing=0.;
        Bell->SetActorRotation(FRotator(Swing,0.,0.));
        if (auto* Pull=Signals.FindRef(TEXT("Pull")).Get())
        {
            // Arc length paid out by the rim, measured from the beam so there
            // is no positional accumulation across frames or successive rings.
            FVector Point=Pull->GetActorLocation();
            Point.Z=Bell->GetActorLocation().Z-886.5+93.5*FMath::DegreesToRadians(Swing);
            Pull->SetActorLocation(Point);
        }
    }
}

double AValeWorld::SinceBell() const
{
    return GetWorld() ? GetWorld()->GetTimeSeconds()-StrikeTime : 100.;
}

FName AValeWorld::NearbySignal() const
{
    if (!Player.IsValid() || !Player->GetPawn()) return NAME_None;
    const FVector Here=Player->GetPawn()->GetActorLocation();
    const FVector Look=Player->GetControlRotation().Vector();
    double Best=300.;
    FName Key;
    for (const auto& Entry:Signals)
    {
        if (!Entry.Value.IsValid() || Entry.Key==TEXT("Bell") ||
            Entry.Key==TEXT("Vane") || Entry.Key==TEXT("Pull")) continue;
        const FVector Delta=Entry.Value->GetActorLocation()-Here;
        const bool Arch=Entry.Key==TEXT("Tower") || Entry.Key==TEXT("OldBell");
        const double D=Delta.Size2D();
        if (FMath::Abs(Delta.Z)>210. || D>=Best || (!Arch && D>198.)) continue;
        if (D>110. && Delta.GetSafeNormal2D().Dot(Look)<-.09) continue;
        if (Arch && D>128.)
        {
            const FVector Local=Entry.Value->GetActorRotation().UnrotateVector(Delta);
            if (FMath::Abs(Local.Y)>.84*100.) continue;
        }
        Best=D;
        Key=Entry.Key;
    }
    return Key;
}

bool AValeWorld::ReadSignal(FName Signal)
{
    if (Signal.IsNone()) return false;
    const auto& S=State();
    const double Now=GetWorld()->GetTimeSeconds();
    if (Signal==TEXT("Tower"))
    {
        if (Now-LastPull>6. && !Chimes)
        {
            Ring(S.bFordClosed?3:1);
            LastPull=Now;
        }
        Reply=S.bFordClosed?TEXT("Three strokes for high water. Take the stone bridge."):
                            TEXT("One stroke carries to the lower fields. Three warn of a flood.");
    }
    else if (Signal==TEXT("Tally"))
    {
        const FString Note=S.bCarryingGrain?TEXT("Tom is expecting your load."):
            S.bBridgeLit?TEXT("Nell keeps the lamps lit on Bell Bridge after dark."):
            S.bBridgeFunded?FString::Printf(TEXT("Nell has done %d of 40 minutes of work on the bridge lamps."),S.BridgeWork):
            S.BridgeRequested?TEXT("The neighbours want lanterns on the high road."):S.LastEvent;
        Reply=FString::Printf(TEXT("Day %d   ·   %d sacks sold. %s"),S.Day,S.Sold,*Note);
    }
    else if (Signal==TEXT("OldBell"))
        Reply=TEXT("When the ridge gave way in 1847, the millers carried this bell up to the new bridge.");
    else if (Signal==TEXT("Orchard"))
        Reply=TEXT("The pear growers paid the toll in fruit. Follow the old steps into the water to see their road.");
    else if (Signal==TEXT("Masons"))
        Reply=TEXT("Five arches once stood here. The middle one gave way the night the river backed up.");
    else if (Signal==TEXT("Summit"))
        Reply=TEXT("Bell Crag   ·   The old tower on the Mere stood beside a cart road before the landslip.");
    else if (Signal==TEXT("Tarn"))
        Reply=TEXT("Glass Tarn   ·   Snowmelt from the north ridge feeds Seven Veils and the mill pond.");
    else
    {
        const int32 Centimetres=2*FMath::RoundToInt(30.f*(S.River-.38f));
        Reply=FString::Printf(TEXT("River Aster   ·   %+d cm against the brass mark. %s"),Centimetres,
            S.bFordClosed?TEXT("The low ford is closed."):TEXT("The low ford is open."));
    }
    Speaker=INDEX_NONE;
    TalkUntil=Now+6.5;
    UE_LOG(LogTemp,Display,TEXT("Vale read %s  %s"),*Signal.ToString(),*Reply);
    return true;
}
