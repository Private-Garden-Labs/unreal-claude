#include "DistrictSwim.h"
#include "ValeWater.h"
#include "TownSound.h"
#include "Components/SkeletalMeshComponent.h"
#include "Components/AudioComponent.h"
#include "GameFramework/Character.h"
#include "GameFramework/PlayerController.h"
#include "ProceduralMeshComponent.h"
#include "Engine/World.h"

namespace Ripple
{
    struct FStream
    {
        TArray<FVector> P,N;
        TArray<FVector2D> UV;
        TArray<int32> Index;
        TArray<FColor> Colors;
        void Tri(FVector A,FVector B,FVector C,FColor Color)
        {
            const FVector Normal=FVector::CrossProduct(C-A,B-A).GetSafeNormal();
            const int32 K=P.Num();
            P.Append({A,B,C});
            N.Append({Normal,Normal,Normal});
            Colors.Append({Color,Color,Color});
            Index.Append({K,K+1,K+2});
        }
        void Quad(FVector A,FVector B,FVector C,FVector D,FColor Color)
        {
            Tri(A,B,C,Color);
            Tri(A,C,D,Color);
        }
        void Drop(const FVector& Centre,const FVector& A,const FVector& B,bool bAir,uint8 Alpha)
        {
            // The first UV band is ballistic spray, the second is entrained
            // air. The material handles the curved rim and transmitted light.
            const FVector Normal=FVector::CrossProduct(B,A).GetSafeNormal();
            const int32 K=P.Num();
            const double Band=bAir?2.:0.;
            const FColor Color(197,226,228,Alpha);
            P.Append({Centre-A-B,Centre+A-B,Centre-A+B,Centre+A+B});
            N.Append({Normal,Normal,Normal,Normal});
            UV.Append({FVector2D(Band,0.),FVector2D(Band+1.,0.),
                       FVector2D(Band,1.),FVector2D(Band+1.,1.)});
            Colors.Append({Color,Color,Color,Color});
            Index.Append({K,K+1,K+2,K+2,K+1,K+3});
        }
        void Send(UProceduralMeshComponent* Mesh)
        {
            const auto* Old=Mesh->GetProcMeshSection(0);
            if(P.IsEmpty()){if(Old)Mesh->ClearMeshSection(0);return;}
            if(Old && Old->ProcVertexBuffer.Num()==P.Num())
                Mesh->UpdateMeshSection(0,P,N,UV,Colors,{});
            else Mesh->CreateMeshSection(0,P,Index,N,UV,Colors,{},false);
        }
    };
}

