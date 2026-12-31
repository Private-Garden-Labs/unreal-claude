#include "ValeNeighbourMesh.h"

#include "TownSound.h"
#include "Components/StaticMeshComponent.h"
#include "Engine/SkeletalMesh.h"
#include "Engine/StaticMesh.h"
#include "Materials/MaterialInterface.h"
#include "Math/RotationMatrix.h"
#include "ProceduralMeshComponent.h"

using Weirfold::Village::Deed;
using Weirfold::Village::Spot;

namespace ValeTrade
{
static double Ease(double A,double B,double T)
{
    const double U=FMath::Clamp((T-A)/(B-A),0.,1.);
    return U*U*(3.-2.*U);
}

// Up between A and B, down again between C and D.
static double Swell(double A,double B,double C,double D,double T) { return Ease(A,B,T)-Ease(C,D,T); }

static UStaticMeshComponent* Prop(UValeNeighbourMesh& Body,const TCHAR* Name)
{
    const FString Model=FString(TEXT("SM_WF_Resident_"))+Name;
    auto* Asset=LoadObject<UStaticMesh>(nullptr,*(TEXT("/Game/Vale/Hamlet/Residents/")+Model+TEXT(".")+Model));
    if (!ensure(Asset)) return nullptr;
    auto* Piece=NewObject<UStaticMeshComponent>(Body.GetOwner());
    Piece->SetMobility(EComponentMobility::Movable);
    Piece->SetupAttachment(&Body);
    Piece->SetStaticMesh(Asset);
    Piece->SetCollisionEnabled(ECollisionEnabled::NoCollision);
    Piece->SetGenerateOverlapEvents(false);
    Piece->SetCanEverAffectNavigation(false);
    Piece->SetVisibility(false);
    Piece->SetCullDistance(3300.f);
    Piece->RegisterComponent();
    return Piece;
}

struct FKnot { FVector At; double Radius; FLinearColor Tint; };

// A round, tapering length of wood or line drawn through its knots.
static UProceduralMeshComponent* Length(UValeNeighbourMesh& Body,const TArray<FKnot>& Knots,int32 Sides)
{
    auto* Finish=LoadObject<UMaterialInterface>(nullptr,TEXT("/Game/Vale/Hamlet/Finishes/M_WF_Cloth.M_WF_Cloth"));
    if (!ensure(Finish) || Knots.Num()<2) return nullptr;
    TArray<FVector> P,N;
    TArray<int32> Faces;
    TArray<FColor> C;
    TArray<FVector2D> UV;
    TArray<FProcMeshTangent> T;
    FVector Side=FVector::ZeroVector;
    double Along=0.;
    for (int32 I=0; I<Knots.Num(); ++I)
    {
        const FVector Way=(Knots[FMath::Min(I+1,Knots.Num()-1)].At-Knots[FMath::Max(I-1,0)].At).GetSafeNormal();
        // Carry the last ring round the bend, so that a curl does not twist.
        Side=I?(Side-Way*(Side|Way)).GetSafeNormal():FVector::CrossProduct(Way,FMath::Abs(Way.Y)<.9?FVector::RightVector:FVector::UpVector).GetSafeNormal();
        if (I) Along+=FVector::Dist(Knots[I].At,Knots[I-1].At);
        for (int32 K=0; K<=Sides; ++K)
        {
            const FVector Out=Side.RotateAngleAxis(360.*K/Sides,Way);
            P.Add(Knots[I].At+Out*Knots[I].Radius);
            N.Add(Out);
            C.Add(Knots[I].Tint.ToFColor(false));
            UV.Add(FVector2D(double(K)/Sides,Along*.05));
            T.Add(FProcMeshTangent(Way,false));
        }
    }
    auto Face=[&](int32 A,int32 B,int32 D)
    {
        if ((((P[B]-P[D])^(P[A]-P[D]))|(N[A]+N[B]+N[D]))<0.) Swap(B,D);
        Faces.Append({A,B,D});
    };
    for (int32 I=0; I+1<Knots.Num(); ++I)
        for (int32 K=0; K<Sides; ++K)
        {
            const int32 A=I*(Sides+1)+K,B=A+Sides+1;
            Face(A,B,A+1);
            Face(B,B+1,A+1);
        }
    auto* Piece=NewObject<UProceduralMeshComponent>(Body.GetOwner());
    Piece->SetMobility(EComponentMobility::Movable);
    Piece->SetupAttachment(&Body);
    Piece->SetCollisionEnabled(ECollisionEnabled::NoCollision);
    Piece->SetGenerateOverlapEvents(false);
    Piece->SetCanEverAffectNavigation(false);
    Piece->SetVisibility(false);
    Piece->SetCullDistance(3300.f);
    Piece->RegisterComponent();
    Piece->CreateMeshSection(0,P,Faces,N,UV,C,T,false);
    Piece->SetMaterial(0,Finish);
    return Piece;
}

// A hazel stick with a horn head, turned over far enough to hold a ewe.
static UProceduralMeshComponent* Crook(UValeNeighbourMesh& Body)
{
    const FLinearColor Hazel(.155f,.083f,.038f),Horn(.31f,.215f,.115f);
    TArray<FKnot> K{{{0.,0.,0.},.2,Horn},{{0.,0.,.6},1.15,Horn},{{0.,0.,5.},1.25,Horn},{{0.,0.,5.1},1.2,Hazel}};
    for (int32 I=1; I<=9; ++I)
    {
        const double Z=5.+13.*I;
        // Hazel is never quite straight, and swells a little where a twig was.
        K.Add({{.7*FMath::Sin(.041*Z),.55*FMath::Sin(.057*Z+.8),Z},I%3?1.2:1.42,Hazel*(I%2?1.f:.84f)});
    }
    const FVector Neck=K.Last().At;
    K.Add({Neck+FVector(0.,0.,.2),1.5,Horn});
    for (int32 I=0; I<=17; ++I)
    {
        const double A=FMath::DegreesToRadians(-28.+15.4*I);
        const double Wide=8.2-.09*I;
        K.Add({Neck+FVector(0.,7.4-Wide*FMath::Cos(A),12.+Wide*FMath::Sin(A)),1.5-.047*I,Horn*(1.f-.012f*I)});
    }
    K.Add({K.Last().At+FVector(0.,.4,-.5),.1,Horn});
    return Length(Body,K,9);
}

constexpr double RodLength=324.;
// The top of the rod bends under its own weight. X points up from the rod.
static double Droop(double Z) { return -19.*FMath::Pow(Z/RodLength,2.6); }

static UProceduralMeshComponent* Rod(UValeNeighbourMesh& Body)
{
    const FLinearColor Ash(.27f,.165f,.075f),Grip(.075f,.041f,.022f),Whipping(.19f,.035f,.02f);
    TArray<FKnot> K{{{0.,0.,-7.},.2,Grip},{{0.,0.,-6.6},1.55,Grip},{{0.,0.,58.},1.5,Grip},{{0.,0.,58.1},1.25,Ash}};
    for (int32 I=1; I<=14; ++I)
    {
        const double Z=58.+(RodLength-58.)*I/14.;
        const double R=FMath::Lerp(1.25,.24,double(I)/14.);
        if (I%4==0)
        {
            // Thread whipping where the line runs along the wood.
            for (double D:{-2.1,-2.,2.,2.1})
                K.Add({{Droop(Z+D),0.,FMath::Min(Z+D,RodLength)},R+(FMath::Abs(D)<2.05?.16:0.),FMath::Abs(D)<2.05?Whipping:Ash});
            continue;
        }
        K.Add({{Droop(Z),0.,Z},R,Ash*(I%2?1.f:.9f)});
    }
    return Length(Body,K,8);
}
}

