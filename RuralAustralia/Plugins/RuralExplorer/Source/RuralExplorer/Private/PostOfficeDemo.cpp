#include "PostOfficeDemo.h"
#include "AgentHeadquarters.h"
#include "RegionServices.h"
#include "ExplorerViewport.h"
#include "Animation/AnimSequence.h"
#include "Components/CapsuleComponent.h"
#include "Components/PoseableMeshComponent.h"
#include "Components/SkeletalMeshComponent.h"
#include "Components/TextRenderComponent.h"
#include "Components/WidgetComponent.h"
#include "Engine/Engine.h"
#include "Engine/SkeletalMesh.h"
#include "Engine/TargetPoint.h"
#include "Engine/LocalPlayer.h"
#include "Engine/World.h"
#include "EngineUtils.h"
#include "GameFramework/Character.h"
#include "GameFramework/PlayerController.h"
#include "Misc/App.h"
#include "Rendering/DrawElements.h"
#include "Styling/CoreStyle.h"
#include "UnrealClient.h"
#include "Widgets/SLeafWidget.h"

DEFINE_LOG_CATEGORY_STATIC(LogPostOffice, Log, All);
namespace Wattle
{
    // Match the building generator's plan coordinates.
    FVector At(double X, double Y, double Z) { return {-Y,-X,Z}; }
    constexpr float FirstWait = 15.f;
    constexpr float Work = 60.f;
    constexpr float Browse = 15.f;
    float Ease(float From,float Until,float T)
    {
        const float X = FMath::Clamp((T-From)/(Until-From),0.f,1.f);
        return X*X*(3.f-2.f*X);
    }
    FLinearColor Ink(uint32 Rgb,float Alpha=1.f)
    {
        FLinearColor C=FLinearColor::FromSRGBColor(FColor((Rgb>>16)&255,(Rgb>>8)&255,Rgb&255));
        C.A=Alpha;
        return C;
    }
}