void ADistrictSwim::Disturb(float Dt)
{
    const bool Under=Depth>33;
    if(!Subsurface && Depth<25. && WaterInteraction.IsValid())
    {
        const double Drive=Pose.Effort*Pose.Blend*(1.-FMath::SmoothStep(6.,25.,Depth));
        WaterInteraction->SwimWake(Player->GetActorLocation(),Speed-Drift,Pose.Cycle,Drive);
    }
    const auto Camera=FRotationMatrix(Controller->GetControlRotation());
    const FVector X=Camera.GetScaledAxis(EAxis::Y),Z=Camera.GetScaledAxis(EAxis::Z);
    Ripple::FStream Out;
    SprayTime-=Dt;
    if(SprayTime<0.)
    {
        // Air escapes in loose clusters and pauses between exhalations.
        // Each hand still contributes its own stroke and Niagara impulse.
        SprayTime=Under?(Random.FRand()<.22f?Random.FRandRange(.28,.54):Random.FRandRange(.08,.14)):
            Random.FRandRange(.115,.19)-.05*Pose.Effort;
        for(int Sign:{-1,1})
        {
            FVector Tip=Body->GetSocketLocation(Under?TEXT("neck_01"):Sign>0?TEXT("hand_r"):TEXT("hand_l"));
            if(Under)
                Tip+=FRotator(0.,Heading,0.).Vector()*11.+FVector::UpVector*4.;
            else
            {
                const auto F=ValeWater::At(GetWorld(),Tip);
                if(!F.Wet || FMath::Abs(Tip.Z-F.Surface)>47)continue;
                Tip.Z=F.Surface+3;
                if(WaterInteraction.IsValid())WaterInteraction->Stroke(Tip,F,float(Pose.Effort));
            }
            const double Power=.42+.58*Pose.Effort;
            const int32 Count=Under?Random.RandRange(3,6):7;
            for(int J=0;J<Count;++J)
            {
                const double Radius=(Under?.43:.34)+(Under?1.13:.84)*FMath::Square(Random.FRand());
                FVector V=Random.VRand()*(Under?Random.FRandRange(9.,37.):Random.FRandRange(14.,86.)*Power)+.63*Drift;
                V.Z=Under?29.+23.*Radius+Random.FRandRange(0.,19.):Random.FRandRange(45.,172.)*Power;
                const double Life=Under?Random.FRandRange(.82,1.88):.41;
                Drops.Add({Tip+Random.VRand()*(Under?4.:9.),V,Life,Life,Radius,Under});
            }
            if(Under)break;
        }
    }
    for(int I=Drops.Num()-1;I>=0;--I)
    {
        auto& D=Drops[I];
        D.Life-=Dt;
        if(D.Life<=0){Drops.RemoveAtSwap(I);continue;}
        const double U=1.-D.Life/D.Span;
        if(!D.Bubble)D.Velocity.Z-=970.*Dt;
        D.Point+=D.Velocity*Dt;
        // Spray stays within arm's reach. Project the buoyant chest's local
        // plane instead of sampling every body for each particle each frame.
        if(D.Bubble?(D.Point.Z>Level):(D.Point.Z<Level-4.)){D.Life=0;continue;}
        const double Fade=1.-FMath::SmoothStep(.52,1.,U);
        if(D.Bubble)
        {
            const double Phase=14.*(D.Span-D.Life)+D.Size*21.;
            const FVector Sway(2.4*sin(Phase),1.7*cos(1.34*Phase),0.);
            const double R=D.Size*(.8+.28*U);
            const double Submerged=FMath::SmoothStep(R,R+8.,Level-D.Point.Z);
            Out.Drop(D.Point+Sway,X*(R*1.04),Z*(R*(.93+.09*cos(Phase))),true,uint8(207.*Fade*Submerged));
        }
        else
        {
            // Stretch the droplet along the projected velocity. At the top
            // of its arc it contracts back to a compact bead.
            double Along=FVector::DotProduct(D.Velocity,X);
            double Up=FVector::DotProduct(D.Velocity,Z);
            const double Rate=FMath::Sqrt(Along*Along+Up*Up);
            if(Rate<.01){Along=0.;Up=1.;}
            else {Along/=Rate;Up/=Rate;}
            const FVector A=(X*Up-Z*Along)*D.Size;
            const FVector B=(Z*Up+X*Along)*(D.Size+FMath::Min(1.3,Rate*.007));
            Out.Drop(D.Point,A,B,false,uint8(222.*Fade));
        }
    }
    Out.Send(Wake);
}