void UValeNeighbourMesh::Settle(int32 Index,bool bEcho,const FTransform* Room)
{
    Local=Index;
    // The shared solver knows two rigs by their first wearer. Only the
    // TwinBlast rig has lid joints, so only that index changes anything.
    Who=bEcho?0:1;
    Fit();
    const auto* Asset=GetSkeletalMeshAsset();
    if (Asset)
    {
        const auto& Ref=Asset->GetRefSkeleton();
        const auto& Bones=Ref.GetRefBonePose();
        auto Point=[&](const FPart& Piece)
        {
            FTransform T=FTransform::Identity;
            for (int32 J=Piece.Joint; J!=INDEX_NONE; J=Ref.GetParentIndex(J)) T=T*Bones[J];
            return T.GetTranslation();
        };
        if (bRig)
        {
            Hip=Point(Leg[0].Upper).Z;
            Waist=Point(Spine).Z;
            const FVector Joint=Point(Arm[0].Upper);
            Shoulder=Joint.Z;
            Wide=FMath::Abs(Joint.X);
            Front=Joint.Y;
            Reach=FVector::Dist(Point(Arm[0].Upper),Point(Arm[0].Lower))+
                  FVector::Dist(Point(Arm[0].Lower),Point(Arm[0].Hand));
        }
    }
    Eyes=bEcho?155.:170.;
    if (Index==Weirfold::Village::Shepherd || Index==Weirfold::Village::Fisher)
    {
        const bool bRod=Index==Weirfold::Village::Fisher;
        Pole=bRod?ValeTrade::Rod(*this):ValeTrade::Crook(*this);
        // Long enough to go under at any height of the Mere.
        if (bRod) Line=ValeTrade::Length(*this,{{{0.,0.,0.},.11,FLinearColor(.4f,.37f,.31f)},
            {{0.,0.,-330.},.11,FLinearColor(.4f,.37f,.31f)}},3);
        if (Line.IsValid()) Line->SetCastShadow(false);
    }
    if (Room)
    {
        bHasRoom=true;
        Bed=*Room;
        Throw=ValeTrade::Prop(*this,bEcho?TEXT("Coverlet"):TEXT("MillersPlaid"));
        if (Throw.IsValid())
        {
            Throw->SetAbsolute(true,true,true);
            Throw->SetWorldTransform(Bed);
            Throw->SetCullDistance(5000.f);
        }
    }
    for (USceneComponent* Child:GetAttachChildren())
        if (Child && Child->ComponentHasTag(TEXT("Vale.Headwear")))
            Hat=Cast<UStaticMeshComponent>(Child);
    Phase=1.73f*Index;
    Clock=.61*Index;
}