// A fixed-size Slate surface is rendered directly into each world-space glass pane.
// The local web preview is designed as a prop, with no HTML engine or network access.
class SStationPane final : public SLeafWidget
{
public:
    SLATE_BEGIN_ARGS(SStationPane) {}
    SLATE_END_ARGS()
    void Construct(const FArguments&, bool bInBrowser,TSharedPtr<FAgentSession> InSession)
    {
        bWeb=bInBrowser;
        Session=InSession;
        Offset=bWeb?Session->BrowserOffset:Session->TerminalOffset;
    }
    void Read(bool Active)
    {
        bReading=Active;
        Invalidate(EInvalidateWidgetReason::Paint);
    }
    float Scroll(int32 Steps)
    {
        Offset=FMath::Clamp(Offset+(bWeb && Session->Demo?-Steps:Steps)*(Session->Demo?152.f:138.f),0.f,MaxOffset());
        Invalidate(EInvalidateWidgetReason::Paint);
        (bWeb?Session->BrowserOffset:Session->TerminalOffset)=Offset;
        return Offset;
    }
    void Present(float InTime,float InPhase,int32 InPass)
    {
        if(!Session->Demo)Offset=bWeb?Session->BrowserOffset:Session->TerminalOffset;
        Time=InTime;
        Phase=InPhase;
        Pass=InPass;
        Invalidate(EInvalidateWidgetReason::Paint);
    }
    virtual FVector2D ComputeDesiredSize(float) const override { return {1600,1480}; }
    virtual int32 OnPaint(const FPaintArgs& Args,const FGeometry& G,const FSlateRect& Cull,
        FSlateWindowElementList& Out,int32 Z,const FWidgetStyle& Style,bool bEnabled) const override
    {
        using namespace Wattle;
        const FSlateBrush* White=FCoreStyle::Get().GetBrush("WhiteBrush");
        auto Rect=[&](float X,float Y,float W,float H,uint32 RGB,float A=1.f)
        {
            FSlateDrawElement::MakeBox(Out,Z++,G.ToPaintGeometry(FVector2f(W,H),FSlateLayoutTransform(FVector2f(X,Y))),White,
                ESlateDrawEffect::None,Ink(RGB,A));
        };
        auto Text=[&](float X,float Y,int32 Size,const FString& Line,uint32 RGB,bool Bold=false)
        {
            FSlateDrawElement::MakeText(Out,Z++,G.ToPaintGeometry(FVector2f(1600-X,154),FSlateLayoutTransform(FVector2f(X,Y))),
                Line,FCoreStyle::GetDefaultFontStyle(Bold ? "Bold" : "Regular",Size),ESlateDrawEffect::None,Ink(RGB));
        };
        const bool Claude=Session->Claude();
        const uint32 Rim=Claude?0xffc7a8:0xade2dc,Dark=Claude?0x281e1b:0x101f24;
        const uint32 Blue=Claude?0xff9a70:Session->Provider==EAgentProvider::OpenCode?0xbcabff:0x83d8ff;
        constexpr uint32 WhiteInk=0xf6f7ed,Green=0xabef9a,Muted=0xacc7c9;
        Rect(0,0,1600,1480,0x6bbfb8,.18f);
        for (int32 X : {0,1593}) Rect(X,0,7,1480,Rim,.96f);
        for (int32 Y : {0,1473}) Rect(0,Y,1600,7,Rim,.96f);
        for (int32 X : {0,1460}) for (int32 Y : {0,1464}) Rect(X,Y,140,16,WhiteInk,.94f);
        for (int32 I=0;I<19;++I) Rect(30,105+68*I,18,4,WhiteInk,.6f);
        Rect(10,9,1580,3,WhiteInk,.6f);
        Rect(66,72,1468,1284,Dark,bReading?1.f:.97f);
        if(!Session->Demo)
        {
            const auto& Run=Session->Bridge;
            const auto& History=bWeb?Run.Tools:Run.Lines;
            Text(120,105,56,bWeb?FString(TEXT("Tool activity")):Session->Name(),Blue,true);
            Text(1160,133,30,FString::Printf(TEXT("#%03d   /   %s"),Session->Id,*Run.State()),Green,true);
            Text(124,211,26,Session->ProjectName.Left(26)+TEXT("    /    ")+
                (Session->Context.IsEmpty()?Session->Location():Session->Context),Muted,true);
            Rect(120,272,1360,4,Rim,.4f);
            Out.PushClip(FSlateClippingZone(G.ToPaintGeometry(FVector2f(1354,939),FSlateLayoutTransform(FVector2f(120,286)))));
            if(!History.Num())
            {
                Text(127,392,44,TEXT("Ready for a task"),WhiteInk,true);
                Text(127,491,32,TEXT("Press F to write to this agent."),Green);
                Text(127,558,30,TEXT("The agent can edit files in the selected project."),Muted);
            }
            const int32 First=FMath::Max(0,History.Num()-20-FMath::RoundToInt(Offset/46.f));
            for(int32 I=0;I<20 && History.IsValidIndex(First+I);++I)
            {
                const FString& Line=History[First+I];
                Text(124,296+I*46,26,Line,Line.StartsWith(TEXT("> "))?Green:Line.StartsWith(TEXT("  /"))?Blue:WhiteInk);
            }
            Out.PopClip();
            Rect(120,1233,1360,3,Rim,.4f);
            Text(126,1266,28,Run.Busy()?TEXT("Working    /    F   Inspect or stop"):TEXT("F   Message agent    /    Enter   Send"),Green,true);
        }
        else if (!bWeb)
        {
            Text(125,112,71,Session->Name(),Blue,true);
            Text(1036,159,26,FString::Printf(TEXT("SESSION    /    %03d"),Session->Id),Muted,true);
            Rect(120,263,1360,4,Rim,.4f);
            Out.PushClip(FSlateClippingZone(G.ToPaintGeometry(FVector2f(1354,939),FSlateLayoutTransform(FVector2f(120,286)))));
            static const TCHAR* LogLines[]={
                TEXT(">  Check the API in both regions"),
                TEXT("$  git status --short"),TEXT("Working tree clean"),
                TEXT("$  ls services"),TEXT("api    cache    queue    web    worker"),
                TEXT("Reading services/api/health.ts"),
                TEXT("The existing endpoint only checks the database."),
                TEXT("Adding timeouts for the upstream requests."),
                TEXT("+  const timeout = AbortSignal.timeout(1500)"),
                TEXT("+  const results = await Promise.allSettled(probes)"),
                TEXT("Adding a test for unavailable services."),
                TEXT("$  npm test -- health"),TEXT("PASS    GET /health returns 200"),
                TEXT("PASS    Missing cache returns degraded"),
                TEXT("PASS    Upstream timeout returns 503"),
                TEXT("$  npm run typecheck"),TEXT("No type errors."),
                TEXT("Reviewing the changes in the web client."),
                TEXT("$  npm run dev -- --port 3000"),TEXT("Ready at http://localhost:3000"),
                TEXT("Starting three sub-agents...")};
            for(int32 I=0;I<UE_ARRAY_COUNT(LogLines);++I)
            {
                const float Top=312+Offset-(UE_ARRAY_COUNT(LogLines)-I)*76;
                if(Top>221 && Top<1225)Text(126,Top,32,LogLines[I],I==0?WhiteInk:I>=12&&I<=14?Green:Muted);
            }
            Text(126,312+Offset,34,TEXT("SUB-AGENTS"),WhiteInk,true);
            Rect(148,408+Offset,4,236,Muted,.72f);
            const TCHAR* Tasks[]={Claude?TEXT("API review"):TEXT("API tests"),Claude?TEXT("Schema tests"):TEXT("Type checks"),TEXT("Browser checks")};
            const float Fraction=FMath::Clamp(1.f+Phase/(Pass ? Work : FirstWait),0.f,1.f);
            for (int32 I=0;I<3;++I)
            {
                const float Y=421+Offset+I*99;
                const bool Done=I==0 ? Fraction>.29f : I==1 ? Fraction>.78f : Phase>10.f;
                const float Progress=FMath::Min(1.f,I==2 ? .11f+FMath::Max(Phase,0.f)*.088f : Fraction*(I==0 ? 3.5f : 1.28f));
                const uint32 C=Done ? Green : 0xf6bd6d;
                Rect(150,Y+24,56,4,Muted);
                Rect(217,Y+13,24,24,C);
                Text(277,Y-11,42,Tasks[I],WhiteInk);
                Rect(824,Y+20,295,10,0x546567);
                Rect(824,Y+20,295*Progress,10,C);
                Text(1186,Y-6,36,Done ? TEXT("passed") : (I==2 && Phase<0 ? TEXT("queued") : TEXT("working")),C);
            }
            Rect(120,749+Offset,1360,3,Rim,.38f);
            Text(126,797+Offset,38,Claude?TEXT(">  Verify regional API status"):TEXT(">  Build an API health dashboard"),WhiteInk,true);
            Text(126,904+Offset,32,TEXT("$   npm run test:preview"),Muted);
            FString StepText;
            if (Phase>=0) StepText=Phase<5 ? TEXT("Opening the local preview...") :
                Phase<10 ? TEXT("Checking both regions...") : TEXT("3 checks passed. Preview complete.");
            else
            {
                static const TCHAR* Steps[]={
                    TEXT("Reading API routes..."),TEXT("Testing the health endpoint..."),
                    TEXT("Checking the response schema..."),TEXT("Building the status table..."),
                    TEXT("Running the type checker..."),TEXT("Preparing the preview...")};
                StepText=Steps[FMath::Min(5,FMath::FloorToInt(Fraction*6.f))];
            }
            Text(126,997+Offset,38,StepText.Left(1+FMath::FloorToInt(FMath::Fmod(Time,Phase>=0 ? 5.f : Pass ? 10.f : 2.5f)*34)),Green);
            Text(126,1100+Offset,31,FString::Printf(TEXT("local  /  api-health     + %02d files     %02d:%02d"),
                1+FMath::FloorToInt(Fraction*8),int32(Time)/60,int32(Time)%60),WhiteInk);
            Out.PopClip();
            if(FMath::Frac(Time*1.6f)<.55f) Rect(121,1231,22,44,Blue);
            Text(1050,1240,22,TEXT("OFFLINE   /   PROTOTYPE"),Muted,true);
        }
        else
        {
            Rect(85,92,1430,1243,0xf5f8f6);
            Rect(85,92,1430,105,0xc7d4cb);
            Text(130,113,36,TEXT("<    >    +"),Dark,true);
            Rect(361,109,1087,68,0xf5f7f1);
            Text(403,116,29,FString::Printf(TEXT("localhost:3000/api/health?session=%d"),Session->Id),0x415a54);
            Out.PushClip(FSlateClippingZone(G.ToPaintGeometry(FVector2f(1428,1135),FSlateLayoutTransform(FVector2f(86,198)))));
            const float Y=232-Offset;
            Text(152,Y,54,TEXT("API health"),0x143c34,true);
            Text(1054,Y+23,26,TEXT("LOCAL PREVIEW"),0x475f57,true);
            Rect(145,Y+131,1293,459,0x103036);
            Text(197,Y+176,29,TEXT("P95 RESPONSE TIME    /    LAST 60 SECONDS"),Muted,true);
            Text(195,Y+245,56,TEXT("42 ms"),WhiteInk,true);
            constexpr int32 Total=RegionServices::Count*2;
            Text(1005,Y+280,25,FString::Printf(TEXT("%d / %d  HEALTHY"),Total,Total),Green,true);
            for(int32 I=0;I<60;++I)
            {
                const float Value=83+33*FMath::Sin(I*.61)+17*FMath::Cos(I*.24)+((I*7)%27);
                Rect(199+I*19.5f,Y+534-Value,13,Value,I>49 ? Green:Blue);
            }
            Text(157,Y+661,31,TEXT("SERVICE"),Dark,true);
            Text(884,Y+661,31,TEXT("US Region"),Dark,true);
            Text(1190,Y+661,31,TEXT("EU Region"),Dark,true);
            for(int32 I=0;I<RegionServices::Count;++I)
            {
                const float Top=Y+760+I*116;
                Rect(155,Top-26,1271,3,0xc2d5cb);
                Rect(161,Top+19,22,22,0x27855a);
                Text(217,Top,32,RegionServices::Nodes[I].Name,Dark);
                Text(893,Top,35,FString::Printf(TEXT("%d ms"),12+(I*7)%31),0x255f47);
                Text(1202,Top,35,FString::Printf(TEXT("%d ms"),15+(I*11)%26),0x255f47);
            }
            Text(155,Y+1695,27,TEXT("GET /health    /    HTTP 200    /    Simulated responses"),0x475f57);
            Out.PopClip();
        }
        // Separate histories. The terminal starts at the tail and the browser at the top.
        Rect(1482,302,9,888,0x81989b,.32f);
        const float Fraction=FMath::Clamp(Offset/FMath::Max(1.f,MaxOffset()),0.f,1.f);
        const float Progress=bWeb && Session->Demo ? Fraction:1.f-Fraction;
        Rect(1482,302+Progress*582,9,306,bWeb?0x296153:Blue);
        Text(86,1378,28,bReading ? TEXT("Mouse wheel    /    Scroll                         Left click    /    Unlock") :
            TEXT("Left click    /    Lock view"),WhiteInk,true);
        return Z;
    }
private:
    float MaxOffset() const
    {
        if(Session->Demo)return bWeb?668.f:1596.f;
        const int32 N=bWeb?Session->Bridge.Tools.Num():Session->Bridge.Lines.Num();
        return FMath::Max(0,N-20)*46.f;
    }
    float Offset=0;
    bool bReading=false;
    TSharedPtr<FAgentSession> Session;
    bool bWeb=false;
    float Time=0, Phase=-15.f;
    int32 Pass=0;
};
APostOfficeDemo::APostOfficeDemo()
{
    SetRootComponent(CreateDefaultSubobject<USceneComponent>(TEXT("Office")));
    PrimaryActorTick.bCanEverTick=true;
    PrimaryActorTick.TickGroup=TG_PostPhysics;
    SetActorEnableCollision(true);
}