void ADistrictSwim::Fish(float Dt)
{
    // A ribbon of little silver bream. Keep clear of the bank and scatter in
    // front of a moving diver. Propagate the bend backwards along each flank.
    if(Depth<27)
    {
        if(!School.IsZero()){Shoal->ClearAllMeshSections();School=FVector::ZeroVector;}
        return;
    }
    Ripple::FStream Out;
    const FVector Here=Player->GetActorLocation();
    const double T=GetWorld()->GetTimeSeconds();
    const auto F=ValeWater::At(GetWorld(),Here);
    const FVector Facing=FRotator(0,Heading,0).Vector();
    FVector Goal=Here+Facing*300.;
    if(F.HalfWidth>0.)
    {
        const double Sign=FVector::DotProduct(Facing,F.Downstream)<-.16?-1.:1.;
        Goal=Here+F.Downstream*(282.*Sign);
        const auto Next=ValeWater::At(GetWorld(),Goal);
        const FVector Channel=Next.HalfWidth>0.?Next.Centre:F.Centre+F.Downstream*(282.*Sign);
        Goal=FMath::Lerp(Goal,Channel,.52);
    }
    else if(!ValeWater::At(GetWorld(),Goal).Wet)Goal=Here;
    Goal.Z=Here.Z+3.;
    if(School.IsZero())School=Goal;
    School=FMath::VInterpConstantTo(School,Goal,Dt,171.);
    for(int I=0;I<18;++I)
    {
        const double A=.59*T+I*2.39;
        FVector Centre=School+FVector(169*cos(A)+31*sin(I*5.),104*sin(A)+27*cos(I*3.),43*cos(T+I*7.));
        const auto W=ValeWater::At(GetWorld(),Centre);
        if(!W.Wet)continue;
        const double Bottom=Floor(Centre,W.Level);
        if(Bottom>W.Surface-105)continue;
        Centre.Z=FMath::Clamp(Centre.Z,Bottom+43,W.Surface-47);
        FVector V=FVector(-169*sin(A),104*cos(A),-21*sin(T+I*7.))+.24*Speed-.16*W.Current;
        const auto Away=Centre-Here;
        V+=Away.GetSafeNormal()*FMath::Max(0.,260.-Away.Size());
        const FVector X=V.GetSafeNormal(),Y=FVector::CrossProduct(FVector::UpVector,X).GetSafeNormal();
        const FVector Z=FVector::CrossProduct(X,Y);
        const double S=.84+.26*sin(I*123.);
        auto At=[&](double U,double Side,double Up){
            return Centre+S*(X*U+Y*(Side+FMath::Square((U-8.)/25.)*4.9*sin(13.*T+I+U*.16))+Z*Up);
        };
        // Cross-sections taper from a blunt mouth into the narrow tail stock.
        // The same travelling bend drives the fins, ridge and fork of the tail.
        struct FSlice {double U,Radius,Height,Mid;};
        const FSlice Skin[]={{14,.24,.43,0},{12,1.39,2.1,.08},{9,2.28,3.54,.32},
            {4,2.94,4.59,.48},{-.5,2.81,4.61,.38},{-4.9,1.87,3.16,.27},
            {-9,.83,1.72,.17},{-12,.52,1.09,.22}};
        const FColor Scale[]={FColor(173,190,162),FColor(98,132,127),FColor(44,79,79),
            FColor(27,58,66),FColor(44,79,79),FColor(98,132,127),FColor(173,190,162),
            FColor(141,183,181),FColor(179,205,187),FColor(193,207,181),
            FColor(179,205,187),FColor(141,183,181)};
        auto Ring=[&](int J,int K){
            const auto& R=Skin[J];
            const double Phi=K*PI/6.;
            return At(R.U,R.Radius*cos(Phi),R.Mid+R.Height*sin(Phi));
        };
        for(int J=1;J<UE_ARRAY_COUNT(Skin);++J)
            for(int K=0;K<12;++K)
                Out.Quad(Ring(J-1,K),Ring(J-1,K+1),Ring(J,K+1),Ring(J,K),Scale[K]);
        Out.Quad(At(6,0,4.42),At(1,0,6.65),At(-5,0,4.81),At(-8,0,1.83),FColor(53,91,92));
        for(int Side:{-1,1})
        {
            const double G=Side;
            Out.Quad(At(-11,0,1.15*G),At(-18,0,5.46*G),At(-17,0,2.72*G),At(-14.65,0,0),FColor(70,102,84));
            Out.Tri(At(-11,0,1.15*G),At(-14.65,0,0),At(-11,0,0),FColor(51,86,80));
            Out.Tri(At(5,2.96*G,.2),At(-2,4.36*G,-2.62),At(.3,3*G,-.23),FColor(86,112,83));
            const FVector Eye=At(10.21,2.14*G,1.28);
            auto Spot=[&](int K,double Radius){
                return Eye+S*Radius*(X*cos(K*PI/4.)+Z*sin(K*PI/4.));
            };
            for(int J=0;J<8;++J)
            {
                Out.Tri(Eye,Spot(J,.45),Spot(J+1,.45),FColor(8,19,17));
                Out.Quad(Spot(J,.45),Spot(J+1,.45),Spot(J+1,.7),Spot(J,.7),FColor(199,180,102));
            }
        }
    }
    Out.Send(Shoal);
}

void ADistrictSwim::WaterSound(double PreviousCycle)
{
    const float Mix=float(FMath::SmoothStep(10.,95.,Depth));
    Sound->SetVolumeMultiplier(.035f+Mix*.29f);
    Sound->SetLowPassFilterFrequency(900.f-Mix*530.f);

    // Let go of the air once per dive. A bobbing head cannot repeatedly
    // trigger the cue, and passive drift only has the ambient current.
    const bool WasUnder=bUnderwaterSound;
    if(Depth<10.)bUnderwaterSound=false;
    else if(Depth>33.)bUnderwaterSound=true;
    const double Drive=Pose.Effort*Pose.Blend;
    if(bUnderwaterSound)
    {
        if(WasUnder || !Subsurface)return;
        TownSound::Play(Player.Get(),Player->GetActorLocation(),TownSound::ECue::Bubbles,.37f);
    }
    else
    {
        // The two hands catch together a quarter of the way through SwimPose.
        if(Subsurface || Depth>22. || Drive<.18 || PreviousCycle>=.25 || Pose.Cycle<.25)return;
        TownSound::Play(Player.Get(),Player->GetActorLocation(),TownSound::ECue::Splash,float(.42*Drive));
    }
    if(bAuditWater)
        UE_LOG(LogTemp,Display,TEXT("ValeWater cue=%s drive=%.3f cycle=%.3f depth_cm=%.1f"),
            bUnderwaterSound?TEXT("dive"):TEXT("stroke"),Drive,Pose.Cycle,Depth);
}