float UValeNeighbourMesh::WalkRate(double CentimetresPerSecond) const
{
    // The same measured sole travel as UValeResidentMesh::GaitRate.
    return float(CentimetresPerSecond/((Who==1?173.6:164.9)*GetComponentScale().Z));
}

void UValeNeighbourMesh::Greet(bool bHand)
{
    NodAt=Clock;
    bWave=bHand;
}

void UValeNeighbourMesh::Layer(int32 Side,const FVector& Point,double Curl,double Weight,
                               const FVector& Along,const FVector& Thumb)
{
    if (Weight<.004) return;
    FReach& Hand=Pose.Hands[Side];
    if (Hand.Weight<.01f)
    {
        SetGrip(Side,Point,Curl,Weight,Along,Thumb);
        return;
    }
    const double Mix=FMath::Min(Weight,1.);
    const float Held=Hand.Weight;
    SetGrip(Side,FMath::Lerp(Hand.Contact,Point,Mix),FMath::Lerp(double(Hand.Curl),Curl,Mix),
            FMath::Max(double(Held),Mix),FMath::Lerp(Hand.Along,Along.GetSafeNormal(),Mix),
            FMath::Lerp(Hand.Across,Thumb.GetSafeNormal(),Mix));
}

void UValeNeighbourMesh::Knock(const FVector& Contact,double Pulse)
{
    if (Pulse>.72 && LastPulse<=.72 && Clock-LastWork>.31 && WorkWeight>.9f)
    {
        LastWork=Clock;
        TownSound::Play(GetOwner(),GetComponentTransform().TransformPosition(Contact),TownSound::ECue::Timber,.13f);
    }
    LastPulse=Pulse;
}

void UValeNeighbourMesh::Stoop(double Limit)
{
    // The benches are one height and the bodies are not. Bend from the waist
    // just far enough for each palm to arrive, by the solver's own geometry.
    double Extra=0.,Knees=0.;
    for (int32 Side=0; Side<2; ++Side)
    {
        const FReach& Hand=Pose.Hands[Side];
        if (Hand.Weight<.01f) continue;
        const double Sign=Side==0?1.:-1.;
        const FVector Palm=Hand.Along.Cross(Hand.Across).GetSafeNormal();
        const FVector Wrist=Hand.Contact-(6.15*Hand.Along-3.05*Sign*Palm)*Reach/50.;
        auto Short=[&](double More)
        {
            const double A=FMath::DegreesToRadians(.85*(Pose.Lean+More));
            const double Torso=Shoulder-Waist;
            const FVector Joint(Sign*Wide,Front+Torso*FMath::Sin(A)-.42*Pose.Squat+Pose.Lunge,
                                Waist+Torso*FMath::Cos(A)-Pose.Squat);
            return FVector::Dist(Wrist,Joint)-.96*Reach;
        };
        if (Short(0.)<=0.) continue;
        double Low=0.,High=Limit;
        for (int32 I=0; I<8; ++I)
        {
            const double Middle=.5*(Low+High);
            (Short(Middle)>0.?Low:High)=Middle;
        }
        const double Share=ValeTrade::Ease(0.,1.,Hand.Weight);
        Extra=FMath::Max(Extra,High*Share);
        // The tallest also give a little at the knee.
        Knees=FMath::Max(Knees,FMath::Clamp(1.15*Short(Limit),0.,11.)*Share);
    }
    Pose.Lean+=Extra;
    Pose.Squat+=Knees;
    Pose.Lunge+=.42*Knees;
    Pose.HeadPitch+=.45*Extra;
}