FVector APostOfficeDemo::ScreenPosition(bool Web,float Spread) const
{
    if(bHall)return Wattle::At(Web?10+200*Spread:-210,0,206);
    if(bCompact)return Wattle::At(Web?-582+110*Spread:-704,1198,164);
    return Wattle::At(Web?298+200*Spread:78,1080,206);
}

int32 APostOfficeDemo::AgentId() const {return Session->Id;}
FVector APostOfficeDemo::Face() const
{
    return Body?Body->GetComponentLocation()+FVector(0,0,151):GetActorLocation();
}

bool APostOfficeDemo::HitPane(const FMinimalViewInfo& View,FVector Eye,const FCollisionQueryParams& Trace,double& Best,bool& Web) const
{
    if(!Body)return false;
    bool Found=false;
    const FVector Ray=View.Rotation.Vector();
    for(auto* Screen:{Transcript.Get(),Preview.Get()})
    {
        if(!Screen->IsVisible())continue;
        const FVector Normal=Screen->GetForwardVector();
        const double Dot=Ray.Dot(Normal);
        if(Dot>-.15)continue;
        const double Distance=(Screen->GetComponentLocation()-View.Location).Dot(Normal)/Dot;
        if(Distance<=0 || Distance>Best)continue;
        const FVector Hit=View.Location+Ray*Distance;
        const FVector Local=Screen->GetComponentTransform().InverseTransformPosition(Hit);
        if(FMath::Abs(Local.Y)>810 || FMath::Abs(Local.Z)>750)continue;
        if(GetWorld()->LineTraceTestByChannel(Eye,Hit,ECC_Visibility,Trace))continue;
        Web=Screen==Preview;
        Best=Distance;
        Found=true;
    }
    return Found;
}

