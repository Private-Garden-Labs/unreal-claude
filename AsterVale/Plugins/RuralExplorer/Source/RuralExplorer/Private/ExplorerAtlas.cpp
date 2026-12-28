#include "ExplorerAtlas.h"
#include "ValeWorld.h"
#include "Brushes/SlateRoundedBoxBrush.h"
#include "Engine/World.h"
#include "Framework/Application/SlateApplication.h"
#include "Fonts/FontMeasure.h"
#include "GameFramework/Pawn.h"
#include "GameFramework/PlayerController.h"
#include "Rendering/DrawElements.h"
#include "Styling/CoreStyle.h"

namespace Explorer
{
FSurvey::FSurvey(UExplorerViewport* Owner)
{
    Name=TEXT("Aster Vale");
    Span=AValeWorld::SurveyMetres(Owner->GetWorld());
    auto* PC=Owner->GetWorld()->GetFirstPlayerController();
    Player=FVector2D(PC->GetPawn()->GetActorLocation())/100.;
    Yaw=FMath::DegreesToRadians(PC->GetControlRotation().Yaw);
    const TCHAR* Bearings[]={TEXT("N"),TEXT("NE"),TEXT("E"),TEXT("SE"),TEXT("S"),TEXT("SW"),TEXT("W"),TEXT("NW")};
    for(int32 Key=1;Key<=8;++Key)
    {
        FTransform Pose;
        FString Caption;
        if(!AValeWorld::StopPose(Owner->GetWorld(),Key,Pose,Caption))continue;
        const FVector2D Place=FVector2D(Pose.GetLocation())/100.;
        const FVector2D Delta=Place-Player;
        const int32 Meters=FMath::RoundToInt(Delta.Size());
        const int32 Index=(FMath::RoundToInt(FMath::Atan2(Delta.Y,Delta.X)*4/PI)+8)%8;
        const FString Distance=Meters<4?TEXT("Here"):FString::Printf(TEXT("%d m  %s"),Meters,Bearings[Index]);
        Stops.Add({Key,Caption,Place,Distance});
    }
}

void SAtlas::Construct(const FArguments&,UExplorerViewport* Owner,TSharedRef<FSurvey> Survey)
{
    Client=Owner;
    Map=Survey;
    Terrain.DrawAs=ESlateBrushDrawType::Image;
    Terrain.SetResourceObject(Owner->Atlas());
    Terrain.ImageSize=FVector2f(2048,2048);
    SetClipping(EWidgetClipping::ClipToBounds);
    Constrain();
}

void SAtlas::Activate(int32 Key)
{
    if(Client.IsValid())Client->ExplorerMap(Key);
}

bool SAtlas::Navigate(FKey Key)
{
    if(Key==EKeys::Enter || Key==EKeys::Gamepad_FaceButton_Bottom)
    {
        if(!Selected)return false;
        Activate(Selected);
        return true;
    }
    const bool Next=Key==EKeys::Right || Key==EKeys::Gamepad_DPad_Right;
    if(!Next && Key!=EKeys::Left && Key!=EKeys::Gamepad_DPad_Left)return false;
    TArray<int32> Visible;
    for(const auto& HitArea:Hits)if(HitArea.Key>0)Visible.AddUnique(HitArea.Key);
    if(Visible.IsEmpty())return false;
    int32 Index=Visible.IndexOfByKey(Selected);
    if(Index==INDEX_NONE)Index=Next?-1:0;
    Selected=Visible[(Index+(Next?1:-1)+Visible.Num())%Visible.Num()];
    Hovered=0;
    Invalidate(EInvalidateWidgetReason::Paint);
    return true;
}

FVector2D SAtlas::UV(FVector2D World) const
{
    return FVector2D(.5,.5)+FVector2D(World.Y,-World.X)/Map->Span;
}

void SAtlas::Constrain()
{
    LayoutWidth=0.;
    const double Half=.5/Zoom;
    Center.X=FMath::Clamp(Center.X,Half,1.-Half);
    Center.Y=FMath::Clamp(Center.Y,Half,1.-Half);
    Terrain.SetUVRegion(FBox2f(FVector2f(Center-FVector2D(Half,Half)),FVector2f(Center+FVector2D(Half,Half))));
    Invalidate(EInvalidateWidgetReason::Paint);
}

void SAtlas::ZoomBy(double Factor)
{
    if(!Factor){Zoom=1;Center=FVector2D(.5,.5);Constrain();return;}
    const auto Offset=(UV(Map->Player)-Center)*Zoom;
    if(Zoom==1. || (FMath::Abs(Offset.X)<.5 && FMath::Abs(Offset.Y)<.5))Center=UV(Map->Player);
    Zoom=FMath::Clamp(Zoom*Factor,1.,10.);
    Selected=0;
    Constrain();
}

int32 SAtlas::Hit(FVector2D P) const
{
    for(const auto& Area:Hits)
        if(Area.Rect.ContainsPoint(FVector2f(P)))return Area.Key;
    return 0;
}

FCursorReply SAtlas::OnCursorQuery(const FGeometry& G,const FPointerEvent& E) const
{
    return FCursorReply::Cursor(Hit(G.AbsoluteToLocal(E.GetScreenSpacePosition())) ? EMouseCursor::Hand :
        Zoom>1 ? EMouseCursor::GrabHand : EMouseCursor::Default);
}

void SAtlas::OnMouseLeave(const FPointerEvent& Event)
{
    SLeafWidget::OnMouseLeave(Event);
    Hovered=0;
    Invalidate(EInvalidateWidgetReason::Paint);
}

FReply SAtlas::OnMouseWheel(const FGeometry& G,const FPointerEvent& E)
{
    const auto Offset=G.AbsoluteToLocal(E.GetScreenSpacePosition())/G.GetLocalSize().X-FVector2D(.5,.5);
    const double Old=Zoom;
    Zoom=FMath::Clamp(Old*FMath::Pow(1.4,double(E.GetWheelDelta())),1.,10.);
    Selected=0;
    Center+=Offset*(1./Old-1./Zoom);
    Constrain();
    return FReply::Handled();
}
FReply SAtlas::OnMouseButtonDown(const FGeometry& G,const FPointerEvent& E)
{
    if(E.GetEffectingButton()!=EKeys::LeftMouseButton)return FReply::Unhandled();
    Grab=G.AbsoluteToLocal(E.GetScreenSpacePosition());
    if(const int32 Key=Hit(Grab))
    {
        Activate(Key);
        return FReply::Handled();
    }
    return FReply::Handled().CaptureMouse(SharedThis(this));
}
FReply SAtlas::OnMouseMove(const FGeometry& G,const FPointerEvent& E)
{
    const auto P=G.AbsoluteToLocal(E.GetScreenSpacePosition());
    if(!HasMouseCapture())
    {
        const int32 Key=Hit(P);
        if(Hovered!=Key){Hovered=Key; Invalidate(EInvalidateWidgetReason::Paint);}
        return FReply::Unhandled();
    }
    Selected=Hovered=0;
    Center+=(Grab-P)/(G.GetLocalSize().X*Zoom);
    Grab=P;
    Constrain();
    return FReply::Handled();
}
#if !UE_BUILD_SHIPPING
bool SAtlas::CheckLayout()
{
    const FVector2D OldPlayer=Map->Player, OldCentre=Center;
    const double OldZoom=Zoom;
    int32 Cases=0, Anchors=0, Bad=0;
    double Longest=0.;
    for (const FStop& Stop:Map->Stops)
    {
        Map->Player=Stop.Position;
        for (const double Factor:{1.,1.4,2.,4.,8.,10.})
        {
            Zoom=Factor;
            Center=UV(Map->Player);
            Constrain();
            for (double Side:{480.,764.,1024.})
            {
                LayoutStops(Side);
                ++Cases;
                for (const FChartLabel& L:Labels)
                {
                    ++Anchors;
                    const int32 Key=Map->Stops[L.Index].Key;
                    if (Hit(L.Pin)!=Key || L.Size.X<=0. || Hit(L.At+L.Size*.5)!=Key) ++Bad;
                    if (Factor==1.) Longest=FMath::Max(Longest,(L.End-L.Pin).Size());
                }
                if (Factor==1. && Labels.Num()!=Map->Stops.Num()) ++Bad;
            }
        }
    }
    UE_LOG(LogTemp,Display,TEXT("VALE_CHART layouts %d visible %d bad %d longest leader %.1f"),
        Cases,Anchors,Bad,Longest);
    Map->Player=OldPlayer;
    Center=OldCentre;
    Zoom=OldZoom;
    Constrain();
    return Bad==0 && Cases>0 && Longest<104.;
}

bool SAtlas::ClickForCheck(int32 Key)
{
    // Use the last painted geometry, then exercise the same picking code as a mouse click.
    const FHit* Target=nullptr;
    for(const auto& Area:Hits)if(Area.Key==Key){Target=&Area;if(Key%2==0)break;}
    if(!Target)return false;
    const auto& Rect=Target->Rect;
    const auto& G=GetCachedGeometry();
    const auto CenterPoint=G.LocalToAbsolute(FVector2f((Rect.Left+Rect.Right)*.5f,(Rect.Top+Rect.Bottom)*.5f));
    const TSet<FKey> Buttons{EKeys::LeftMouseButton};
    const FPointerEvent Event(0,CenterPoint,CenterPoint,Buttons,EKeys::LeftMouseButton,0.f,FModifierKeysState());
    return OnMouseButtonDown(G,Event).IsEventHandled();
}
#endif

FReply SAtlas::OnMouseButtonUp(const FGeometry&,const FPointerEvent& E)
{
    if(E.GetEffectingButton()!=EKeys::LeftMouseButton)return FReply::Unhandled();
    return FReply::Handled().ReleaseMouseCapture();
}

void SAtlas::LayoutStops(double Width) const
{
    // Keep the clickable label fixed when the pointer enters it. Recompute
    // only on a real pan, zoom or size change, never for a hover highlight.
    using V=FVector2D;
    if (LayoutWidth==Width) return;
    LayoutWidth=Width;
    Labels.Reset();
    Hits.Reset();
    auto Project=[&](V P){return ((UV(P)-Center)*Zoom+V(.5,.5))*Width;};
    const V PlayerAt=Project(Map->Player);
    TArray<V,TInlineAllocator<8>> Pins;
    for (const FStop& Stop:Map->Stops) Pins.Add(Project(Stop.Position));
    const auto Fonts=FSlateApplication::Get().GetRenderer()->GetFontMeasureService();
    // The small valley has three neighbouring destinations at the village.
    // Consider both sides of each anchor and prefer short, outward leaders.
    const V Directions[]={{1,0},{-1,0},{0,-1},{0,1},{1,-1},{-1,1},{1,1},{-1,-1},
                          {1,-.5},{1,.5},{-1,-.5},{-1,.5},{-.5,-1},{.5,-1},{-.5,1},{.5,1}};
    auto ToLine=[](V Test,V From,V To)
    {
        const V Ray=To-From;
        const double U=FMath::Clamp(((Test-From)|Ray)/FMath::Max(.001,Ray.SizeSquared()),0.,1.);
        return (Test-(From+Ray*U)).SizeSquared();
    };
    for (int32 I=0;I<Pins.Num();++I)
    {
        const V Pin=Pins[I];
        if (Pin.X<0 || Pin.Y<0 || Pin.X>Width || Pin.Y>Width) continue;
        const FStop& Stop=Map->Stops[I];
        V Outward=V::ZeroVector;
        for (const V& Other:Pins)
        {
            const V D=Pin-Other;
            Outward+=D/FMath::Max(169.,D.SizeSquared());
        }
        Outward=Outward.GetSafeNormal();
        FChartLabel Best{I,Pin,Pin,V::ZeroVector,Pin,true};
        double Score=1.e10;
        for (int32 Mode=Width<500. || Zoom<1.6?1:0;Mode<=1;++Mode)
        {
            const V Size=Mode?V(27.,29.):V(40.+Fonts->Measure(Stop.Name,FCoreStyle::GetDefaultFontStyle("Bold",14)).X,34.);
            for (double Gap:{11.,21.,34.,49.,69.,93.,124.})
            {
                if (Gap>Score) break;
                for (const V& D:Directions)
                {
                    const V Offset=D*(Size*.5+V(Gap,Gap));
                    V At=Pin+Offset-Size*.5;
                    if (Size.X+10.>=Width || Size.Y+10.>=Width) continue;
                    At.X=FMath::Clamp(At.X,5.,Width-Size.X-5.);
                    At.Y=FMath::Clamp(At.Y,5.,Width-Size.Y-5.);
                    const V End(FMath::Clamp(Pin.X,At.X+5.,At.X+Size.X-5.),
                                FMath::Clamp(Pin.Y,At.Y+5.,At.Y+Size.Y-5.));
                    auto Overlaps=[&](V A, V B)
                    {
                        return At.X<B.X+4. && At.Y<B.Y+4. && At.X+Size.X>A.X-4. && At.Y+Size.Y>A.Y-4.;
                    };
                    if (Overlaps(PlayerAt-V(21,21),PlayerAt+V(21,21)) ||
                        Overlaps(V(Width-54,12),V(Width-12,78)) ||
                        Overlaps(V(12,Width-47),V(Width*.22+98,Width-12)) ||
                        Pins.ContainsByPredicate([&](V P){return Overlaps(P-V(9,9),P+V(9,9));}) ||
                        Labels.ContainsByPredicate([&](const FChartLabel& L){return Overlaps(L.At,L.At+L.Size);})) continue;
                    // Do not lead a village label across a different marker.
                    double Cost=(End-Pin).Size()+.09*(At+Size*.5-Pin).Size()+8.*(1.-(Outward|D.GetSafeNormal()));
                    if (!Mode) Cost-=26.;
                    if ((Pin-PlayerAt).Size()>19. && ToLine(PlayerAt,Pin,End)<361.) Cost+=96.;
                    for (int32 J=0;J<Pins.Num();++J)
                        if (J!=I && ToLine(Pins[J],Pin,End)<76.) Cost+=65.;
                    for (const FChartLabel& L:Labels)
                    {
                        if (ToLine(L.At+L.Size*.5,Pin,End)<277. || ToLine(At+Size*.5,L.Pin,L.End)<277.) Cost+=90.;
                        if (((End-Pin)^(L.Pin-Pin))*((End-Pin)^(L.End-Pin))<0. &&
                            ((L.End-L.Pin)^(Pin-L.Pin))*((L.End-L.Pin)^(End-L.Pin))<0.) Cost+=115.;
                    }
                    if (Cost<Score)
                    {
                        Score=Cost;
                        Best={I,Pin,At,Size,End,Mode!=0};
                    }
                }
            }
        }
        // Under extreme cropping retain the point even if no label will fit.
        Labels.Add(Best);
        auto HitBox=[&](V P,V S)
        {
            Hits.Add({FSlateRect(P.X,P.Y,P.X+S.X,P.Y+S.Y),Stop.Key});
        };
        if (Best.Size.X>0.) HitBox(Best.At,Best.Size);
        HitBox(Pin-V(9,9),V(18,18));
    }
}

int32 SAtlas::OnPaint(const FPaintArgs&,const FGeometry& G,const FSlateRect&,FSlateWindowElementList& Out,
                      int32 Layer,const FWidgetStyle&,bool) const
{
    using V=FVector2D;
    constexpr auto None=ESlateDrawEffect::None;
    const double W=G.GetLocalSize().X;
    const FLinearColor Ink(.014f,.023f,.022f), Paper(.99f,.92f,.72f), Amber(.92f,.62f,.23f);
    static const FSlateRoundedBoxBrush Capsule(FLinearColor::White);
    static const FSlateRoundedBoxBrush PinBrush(FLinearColor::White,6.f);
    const auto* White=FCoreStyle::Get().GetBrush("WhiteBrush");
    auto Geo=[&](V At,V Size){return G.ToPaintGeometry(FVector2f(Size),FSlateLayoutTransform(FVector2f(At)));};
    auto Box=[&](V At,V Size,const FSlateBrush* Brush,FLinearColor Color){
        FSlateDrawElement::MakeBox(Out,++Layer,Geo(At,Size),Brush,None,Color);
    };
    auto Text=[&](V At,FString Line,int32 Font,FLinearColor Color){
        FSlateDrawElement::MakeText(Out,++Layer,Geo(At,V(W,36)),Line,
            FCoreStyle::GetDefaultFontStyle("Bold",Font),None,Color);
    };
    auto Path=[&](TArray<FVector2f> P,FLinearColor Color,float Weight){
        FSlateDrawElement::MakeLines(Out,++Layer,G.ToPaintGeometry(),P,None,Color,true,Weight);
    };
    auto Dot=[&](V P,double R,FLinearColor Color){Box(P-V(R,R),V(R*2,R*2),&Capsule,Color);};
    auto Project=[&](V Point){return ((UV(Point)-Center)*Zoom+V(.5,.5))*W;};
    Box({0,0},{W,W},&Terrain,FLinearColor::White);
    const V Player=Project(Map->Player);
    LayoutStops(W);
    const int32 Focus=Hovered?Hovered:Selected;
    for (const FChartLabel& L:Labels)
    {
        if (L.Size.X>0.) Path({FVector2f(L.Pin),FVector2f(L.End)},Ink,1.8f);
        Dot(L.Pin,6,Ink);
        Dot(L.Pin,3,Map->Stops[L.Index].Key==Focus?Amber:Paper);
    }
    for (const FChartLabel& L:Labels)
    {
        if (L.Size.X<=0.) continue;
        const FStop& Stop=Map->Stops[L.Index];
        Box(L.At,L.Size,&PinBrush,Focus==Stop.Key?Amber:Ink);
        Text(L.At+V(8,4),FString::FromInt(Stop.Key),L.bCompact?12:14,Focus==Stop.Key?Ink:Amber);
        if (!L.bCompact) Text(L.At+V(30,4),Stop.Name,14,Focus==Stop.Key?Ink:Paper);
    }
    // Compass, scale and a heading arrow tied to the player's look direction.
    Box({W-54,12},{42,65},&PinBrush,Ink);
    Text({W-40,16},TEXT("N"),14,Paper);
    Path({{float(W-42),63.f},{float(W-33),43.f},{float(W-24),63.f},{float(W-33),58.f},{float(W-42),63.f}},Amber,2.f);
    double Metres=100;
    while(Metres*W*Zoom/Map->Span>W*.22)Metres/=2.;
    const double Bar=Metres*W*Zoom/Map->Span;
    Box({12,W-47},{Bar+85,35},&PinBrush,Ink);
    Box({24,W-30},{Bar,3},White,Paper);
    Box({24,W-35},{2,8},White,Paper);
    Box({22+Bar,W-35},{2,8},White,Paper);
    Text({33+Bar,W-39},FString::Printf(TEXT("%g m"),Metres),12,Paper);
    const V F(FMath::Sin(Map->Yaw),-FMath::Cos(Map->Yaw)),R(-F.Y,F.X);
    const double Radius=13;
    Dot(Player,Radius+5,Paper);
    Dot(Player,Radius+3,Ink);
    Dot(Player,Radius,Amber);
    // Filled chevron at any heading, including the two diagonal directions.
    const V Tip=Player+F*(Radius*.75);
    for(double Side : {-1.,1.})
    {
        const V Wing=Player+(R*Side-F)*(Radius*.54);
        const V Notch=Player-F*(Radius*.24);
        for(int32 N=0;N<=10;++N)
            Path({FVector2f(Tip),FVector2f(FMath::Lerp(Wing,Notch,N/10.))},Ink,2.1f);
    }
    return Layer;
}
}