void UValeNeighbourMesh::Work(const FConduct& Now,float Dt)
{
    using ValeTrade::Ease;
    using ValeTrade::Swell;
    const bool bSame=Now.Work==Doing && Now.Where==Site;
    if (bFirst && Now.bSettled)
    {
        Doing=Now.Work;
        Site=Now.Where;
        WorkWeight=1.f;
        Seated=Now.bSeat?1.f:0.f;
    }
    else if (!bSame && WorkWeight<=.01f && Seated<=.01f)
    {
        // Put one task down before picking up the next.
        Doing=Now.Work;
        Site=Now.Where;
    }
    const bool bDoing=Now.bSettled && bSame && !Now.bInBed && !Asleep();
    WorkWeight=FMath::FInterpConstantTo(WorkWeight,bDoing?1.f:0.f,Dt,1.9f);
    Seated=FMath::FInterpConstantTo(Seated,bDoing && Now.bSeat?1.f:0.f,Dt,.83f);
    Attentive=FMath::FInterpTo(Attentive,Now.bEngaged || Now.bSpeaking?1.f:0.f,Dt,5.f);
    Speed=FMath::FInterpTo(Speed,Now.bEngaged || Now.bSpeaking?.21f:1.f,Dt,4.f);
    Phase+=Dt*Speed;

    const double T=Phase;
    const double W=Ease(0.,.95,WorkWeight);
    const double Calm=1.-.87*Attentive;
    // World heights of a counter or a rail, seen from a scaled body.
    const double S=1./GetComponentScale().Z;
    const FVector Forward=FVector::YAxisVector, Up=FVector::ZAxisVector;
    auto Inward=[](int32 Side){ return FVector(Side==0?-1.:1.,0.,0.); };
    auto Out=[](int32 Side){ return Side==0?1.:-1.; };

    // Breath and a slow change of weight, on top of the resting clip.
    Pose.Lean+=.34*FMath::Sin(1.63*Clock+Local);
    if (!Now.bWalking)
    {
        Pose.Roll+=.85*FMath::Sin(.41*Clock+1.7*Local)*(1.-Seated);
        Pose.Turn+=1.5*FMath::Sin(.23*Clock+.9*Local);
    }

    // The root stays in front of the seat. The pelvis goes back and down
    // over planted feet, with a lean in the middle of the movement.
    FVector Low=FVector::ZeroVector;
    if (Seated>0.f)
    {
        const double Sit=Ease(0.,1.,Seated);
        const double Drop=FMath::Max(0.,Hip-(Site==Spot::Square?61.:56.)*S)*Sit;
        const double Back=39.*S*Sit;
        Pose.Squat+=Drop;
        Pose.Lunge+=.42*Drop-Back;
        Pose.Lean+=4.*Sit+19.*FMath::Sin(UE_DOUBLE_PI*Seated);
        Low=FVector(0.,-Back,-Drop);
    }

    const bool bStaff=(Doing==Deed::Tend && Site==Spot::Fold) || Doing==Deed::Fish;
    bToolHand=bStaff && W>.05;
    if (!bStaff || WorkWeight<=.62f) PutDown();
    if (W<=.002) return;
    const double Chest=Shoulder-30.;

    switch (Doing)
    {
        case Deed::Sell:
        {
            // Rest both hands on the board, straighten the goods, offer one.
            const double Top=(Local==Weirfold::Village::Fisher?79.:81.7)*S;
            const double Beat=FMath::Fmod(T,9.3);
            const double Tidy=Swell(1.,1.9,3.8,4.7,Beat)*Calm;
            const double Offer=Swell(5.7,6.4,7.5,8.4,Beat)*Calm;
            Pose.Lean+=W*(9.+4.*Tidy-3.*Offer);
            Pose.HeadPitch-=W*(4.+15.*Tidy);
            Pose.HeadYaw+=W*Calm*(1.-Tidy)*13.*FMath::Sin(.47*T+Local);
            SetGrip(0,FVector(17.-5.*Tidy,34.+6.*Tidy+2.*Tidy*FMath::Sin(4.1*T),Top+4.),.09,W,Forward,Inward(0));
            SetGrip(1,FVector(-17.+6.*Tidy*FMath::Sin(2.3*T),34.+7.*Tidy,Top+4.),.09,W,Forward,Inward(1));
            Layer(1,FVector(-13.,43.,Top+27.),.12,W*Offer,FVector(.1,1.,.2),FVector(-1.,0.,.25));
            break;
        }
        case Deed::Bake:
        {
            // Lean into the dough with the heels of both hands, then fold it.
            const double Top=81.7*S;
            const double Beat=FMath::Fmod(T,11.2);
            const double Fold=Swell(8.3,8.9,10.1,10.8,Beat);
            const double Push=(.5-.5*FMath::Cos(3.7*T))*(1.-Fold)*Calm;
            Pose.Lean+=W*(9.+6.*Push);
            Pose.HeadPitch-=W*Calm*(19.+3.*Push);
            Pose.Roll+=W*1.7*Push*FMath::Sin(1.85*T);
            for (int32 Side=0; Side<2; ++Side)
                SetGrip(Side,FVector(Out(Side)*(9.+2.*Push-3.*Fold),35.+9.*Push-3.*Fold,Top+7.-2.5*Push+11.*Fold),
                        .18+.5*Fold,W,FVector(-Out(Side)*.25,1.,-.15),Inward(Side));
            break;
        }
        case Deed::Work:
        {
            if (Site==Spot::Barn)
            {
                // Brace the board with one hand. Four taps, then a look at it.
                const double Beat=FMath::Fmod(T,6.1);
                const double Tapping=Swell(.2,.6,3.3,3.7,Beat)*Calm;
                const double Tap=Tapping*FMath::Max(0.,FMath::Sin(8.4*Beat-1.7));
                Pose.Lean+=W*(2.+2.*Tap+5.*(1.-Tapping)*Calm);
                Pose.HeadPitch-=W*Calm*8.;
                Pose.Turn+=W*(4.-7.*Tap);
                SetGrip(0,FVector(17.,34.,Chest+7.),.03,W,FVector(-.12,.35,1.),Inward(0)+FVector(0.,.2,0.));
                const FVector Hammer(-9.,22.+12.*Tap,Chest+10.+4.*(1.-Tap));
                SetGrip(1,Hammer,.93,W,FVector(.25,1.,.1),Up);
                Knock(Hammer,Tap);
                break;
            }
            // Plane along the stave from right to left. At home it is a blade
            // on a stone, so the stroke is shorter.
            const double Top=82.*S;
            const double Span=Site==Spot::Loft?25.:9.;
            const double Beat=FMath::Fmod(T,13.4);
            const double Check=Swell(9.1,9.9,12.3,13.2,Beat);
            const double Cycle=FMath::Fmod(T,1.72)/1.72;
            const double Stroke=(Cycle<.56?Ease(0.,.56,Cycle):1.-Ease(.56,1.,Cycle))*2.-1.;
            const double Lift=Cycle<.56?0.:FMath::Sin(UE_DOUBLE_PI*(Cycle-.56)/.44);
            const double X=Span*Stroke*Calm*(1.-Check);
            Pose.Lean+=W*(11.+3.*Check);
            Pose.Turn-=W*X*.45;
            Pose.Roll-=W*X*.09;
            Pose.HeadPitch-=W*Calm*(17.+4.*Check);
            Pose.HeadYaw-=W*X*.35;
            for (int32 Side=0; Side<2; ++Side)
                SetGrip(Side,FVector(X+Out(Side)*8.5,38.,Top+7.+3.*Lift*Calm),.74-.6*Check,W,
                        FVector(-Out(Side)*.42,1.,-.05),Inward(Side));
            break;
        }
        case Deed::Mend:
        {
            if (Site==Spot::Bridge)
            {
                // Down on the heels to sound a plank, then up to try the next.
                const double Beat=FMath::Fmod(T,14.6);
                const double Down=Swell(.4,1.9,9.7,11.3,Beat)*(1.-.9*Attentive);
                const double Tap=Down*Swell(2.4,2.7,8.6,9.,Beat)*FMath::Max(0.,FMath::Sin(7.3*Beat));
                Pose.Squat+=W*Down*.53*Hip;
                Pose.Lean+=W*(3.+25.*Down);
                Pose.HeadPitch-=W*(12.-5.*Down);
                const FVector Centre(0.,-.22*Hip*Down*W,-.53*Hip*Down*W);
                SetGrip(0,FMath::Lerp(FVector(14.,19.,Chest-24.),FVector(17.,38.,Chest-38.),Down)+Centre*FVector(1.,.5,1.),
                        .3,W*Down,FVector(-.1,1.,-.7),Inward(0));
                const FVector Mallet=FVector(-9.,40.,Chest-40.+9.*(1.-Tap))+Centre*FVector(1.,.5,1.);
                SetGrip(1,Mallet,.93,W*Down,FVector(.1,1.,-.45),FVector(.3,.2,1.));
                Knock(Mallet,Tap);
                break;
            }
            // One hand holds the knot. The other draws the twine through.
            const double Beat=FMath::Fmod(T+.2*FMath::Sin(.7*T),4.9);
            const double Draw=Swell(.7,1.6,2.1,3.,Beat)*Calm;
            const double Tuck=Swell(2.9,3.4,3.9,4.5,Beat)*Calm;
            const bool bNet=Site==Spot::Shore;
            const FVector Knot=bNet?FVector(3.,38.,Chest-1.):FVector(2.,29.,Chest-13.)+Low;
            Pose.Lean+=W*(bNet?5.+2.*Tuck:8.+3.*Tuck);
            Pose.HeadPitch-=W*Calm*(bNet?9.:21.);
            Pose.HeadYaw-=W*5.*Draw;
            Pose.Turn+=W*4.*Draw;
            SetGrip(0,Knot+FVector(5.,0.,-1.5*Tuck),.76,W,FVector(-.35,1.,.1),Up);
            SetGrip(1,Knot+FVector(-7.-19.*Draw,1.-6.*Draw,2.+8.*Draw-3.*Tuck),.71,W,FVector(.4-.3*Draw,1.,-.05),Up);
            break;
        }
        case Deed::Fish:
        {
            // A plain ash pole. Lift it now and then to feel for a bite.
            const double Beat=FMath::Fmod(T,12.7);
            const double Lift=Swell(7.8,8.5,9.1,10.7,Beat)*Calm;
            const double Pitch=FMath::DegreesToRadians(21.+16.*Lift+1.2*FMath::Sin(.9*T));
            const double Sweep=.13+.06*FMath::Sin(.31*T);
            const FVector Along=FVector(Sweep,FMath::Cos(Pitch),FMath::Sin(Pitch)).GetSafeNormal();
            const FVector Butt(-15.,1.,Chest-29.);
            Pose.Lean+=W*(3.-4.*Lift);
            Pose.Turn-=W*5.;
            Pose.HeadPitch-=W*Calm*9.;
            Pose.HeadYaw+=W*Calm*11.*FMath::Sin(.29*T);
            SetGrip(1,Butt+16.*Along,.94,W,FVector(.55,.6,-.2),Along);
            SetGrip(0,Butt+45.*Along,.9,W,FVector(-.75,.55,.1),Along);
            if (Pole.IsValid())
            {
                const FTransform Held(FRotationMatrix::MakeFromZX(Along,Up).ToQuat(),Butt);
                Pole->SetRelativeTransform(Held);
                Pole->SetVisibility(WorkWeight>.62f);
                if (Line.IsValid())
                {
                    // The line hangs from the tip and drifts with the water.
                    const FVector Tip=Held.TransformPosition(FVector(ValeTrade::Droop(ValeTrade::RodLength),0.,ValeTrade::RodLength));
                    Line->SetRelativeLocationAndRotation(Tip,FRotator(1.3*FMath::Sin(.43*T),0.,1.8*FMath::Sin(.29*T+1.)));
                    Line->SetVisibility(WorkWeight>.62f);
                }
            }
            break;
        }
        case Deed::Tend:
        {
            const double Beat=FMath::Fmod(T,11.8);
            if (Site==Spot::Fold)
            {
                // Lean on the staff and count heads with the free hand.
                const FVector Foot(-29.,25.,0.);
                const FVector Hold(-22.,23.,Chest+4.+.6*FMath::Sin(1.6*T));
                const FVector Stick=(Hold-Foot).GetSafeNormal();
                const double Count=Swell(3.,3.9,7.9,9.,Beat)*Calm;
                Pose.Lean+=W*3.;
                Pose.Roll-=W*1.6;
                Pose.HeadPitch-=W*Calm*4.;
                Pose.HeadYaw+=W*Calm*(24.*FMath::Sin(.33*T)*(1.-Count)+Count*15.*FMath::Sin(1.1*Beat));
                SetGrip(1,Hold,.93,W,FVector(.12,1.,.1),Stick);
                SetGrip(0,FVector(13.-7.*FMath::Sin(1.1*Beat),42.,Chest+9.+1.8*FMath::Sin(6.1*T)),.34,W*Count,
                        FVector(-.12,1.,.16),FVector(-.55,.1,1.));
                if (Pole.IsValid())
                {
                    // The open side of the crook faces away from the body.
                    Pole->SetRelativeTransform(FTransform(FRotationMatrix::MakeFromZY(Stick,FVector(-.75,.66,0.)).ToQuat(),Foot));
                    Pole->SetVisibility(WorkWeight>.62f);
                }
                break;
            }
            // Feel about in the straw with one hand and gather into the apron.
            const double Search=Swell(.6,1.6,3.6,4.5,Beat)*Calm;
            const double Stow=Swell(4.4,5.2,6.6,7.5,Beat)*Calm;
            Pose.Lean+=W*(5.+9.*Search);
            Pose.HeadPitch-=W*Calm*(12.+8.*Search);
            Pose.Turn+=W*4.*Search;
            SetGrip(0,FVector(9.,21.,Chest-24.),.41,W,FVector(-.9,.6,0.),FVector(0.,.7,1.));
            SetGrip(1,FMath::Lerp(FVector(-13.,27.,Chest-13.),FVector(-10.+3.*FMath::Sin(2.7*T),41.,Chest-15.),Search)+
                    FVector(9.,-6.,-7.)*Stow,.3+.24*Stow,W,FVector(.3,1.,-.3),FVector(.6,0.,1.));
            break;
        }
        case Deed::Draw:
        {
            // Both hands stay on the fixed crank. The back does the work.
            const double Beat=FMath::Fmod(T,8.9);
            const double Heave=Swell(.2,1.,6.3,7.2,Beat)*(.5+.5*FMath::Sin(2.9*T))*Calm;
            Pose.Lean+=W*(5.+7.*Heave);
            Pose.Squat+=W*(1.5+5.*Heave);
            Pose.Roll+=W*2.*Heave;
            Pose.HeadPitch-=W*Calm*12.;
            for (int32 Side=0; Side<2; ++Side)
                SetGrip(Side,FVector(-4.5+Out(Side)*6.3,43.,127.7)*S,.96,W,FVector(-Out(Side)*.12,1.,.12),Inward(Side));
            break;
        }
        case Deed::Watch:
        {
            // Both hands on the coping, eyes going slowly up and down the water.
            const double Beat=FMath::Fmod(T,15.);
            const double Peer=Swell(5.,6.4,9.8,11.5,Beat)*Calm;
            Pose.Lean+=W*(11.+5.*Peer);
            Pose.HeadPitch-=W*Calm*(9.+9.*Peer);
            Pose.HeadYaw+=W*Calm*27.*FMath::Sin(.26*T);
            for (int32 Side=0; Side<2; ++Side)
                SetGrip(Side,FVector(Out(Side)*20.,49.*S,98.*S),.13,W,FVector(-Out(Side)*.16,1.,.05),Inward(Side));
            break;
        }
        case Deed::Eat:
        {
            const double Beat=FMath::Fmod(T,7.1);
            const double Bite=Swell(.6,1.5,2.2,3.1,Beat)*(1.-.94*Attentive);
            const FVector Lap=FVector(0.,29.,Hip+11.)+Low;
            const FVector Mouth=FVector(-3.,17.,Shoulder+9.)+Low;
            Pose.HeadPitch-=W*(5.+5.*Bite+1.6*Swell(3.,3.3,5.9,6.4,Beat)*FMath::Sin(9.*T));
            Pose.HeadYaw+=W*Calm*(1.-Bite)*17.*FMath::Sin(.39*T);
            SetGrip(0,Lap+FVector(8.,0.,0.),.44,W,FVector(-.65,1.,0.),FVector(.2,-.2,1.));
            SetGrip(1,FMath::Lerp(Lap+FVector(-7.,0.,2.),Mouth,Bite),.52,W,
                    FMath::Lerp(FVector(.6,1.,0.),FVector(.75,-.35,.6),Bite),FVector(.2,.1,1.));
            break;
        }
        case Deed::Shelter:
        {
            // Arms folded, then hands rubbed warm. A look out from the eaves.
            const double Beat=FMath::Fmod(T+3.1*Local,16.3);
            const double Rub=Swell(8.8,9.7,13.6,14.7,Beat);
            const double Slide=2.7*FMath::Sin(8.3*T)*Rub*Calm;
            Pose.HeadPitch+=W*Calm*(6.*Swell(2.,3.2,5.6,7.,Beat)-7.*Rub);
            Pose.HeadYaw+=W*Calm*16.*FMath::Sin(.34*T+Local);
            Pose.Lean+=W*(1.+3.*Rub);
            const FVector Palms(0.,27.,Chest-6.);
            SetGrip(0,FMath::Lerp(FVector(-11.,20.,Chest+1.),Palms+FVector(1.6,Slide,0.),Rub),.22*(1.-Rub),W,
                    FMath::Lerp(FVector(-1.,.12,.05),FVector(-.1,1.,.35),Rub),Up);
            SetGrip(1,FMath::Lerp(FVector(11.,23.,Chest-5.),Palms+FVector(-1.6,-Slide,0.),Rub),.22*(1.-Rub),W,
                    FMath::Lerp(FVector(1.,.12,.05),FVector(.1,1.,.35),Rub),Up);
            break;
        }
        case Deed::Rest:
        {
            if (Now.bSeat || Seated>.2f)
            {
                // Palms on the thighs, watching the square go by.
                Pose.HeadYaw+=W*Calm*24.*FMath::Sin(.27*T);
                Pose.HeadPitch-=W*3.;
                for (int32 Side=0; Side<2; ++Side)
                    SetGrip(Side,FVector(Out(Side)*13.,30.,Hip+9.)+Low,.16,W,FVector(-Out(Side)*.2,1.,-.12),Inward(Side));
                break;
            }
            if (Site!=Spot::Home) break;
            if (Local==Weirfold::Village::Cooper)
            {
                // A few short passes of the blade over a stone on the bench.
                const double Stroke=FMath::Sin(4.6*T)*Calm;
                const double Top=82.*S;
                Pose.Lean+=W*10.;
                Pose.HeadPitch-=W*Calm*18.;
                SetGrip(0,FVector(9.,36.,Top+6.),.6,W,FVector(-.35,1.,0.),Inward(0));
                SetGrip(1,FVector(-8.+3.*Stroke,37.+6.*Stroke,Top+8.),.7,W,FVector(.4,1.,0.),Inward(1));
                break;
            }
            // Warm both palms at the hearth.
            const double Beat=FMath::Fmod(T,13.);
            const double Stoop=Swell(1.,2.4,6.2,7.8,Beat)*Calm;
            Pose.Lean+=W*(4.+9.*Stoop);
            Pose.Squat+=W*13.*Stoop;
            Pose.HeadPitch-=W*Calm*(11.+4.*Stoop);
            for (int32 Side=0; Side<2; ++Side)
                SetGrip(Side,FVector(Out(Side)*(13.+1.5*FMath::Sin(1.9*T)),36.,Chest-15.-12.*Stoop),.07,W,
                        FVector(-Out(Side)*.1,1.,.45),Inward(Side));
            break;
        }
        default:
            break;
    }
    if (Doing==Deed::Sell || Doing==Deed::Bake || Doing==Deed::Work || Doing==Deed::Mend || Doing==Deed::Draw ||
        Doing==Deed::Watch || (Doing==Deed::Rest && Local==Weirfold::Village::Cooper)) Stoop(16.);
}