void APostOfficeDemo::Read(bool Active,bool Web)
{
    if(Active)bReadingWeb=Web;
    bReading=Active;
    if(bReadingWeb && Active)
    {
        // Hold the preview fully open while the reader has focus.
        Elapsed=FMath::Clamp(Elapsed,Cycle?Wattle::Work+.7f:Wattle::FirstWait+.7f,
            (Cycle?Wattle::Work:Wattle::FirstWait)+Wattle::Browse-.7f);
        Preview->SetRelativeLocation(ScreenPosition(true));
        Preview->SetRelativeScale3D(FVector(PanelScale()));
    }
    (bReadingWeb?BrowserView:TerminalView)->Read(Active);
    (bReadingWeb?Preview:Transcript)->RequestRenderUpdate();
    UE_LOG(LogPostOffice,Display,TEXT("Session %d %s lock %d"),Session->Id,bReadingWeb?TEXT("browser"):TEXT("terminal"),Active);
}

void APostOfficeDemo::Scroll(int32 Steps)
{
    const float Position=(bReadingWeb?BrowserView:TerminalView)->Scroll(Steps);
    (bReadingWeb?Preview:Transcript)->RequestRenderUpdate();
    UE_LOG(LogPostOffice,Display,TEXT("Scroll %s %.0f"),bReadingWeb?TEXT("browser"):TEXT("terminal"),Position);
}

void APostOfficeDemo::ReadingView(FMinimalViewInfo& View,double Aspect) const
{
    const auto* Panel=bReadingWeb?Preview.Get():Transcript.Get();
    const double Distance=PanelScale()*720.;
    View.Location=Panel->GetComponentLocation()+Panel->GetForwardVector()*Distance;
    View.Rotation=(-Panel->GetForwardVector()).Rotation();
    View.AspectRatioAxisConstraint=AspectRatio_MaintainXFOV;
    View.bConstrainAspectRatio=false;
    const double HalfWidth=FMath::Max(800.,740.*Aspect)*1.055;
    View.FOV=View.DesiredFOV=FMath::RadiansToDegrees(2.*FMath::Atan(HalfWidth/720.));
}



UWidgetComponent* APostOfficeDemo::Pane(bool bWeb,TSharedPtr<SStationPane>& Content)
{
    auto* Panel=NewObject<UWidgetComponent>(this);
    Panel->SetupAttachment(GetRootComponent());
    Panel->SetRelativeLocation(ScreenPosition(bWeb));
    Panel->SetDrawSize(FVector2D(1600,1480));
    Panel->SetRelativeScale3D(FVector(PanelScale()));
    Panel->SetTwoSided(true);
    Panel->SetBackgroundColor(FLinearColor::Transparent);
    Panel->SetBlendMode(EWidgetBlendMode::Transparent);
    Panel->SetTranslucentSortPriority(4);
    Panel->SetCastShadow(false);
    Panel->SetCollisionEnabled(ECollisionEnabled::NoCollision);
    Panel->SetManuallyRedraw(true);
    Panel->SetSlateWidget(SAssignNew(Content,SStationPane,bWeb,Session));
    Panel->RegisterComponent();
    Panel->RequestRenderUpdate();
    return Panel;
}

void APostOfficeDemo::BeginPlay()
{
    Super::BeginPlay();
    using namespace Wattle;
    if(!Session.IsValid())return;
    bCompact=!bHall && Session->Slot==1;
    bStarted=!Session->Demo || Session->Started;
    Elapsed=Session->Elapsed;
    Cycle=Session->Cycle;
    if(bStarted && Session->LastSeen>=0)
        Elapsed+=GetWorld()->GetTimeSeconds()-Session->LastSeen;
    if(Elapsed>=(Cycle?Work:FirstWait)+Browse+.8f)
    {
        Elapsed-=(Cycle?Work:FirstWait)+Browse;
        ++Cycle;
        const int32 Skipped=FMath::FloorToInt(FMath::Max(0.f,Elapsed-.8f)/(Work+Browse));
        Elapsed-=Skipped*(Work+Browse);
        Cycle+=Skipped;
    }
    Transcript=Pane(false,TerminalView);
    Preview=Pane(true,BrowserView);
    Preview->SetVisibility(false);

    const bool Claude=Session->Claude();
    USkeletalMesh* Mesh=LoadObject<USkeletalMesh>(nullptr,Claude?
        TEXT("/Game/Characters/Paragon/Heroes/TwinBlast/Meshes/SKM_TwinBlast_ActionHero.SKM_TwinBlast_ActionHero"):
        TEXT("/Game/Characters/Echo/Meshes/SKM_Echo.SKM_Echo"));
    USkeletalMesh* HairAsset=Claude?nullptr:LoadObject<USkeletalMesh>(nullptr,TEXT("/Game/Characters/Echo/Meshes/SKM_Echo_Hair.SKM_Echo_Hair"));
    UAnimSequence* Anim=LoadObject<UAnimSequence>(nullptr,Claude?TEXT("/Game/PostOffice/Session_Idle_TwinBlast.Session_Idle_TwinBlast"):
        TEXT("/Game/PostOffice/PO_Idle.PO_Idle"));
    if (!Mesh || (!Claude && !HairAsset) || !Anim)
    {
        UE_LOG(LogPostOffice,Error,TEXT("Office performer missing from cook"));
        return;
    }
    const FVector Feet=bHall?At(0,-272,1.):bCompact?At(-590,966,1.):At(275,808,1.0);
    Idle=NewObject<USkeletalMeshComponent>(this);
    Idle->SetupAttachment(GetRootComponent());
    Idle->SetSkeletalMeshAsset(Mesh);
    Idle->SetRelativeLocation(Feet);
    Idle->SetVisibility(false);
    Idle->SetDisablePostProcessBlueprint(true);
    Idle->VisibilityBasedAnimTickOption=EVisibilityBasedAnimTickOption::AlwaysTickPoseAndRefreshBones;
    Idle->SetCollisionEnabled(ECollisionEnabled::NoCollision);
    Idle->RegisterComponent();
    Idle->PlayAnimation(Anim,true);
    Idle->SetPosition(FMath::Fmod(Elapsed+(Session->Id-1)*1.417f,Anim->GetPlayLength()),false);
    Body=NewObject<UPoseableMeshComponent>(this);
    Body->SetupAttachment(GetRootComponent());
    Body->SetSkinnedAssetAndUpdate(Mesh);
    Body->SetRelativeLocation(Feet);
    // Echo faces local +Y. Rotate to the centreline between the panes.
    Body->SetRelativeRotation(FRotator(0,90,0));
    Body->SetCollisionEnabled(ECollisionEnabled::NoCollision);
    Body->RegisterComponent();
    if(HairAsset)
    {
        auto* Hair=NewObject<USkeletalMeshComponent>(this);
        Hair->SetupAttachment(Body);
        Hair->SetSkeletalMeshAsset(HairAsset);
        Hair->SetDisablePostProcessBlueprint(true);
        Hair->SetCollisionEnabled(ECollisionEnabled::NoCollision);
        Hair->RegisterComponent();
        Hair->SetLeaderPoseComponent(Body);
    }
    auto* Bounds=NewObject<UCapsuleComponent>(this);
    Bounds->SetupAttachment(GetRootComponent());
    Bounds->SetCapsuleSize(34,Claude?93:84);
    Bounds->SetRelativeLocation(Feet+FVector(0,0,85));
    Bounds->SetCollisionProfileName(TEXT("BlockAllDynamic"));
    Bounds->SetCollisionResponseToChannel(ECC_Camera,ECR_Ignore);
    Bounds->RegisterComponent();
    UE_LOG(LogPostOffice,Display,TEXT("Agents Headquarters ready at %s. Idle %.2fs."),*GetActorLocation().ToString(),Anim->GetPlayLength());
#if !UE_BUILD_SHIPPING
    bTour=!bHall && Session->Id==1 && FParse::Param(FCommandLine::Get(),TEXT("PostOfficeCheck"));
#endif
}