void UValeNeighbourMesh::Talk(const FConduct& Now,float Dt)
{
    using ValeTrade::Swell;
    const FVector Low(0.,-.42*Pose.Squat+Pose.Lunge,-Pose.Squat);
    Voice=FMath::FInterpTo(Voice,Now.bSpeaking && !Asleep()?1.f:0.f,Dt,7.f);
    if (Voice>.01f)
    {
        // One open hand for each thought, changing sides, with rests between.
        const double Age=FMath::Max(0.,Clock-SpokeAt);
        const double Beat=FMath::Fmod(Age,3.2);
        const int32 Side=bToolHand?0:(FMath::FloorToInt(Age/3.2)+Local)&1;
        const double Sign=Side==0?1.:-1.;
        const double G=Voice*Swell(.14,.72,1.8,2.8,Beat);
        Pose.HeadPitch-=Voice*4.5*Swell(.2,.5,.6,1.,Beat);
        Pose.HeadYaw+=Voice*2.6*FMath::Sin(3.7*Age);
        Pose.Lean+=1.6*G;
        Pose.Turn+=Sign*5.*G;
        Layer(Side,FVector(Sign*(20.+4.*FMath::Sin(2.7*Age)),33.+3.*FMath::Sin(3.3*Age),
              Shoulder-31.+3.*FMath::Sin(2.1*Age+1.))+Low,.08,.96*G,FVector(-.2*Sign,1.,.3),FVector(Sign*.7,.05,1.));
    }
    const double Age=Clock-NodAt;
    if (Age<0. || Age>2.2 || Asleep()) return;
    Pose.HeadPitch-=8.*Swell(.12,.42,.5,.86,Age)+3.6*Swell(.86,1.08,1.14,1.44,Age);
    if (!bWave) return;
    const int32 Side=bToolHand?0:1;
    const double Sign=Side==0?1.:-1.;
    Layer(Side,FVector(Sign*(28.+2.*FMath::Sin(9.*Age)),19.,Shoulder+7.)+Low,.1,Swell(.1,.62,1.2,1.95,Age),
          FVector(Sign*(.12+.11*FMath::Sin(9.*Age)),.16,1.),FVector(-Sign,0.,0.));
}