void APostOfficeDemo::Animate(float Look,float Lift,float Seconds)
{
    // Begin with a fresh retargeted pose every tick. Apply each delta in the parent's
    // frame to keep the twist bones, fingers, hair and eyes attached to the skeleton.
    Body->CopyPoseFromSkeletalComponent(Idle);
    auto& Bones=Body->BoneSpaceTransforms;
    const auto& Ref=Body->GetSkinnedAsset()->GetRefSkeleton();
    if(Bones.Num()!=Ref.GetNum())return;
    auto InBody=[&](int32 Index)
    {
        FTransform T=FTransform::Identity;
        for(int32 I=Index; I!=INDEX_NONE; I=Ref.GetParentIndex(I)) T*=Bones[I];
        return T;
    };
    auto Turn=[&](FName Name,FQuat Rotation)
    {
        const int32 Index=Body->GetBoneIndex(Name);
        if(Index==INDEX_NONE)return;
        const FQuat Parent=InBody(Ref.GetParentIndex(Index)).GetRotation();
        Bones[Index].SetRotation((Parent.Inverse()*Rotation*Parent*Bones[Index].GetRotation()).GetNormalized());
    };
    const float Yaw=FMath::Lerp(-33.f,39.f,Look)+Attention;
    const float Read=FMath::Sin(Seconds*1.41f)*2.1f;
    Turn(TEXT("spine_02"),FRotator(0,Yaw*.16,0).Quaternion());
    Turn(Session->Claude()?TEXT("spine_03"):TEXT("spine_04"),FRotator(0,Yaw*.23,0).Quaternion());
    Turn(TEXT("neck_01"),FRotator(0,Yaw*.20,-4).Quaternion());
    Turn(TEXT("head"),FRotator(0,Yaw*.32+Read,-7+Read).Quaternion());
    const FQuat Eyes=FRotator(0,Yaw*.09+Read,-2+Read*1.5).Quaternion();
    Turn(Session->Claude()?TEXT("eyeball_l"):TEXT("FACIAL_L_Eye"),Eyes);
    Turn(Session->Claude()?TEXT("eyeball_r"):TEXT("FACIAL_R_Eye"),Eyes);
    if(Session->Claude())
    {
        // Exclude the detached accessories in the source hero rig.
        static const FName Extras[]={"weapon_l","weapon_r","ult_root","ult_weapon_l","ult_weapon_r","grenade"};
        for(FName Extra:Extras)
        {
            const int32 I=Body->GetBoneIndex(Extra);
            if(I!=INDEX_NONE)Bones[I].SetScale3D(FVector::ZeroVector);
        }
    }
    if(Lift>.001f)
    {
        // Release the loose curl of the relaxed idle as the palm reaches the pane.
        static const FName Fingers[]={
            TEXT("index_01_r"),TEXT("index_02_r"),TEXT("index_03_r"),
            TEXT("middle_01_r"),TEXT("middle_02_r"),TEXT("middle_03_r"),
            TEXT("ring_01_r"),TEXT("ring_02_r"),TEXT("ring_03_r"),
            TEXT("pinky_01_r"),TEXT("pinky_02_r"),TEXT("pinky_03_r"),
            TEXT("thumb_01_r"),TEXT("thumb_02_r"),TEXT("thumb_03_r")
        };
        for (FName Finger:Fingers)
        {
            const int32 I=Body->GetBoneIndex(Finger);
            if (I!=INDEX_NONE)
                Bones[I].SetRotation(FQuat::Slerp(Bones[I].GetRotation(),Ref.GetRefBonePose()[I].GetRotation(),Lift));
        }
        auto AimSegment=[&](FName Joint,FName Tip,FVector Desired,float Weight)
        {
            const FVector Offset=InBody(Body->GetBoneIndex(Tip)).GetLocation()-InBody(Body->GetBoneIndex(Joint)).GetLocation();
            const FQuat Arc=FQuat::FindBetweenNormals(Offset.GetSafeNormal(),Desired.GetSafeNormal());
            Turn(Joint,FQuat::Slerp(FQuat::Identity,Arc,Weight));
        };
        Turn(TEXT("clavicle_r"),FRotator(7*Lift,0,0).Quaternion());
        AimSegment(TEXT("upperarm_r"),TEXT("lowerarm_r"),FVector(-.77,.65,.16),Lift);
        AimSegment(TEXT("lowerarm_r"),TEXT("hand_r"),FVector(-.41,.63,1.05),Lift);
        AimSegment(TEXT("hand_r"),TEXT("middle_01_r"),FVector(-.34,.38,1.22),Lift);
    }
    Body->RefreshBoneTransforms();
}