void UValeNeighbourMesh::Look(const FConduct& Now,float Dt)
{
    using ValeTrade::Ease;
    double Goal=0.,Yaw=LookYaw;
    if (Now.bGaze && !Now.bInBed)
    {
        const FVector Aim=Now.Gaze-GetComponentLocation()-FVector(0.,0.,(Eyes-Pose.Squat)*GetComponentScale().Z);
        const FRotator Rotation=Aim.Rotation();
        Yaw=FRotator::NormalizeAxis(Rotation.Yaw-GetComponentRotation().Yaw-90.);
        // Behind the shoulder it is more natural not to look at all.
        Goal=Ease(158.,112.,FMath::Abs(Yaw))*(Now.bWalking?.8:1.);
        LookYaw=FMath::FInterpTo(LookYaw,FMath::Clamp(Yaw,-60.,60.),Dt,5.4);
        LookPitch=FMath::FInterpTo(LookPitch,FMath::Clamp(double(Rotation.Pitch),-24.,27.),Dt,5.4);
    }
    Heed=FMath::FInterpTo(Heed,float(Goal),Dt,4.4f);
    if (Heed>.01f)
    {
        Pose.Turn+=FMath::Clamp(LookYaw*.22,-12.,12.)*Heed*(1.-.4*Seated);
        Pose.HeadYaw=FMath::Lerp(Pose.HeadYaw,FMath::Clamp(LookYaw-Pose.Turn,-49.,49.),double(Heed));
        Pose.HeadPitch=FMath::Lerp(Pose.HeadPitch,FMath::Clamp(LookPitch+Pose.Lean,-34.,34.),double(Heed));
    }
    if (Who==1 || Now.Distance>900.) return;
    // The eyes arrive first and settle as the head catches up.
    const float Lead=float(FMath::Clamp((Yaw-LookYaw)/42.,-1.,1.)*Heed*.62);
    static const FName OutL(TEXT("eyeLookOutLeft")),InL(TEXT("eyeLookInLeft"));
    static const FName OutR(TEXT("eyeLookOutRight")),InR(TEXT("eyeLookInRight"));
    auto Aim=[this](FName Name,float Value)
    {
        if (FMath::Abs(GetMorphTarget(Name)-Value)>.01f) SetMorphTarget(Name,Value);
    };
    Aim(OutR,FMath::Max(0.f,Lead));
    Aim(InL,FMath::Max(0.f,Lead));
    Aim(OutL,FMath::Max(0.f,-Lead));
    Aim(InR,FMath::Max(0.f,-Lead));
}

void UValeNeighbourMesh::PutDown()
{
    for (auto* Held:{Pole.Get(),Line.Get()})
        if (Held && Held->IsVisible()) Held->SetVisibility(false);
}

void UValeNeighbourMesh::Live(const FConduct& Now,const FValeState& State,float Dt,const FHitResult* Foot)
{
    Clock+=Dt;
    bLastTalk=Now.bEngaged;
    // A seated or stooping body must keep its shape for as long as it is drawn.
    bNeedsPose=Now.Distance<5200. || Now.bInBed || Asleep() || Seated>0.f || Now.bSeat;
    if (!bNeedsPose)
    {
        PutDown();
        LastBeat=-1.;
        return;
    }
    Pose=FStance();
    Work(Now,Dt);
    Look(Now,Dt);
    Talk(Now,Dt);
    Night(Dt,Now.bInBed);
    Sound(State,Foot,Now.bWalking,Now.Distance);
    bFirst=false;
}