void APostOfficeDemo::Tick(float DeltaSeconds)
{
    Super::Tick(DeltaSeconds);
    if (!Body)return;
    using namespace Wattle;
    if(!bStarted)
    {
        auto* PC=GetWorld()->GetFirstPlayerController();
        if (PC && PC->GetPawn() && FVector::Dist2D(PC->GetPawn()->GetActorLocation(),GetActorLocation()+At(275,808,0))<940)
        {
            bStarted=true;
            UE_LOG(LogPostOffice,Display,TEXT("Visitor at office, starting preview clock"));
        }
    }
    if (bStarted && !(bReading && bReadingWeb)) Elapsed+=DeltaSeconds;
    // Real sessions gesture toward a second pane only when a CLI reports a tool call.
    float Phase=Elapsed-(Cycle ? Work : FirstWait);
    if(!Session->Demo)
    {
        const auto& Run=Session->Bridge;
        Phase=Run.Tools.Num()?float(FPlatformTime::Seconds()-Run.Activity)-1.2f:-3.f;
        if(bReading && bReadingWeb)Phase=1;
    }
    const float Lift=Ease(-1.35f,-.15f,Phase)*(1-Ease(.77f,1.93f,Phase));
    const float Look=Ease(-1.02f,.37f,Phase)*(1-Ease(Browse-.29f,Browse+.77f,Phase));
    // Acknowledge a nearby visitor with the eyes, neck and upper body, then
    // settle back to reading. Never twist through the user or a wall.
    float Desired=0;
    if(!Session->Demo && !Session->Bridge.Busy() && !bReading && Look<.01f)
    {
        auto* PC=GetWorld()->GetFirstPlayerController();
        APawn* Visitor=PC?PC->GetPawn():nullptr;
        if(Visitor)
        {
            const FVector Offset=Visitor->GetActorLocation()-Face();
            const auto Local=GetActorTransform().InverseTransformVectorNoScale(Offset);
            const float Yaw=FMath::UnwindDegrees(float(Local.Rotation().Yaw)-180.f);
            if(FMath::Abs(Yaw)<85 && Offset.SizeSquared()<250*250)
            {
                FCollisionQueryParams Query(SCENE_QUERY_STAT(AgentGlance),false,this);
                Query.AddIgnoredActor(Visitor);
                if(!GetWorld()->LineTraceTestByChannel(Face(),Visitor->GetPawnViewLocation(),ECC_Visibility,Query))
                    Desired=FMath::Clamp(Yaw,-60.f,60.f)+33.f;
            }
        }
    }
    Attention=FMath::FInterpTo(Attention,Desired,DeltaSeconds,5.5f);
    Animate(Look,Lift,GetWorld()->GetTimeSeconds());
    const bool bVisible=Phase>=0 && Phase<Browse;
    if(bVisible!=bBrowser)
    {
        bBrowser=bVisible;
        Preview->SetVisibility(bVisible);
        UE_LOG(LogPostOffice,Display,TEXT("Pass %d browser %s t=%.2f hand=%s gaze=%s"),
            Cycle,bVisible ? TEXT("opened"):TEXT("closed"),Elapsed,
            *Body->GetBoneLocationByName(TEXT("hand_r"),EBoneSpaces::ComponentSpace).ToString(),
            *Body->GetBoneRotationByName(TEXT("head"),EBoneSpaces::ComponentSpace).ToString());
    }
    if (bVisible)
    {
        const float Spread=Ease(0,.69f,Phase)*(1-Ease(Browse-.68f,Browse,Phase));
        Preview->SetRelativeScale3D(FVector(1.,FMath::Max(.003f,Spread),.92f+Spread*.08f)*PanelScale());
        Preview->SetRelativeLocation(ScreenPosition(true,Spread));
    }
    if (LastDraw<0 || Elapsed-LastDraw>0.1f || Elapsed<LastDraw)
    {
        TerminalView->Present(Elapsed,Phase,Cycle);
        Transcript->RequestRenderUpdate();
        if (bVisible)
        {
            BrowserView->Present(Elapsed,Phase,Cycle);
            Preview->RequestRenderUpdate();
        }
        LastDraw=Elapsed;
    }
    if (Session->Demo && Phase>=Browse+.8f)
    {
        ++Cycle;
        Elapsed=Phase-Browse;
    }
    Session->Started=bStarted;
    Session->LastSeen=GetWorld()->GetTimeSeconds();
    Session->Elapsed=Elapsed;
    Session->Cycle=Cycle;
#if !UE_BUILD_SHIPPING
    if(bTour)CheckTour(DeltaSeconds);
#endif
}
#if !UE_BUILD_SHIPPING
// Opt-in packaged regression walk. Invoked only with -PostOfficeCheck on this map.
void APostOfficeDemo::CheckTour(float DeltaSeconds)
{
    using namespace Wattle;
    auto* PC=GetWorld()->GetFirstPlayerController();
    ACharacter* Player=PC ? Cast<ACharacter>(PC->GetPawn()):nullptr;
    auto* Client=Cast<UExplorerViewport>(GetWorld()->GetGameViewport());
    if(!Player || !Client)return;
    TourTime+=DeltaSeconds;
    auto Move=[&](float X,float Y,float Pitch,float Yaw)
    {
        Player->SetActorLocationAndRotation(GetActorLocation()+At(X,Y,100),FRotator(0,Yaw,0),false,nullptr,ETeleportType::TeleportPhysics);
        PC->SetControlRotation(FRotator(Pitch,Yaw,0));
    };
    auto Shot=[&]()
    {
        UE_LOG(LogPostOffice,Display,TEXT("View %d phase %.2f position %s hands %s head %s"),Step,Elapsed,
          *Player->GetActorLocation().ToString(),*Body->GetBoneLocationByName(TEXT("hand_r"),EBoneSpaces::ComponentSpace).ToString(),
          *Body->GetBoneRotationByName(TEXT("head"),EBoneSpaces::ComponentSpace).ToString());
        FScreenshotRequest::RequestScreenshot(false);
    };
    // Optional fixed-step frame capture, isolated from the interactive performance.
    static const bool bCapture=FParse::Param(FCommandLine::Get(),TEXT("PostOfficeFilm"));
    if(bCapture)
    {
        if(Step==0)
        {
            Client->ExplorerCamera();
            Move(285,623,3,180);
            FApp::SetFixedDeltaTime(1./24.);
            FApp::SetUseFixedTimeStep(true);
            ++Step;
        }
        if(Cycle && Elapsed>=3.5f) Client->QuitGame();
        else if(Cycle || Elapsed>=11.5f) FScreenshotRequest::RequestScreenshot(false);
        return;
    }
    switch(Step)
    {
    case 0:
        if(TourTime<4)return;
        GEngine->Exec(GetWorld(),TEXT("t.MaxFPS"));
        Shot();break;
    case 1:
        if(TourTime<5)return;
        Move(0,-620,2,180);break;
    case 2:
        if(TourTime<6)return;
        if(TourTime<15 && Player->GetActorLocation().X>GetActorLocation().X-160)
        {
            Player->AddMovementInput(FVector(-1,0,0),1);
            return;
        }
        if(Player->GetActorLocation().X>GetActorLocation().X-160 ||
           !FMath::IsNearlyEqual(Player->GetActorLocation().Z,GetActorLocation().Z+96.,2.))
            UE_LOG(LogPostOffice,Error,TEXT("Stairs or lobby floor failed walk test"));
        Shot();break;
    case 3:
        if(TourTime<13)return;
        Client->ExplorerCamera();
        Move(287,629,4,180);break;
    case 4:
        if(TourTime<15)return;
        Shot();break;
    case 5:
        if(Elapsed<FirstWait+.89f)return;
        Shot();break;
    case 6:
        if(Elapsed<FirstWait+3)return;
        Shot();break;
    case 7:
        if(Elapsed<FirstWait+5)return;
        Move(387,970,-8,35);break;
    case 8:
        if(Elapsed<FirstWait+7)return;
        Shot();break;
    case 9:
        if(Elapsed<FirstWait+10)return;
        Move(281,613,4,180);break;
    case 10:
        if(Cycle<1 || Elapsed<2)return;
        Shot();break;
    case 11:
        if(Elapsed<3)return;
        Move(-190,113,3,118);break;
    case 12:
        if(Elapsed<5)return;
        Shot();break;
    case 13:
        if(Elapsed<7)return;
        Move(157,84,7,-149);break;
    case 14:
        if(Elapsed<9)return;
        Shot();break;
    case 15:
        if(Elapsed<10)return;
        Move(-395,-1410,12,-166);break;
    case 16:
        if(Elapsed<13)return;
        Shot();break;
    case 17:
        if(Elapsed<14)return;
        Move(113,571,6,177);break;
    case 18:
        if(Elapsed<16)return;
        Shot();break;
    case 19:
        if(Elapsed<17)return;
        Move(387,970,-8,35);break;
    case 20:
        if(Elapsed<19)return;
        Shot();break;
    case 21:
        if(Elapsed<20)return;
        Move(278,633,4,180);break;
    case 22:
        if(FParse::Param(FCommandLine::Get(),TEXT("PostOfficeLongCheck")) && Cycle<2)return;
        Client->ExplorerCamera();
        Client->QuitGame();break;
    default:return;
    }
    ++Step;
}
#endif
