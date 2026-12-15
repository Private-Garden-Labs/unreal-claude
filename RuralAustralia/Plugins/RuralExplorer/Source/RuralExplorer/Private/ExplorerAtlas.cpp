#include "ExplorerAtlas.h"
#include "VillageDemo.h"
#include "AgentHeadquarters.h"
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
    Name=Owner->Office()?Owner->Office()->Project().Name.Left(20):FString(TEXT("Agent Workspace"));
    auto* PC=Owner->GetWorld()->GetFirstPlayerController();
    Player=FVector2D(PC->GetPawn()->GetActorLocation())/100.;
    Yaw=FMath::DegreesToRadians(PC->GetControlRotation().Yaw);
    const TCHAR* Bearings[]={TEXT("N"),TEXT("NE"),TEXT("E"),TEXT("SE"),TEXT("S"),TEXT("SW"),TEXT("W"),TEXT("NW")};
    auto Stop=[&](int32 Key,const TCHAR* Caption)
    {
        FVector Point;
        FRotator Look;
        FStop S{Key,Caption,FVector2D::ZeroVector,TEXT("Workspace")};
        if(AVillageDemo::DestinationPose(Owner->GetWorld(),Key,Point,Look))
        {
            S.Position=FVector2D(Point)/100.;
            const FVector2D Delta=S.Position-Player;
            const int32 Meters=FMath::RoundToInt(Delta.Size());
            const int32 Index=(FMath::RoundToInt(FMath::Atan2(Delta.Y,Delta.X)*4/PI)+8)%8;
            S.Distance=Meters<4 ? TEXT("Here") : FString::Printf(TEXT("%d m  %s"),Meters,Bearings[Index]);
        }
        Stops.Add(MoveTemp(S));
    };
    Stop(1,TEXT("Agents Headquarters"));
    Stop(2,TEXT("US Region"));
    Stop(3,TEXT("EU Region"));
    for(int32 Key=AVillageDemo::FirstUS;Key<AVillageDemo::FirstEU+AVillageDemo::ServiceCount;++Key)
    {
        FVector Entry,Roof;
        FRotator Facing;
        FString Service;
        if(!AVillageDemo::ServicePose(Owner->GetWorld(),Key,Entry,Facing,Roof,Service))continue;
        const double Distance=(Player-FVector2D(Entry)/100.).Size();
        Buildings.Add({Key,Service,FVector2D(Roof)/100.,FString::Printf(TEXT("%.0f m"),Distance),FVector2D(Entry)/100.});
    }
}

void SAtlas::Construct(const FArguments&,UExplorerViewport* Owner,TSharedRef<FSurvey> Survey)
{
    Client=Owner;
    Map=Survey;
    bFull=Owner->MapExpanded();
    Terrain.DrawAs=ESlateBrushDrawType::Image;
    Terrain.SetResourceObject(Owner->Atlas());
    Terrain.ImageSize=FVector2f(1536,1536);
    SetClipping(EWidgetClipping::ClipToBounds);
    Constrain();
    for(const auto& Building:Map->Buildings)
        if((Building.Position-Map->Player).Size()<22.)
        {
            ShowRegion(Building.Key<AVillageDemo::FirstEU?1:2);
            break;
        }
}

void SAtlas::ShowRegion(int32 Index)
{
    Region=Index;
    Selected=Hovered=0;
    Zoom=1.;
    Center=FVector2D(.5,.5);
    if(Index)
    {
        const int32 First=Index==1 ? AVillageDemo::FirstUS:AVillageDemo::FirstEU;
        const int32 Middle=First-AVillageDemo::FirstUS+RegionServices::Queue;
        if(Map->Buildings.IsValidIndex(Middle+1))
        {
            Center=UV((Map->Buildings[Middle].Position+Map->Buildings[Middle+1].Position)*.5);
            Zoom=Map->Span/77.;
        }
    }
    Constrain();
}

void SAtlas::Activate(int32 Key)
{
    if(Key<0)ShowRegion(-Key-1);
    else if(Client.IsValid())Client->ExplorerMap(Key);
}

bool SAtlas::Navigate(FKey Key)
{
    if(Key==EKeys::Tab || Key==EKeys::Gamepad_FaceButton_Top)
    {
        ShowRegion((Region+1)%3);
        return true;
    }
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
    const double Half=.5/Zoom;
    if(Zoom>=10.)
    {
        Region=0;
        for(const auto& Stop:Map->Buildings)
        {
            const auto Delta=UV(Stop.Position)-Center;
            if(FMath::Abs(Delta.X)<=Half && FMath::Abs(Delta.Y)<=Half)
            {
                Region=Stop.Key<AVillageDemo::FirstEU?1:2;
                break;
            }
        }
    }
    Center.X=FMath::Clamp(Center.X,Half,1.-Half);
    Center.Y=FMath::Clamp(Center.Y,Half,1.-Half);
    Terrain.SetUVRegion(FBox2f(FVector2f(Center-FVector2D(Half,Half)),FVector2f(Center+FVector2D(Half,Half))));
    Invalidate(EInvalidateWidgetReason::Paint);
}

void SAtlas::ZoomBy(double Factor)
{
    if(!Factor){ShowRegion(0);return;}
    const auto Offset=(UV(Map->Player)-Center)*Zoom;
    if(Zoom==1. || (FMath::Abs(Offset.X)<.5 && FMath::Abs(Offset.Y)<.5))Center=UV(Map->Player);
    Zoom=FMath::Clamp(Zoom*Factor,1.,28.);
    if(Zoom<10.)Region=0;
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
    Zoom=FMath::Clamp(Old*FMath::Pow(1.4,double(E.GetWheelDelta())),1.,28.);
    if(Zoom<10.)Region=0;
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

int32 SAtlas::OnPaint(const FPaintArgs&,const FGeometry& G,const FSlateRect&,FSlateWindowElementList& Out,
                      int32 Layer,const FWidgetStyle&,bool) const
{
    using V=FVector2D;
    constexpr auto None=ESlateDrawEffect::None;
    const double W=G.GetLocalSize().X;
    const FLinearColor Ink(.014f,.023f,.022f), Paper(.99f,.92f,.72f), Lime(.71f,1.f,.39f);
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
    Hits.Reset();
    const V Player=Project(Map->Player);
    const FLinearColor Tiers[]={FLinearColor(.91f,.42f,.14f),FLinearColor(.12f,.52f,.87f),
        FLinearColor(.63f,.35f,.83f),FLinearColor(.07f,.54f,.34f)};
    {
        const int32 Focus=Hovered?Hovered:Selected;
        // The three tabs inspect the map without moving the player.
        const double TabW=bFull?136.:111.;
        // Follow the same directed request edges as the couriers. Hovering
        // a service isolates its upstream and downstream connections.
        if(Region && Zoom>=10. && AVillageDemo::IsService(Focus))
        {
            const int32 Base=Region==1?AVillageDemo::FirstUS:AVillageDemo::FirstEU;
            const int32 Offset=Base-AVillageDemo::FirstUS;
            for(auto Link:RegionServices::Routes)
            {
                if(Base+Link.From!=Focus && Base+Link.To!=Focus)continue;
                if(!Map->Buildings.IsValidIndex(Offset+Link.From) || !Map->Buildings.IsValidIndex(Offset+Link.To))continue;
                const V A=Project(Map->Buildings[Offset+Link.From].Arrival);
                const V B=Project(Map->Buildings[Offset+Link.To].Arrival);
                const V Fwd=(B-A).GetSafeNormal();
                const V Across(-Fwd.Y,Fwd.X);
                const V Tip=FMath::Lerp(A,B,.7);
                const auto Tint=Base+Link.From==Focus?FLinearColor(.06f,.32f,.24f):FLinearColor(.08f,.23f,.58f);
                Path({FVector2f(A),FVector2f(B)},Tint,2.7f);
                Path({FVector2f(Tip-Fwd*10+Across*6),FVector2f(Tip),FVector2f(Tip-Fwd*10-Across*6)},Tint,3.f);
            }
        }
        // Each roof uses the same service index and world transform as its
        // entrance. Both the footprint and the caption are travel targets.
        for(const auto& Building:Map->Buildings)
        {
            const V P=Project(Building.Position);
            if(P.X<0 || P.Y<0 || P.X>W || P.Y>W)continue;
            const double Scale=W*Zoom/Map->Span;
            const bool LB=Building.Key==AVillageDemo::FirstUS || Building.Key==AVillageDemo::FirstEU;
            const int32 Service=(Building.Key-AVillageDemo::FirstUS)%AVillageDemo::ServiceCount;
            const bool Rear=Service==RegionServices::Database;
            const auto Tint=Tiers[RegionServices::Nodes[Service].Level];
            const V Size=LB?V(5.5*Scale,8*Scale):Rear?V(8*Scale,10*Scale):V(10*Scale,8*Scale);
            const V Corner=P-Size*.5;
            if(Zoom>=3.)
            {
                const bool Hot=Focus==Building.Key;
                const V Entry=Project(Building.Arrival);
                const V Walk=(Entry-P).GetSafeNormal();
                const V Across(-Walk.Y,Walk.X);
                const V Door=P+Walk*4.*Scale;
                if(Zoom>=8.)
                {
                    // Show which side of each service faces the street.
                    Path({FVector2f(P),FVector2f(Entry)},FLinearColor(.24f,.13f,.06f,.55f),Scale*2.35);
                    Path({FVector2f(P),FVector2f(Entry)},Paper,Scale*1.95);
                    Dot(Entry,Hot?7.:4.,Ink);
                    Dot(Entry,Hot?5.:2.5,Hot?Lime:Paper);
                }
                Box(Corner+V(Scale*.48,Scale*.55),Size,White,FLinearColor(.09f,.04f,.01f,.36f));
                Box(Corner-V(2,2),Size+V(4,4),White,Hot?Lime:Ink);
                Box(Corner,Size,White,Tint*.64f+FLinearColor(0,0,0,.36f));
                Box(Corner,Rear?V(Size.X*.5,Size.Y):V(Size.X,Size.Y*.5),White,Tint);
                if(Zoom>=8.)
                {
                    for(double Side:{-1.,1.})
                    {
                        const V Edge=P+Across*Side*Scale*(LB?2.75:5.);
                        const V Ridge=P+Across*Side*Scale*2.;
                        Path({FVector2f(Edge+Walk*4.*Scale),FVector2f(Ridge),FVector2f(Edge-Walk*4.*Scale)},
                            FLinearColor(.17f,.04f,.015f,.8f),1.6f);
                    }
                    Path({FVector2f(Door-Across*Scale),FVector2f(Door+Across*Scale)},Hot?Lime:Paper,3.f);
                }
                Hits.Add({FSlateRect(Corner.X,Corner.Y,Corner.X+Size.X,Corner.Y+Size.Y),Building.Key});
            }
            if(Zoom<10.)continue;
            const double Width=LB?(bFull?136.:98.):FMath::Min(Scale*11.9,bFull?115.:85.);
            const int32 Font=FMath::FloorToInt(FMath::Min(bFull?12.:10.,Width/(LB?11.2:Service==RegionServices::Objects?10.3:8.6)));
            const double H=bFull?33.:26.;
            V A=P-V(Width*.5,H*.5);
            // Offset the gateway title toward the approach, away from Web.
            if(LB && Zoom<19.)A.X+=(Building.Key==AVillageDemo::FirstUS?1.:-1.)*Width*.21;
            // Keep the text legible when the player is inside the building.
            if(FMath::Abs(P.X-Player.X)<Width*.5+21 && FMath::Abs(P.Y-Player.Y)<H*.5+21)
                A.Y+=(P.Y>Player.Y?1.:-1.)*(H*.5+24.);
            A.X=FMath::Clamp(A.X,3.,W-Width-3.);
            A.Y=FMath::Clamp(A.Y,88.,W-H-3.);
            Hits.Add({FSlateRect(A.X,A.Y,A.X+Width,A.Y+H),Building.Key});
            Box(A,{Width,H},&PinBrush,Focus==Building.Key?Lime:Ink);
            const double CaptionWidth=FSlateApplication::Get().GetRenderer()->GetFontMeasureService()->Measure(
                Building.Name,FCoreStyle::GetDefaultFontStyle("Bold",Font)).X;
            Text(A+V((Width-CaptionWidth)*.5,(H-Font*1.62)*.5),Building.Name,Font,Focus==Building.Key?Ink:Paper);
            if(Focus==Building.Key)
            {
                const FString Info=FString::Printf(TEXT("Travel    /    %s"),*Building.Distance);
                Box({W-177,W-47},{165,35},&PinBrush,Ink);
                Text({W-165,W-40},Info,12,Lime);
            }
        }
        for(const auto& Stop:Map->Stops)
        {
            const V P=Project(Stop.Position);
            if(P.X<0 || P.Y<0 || P.X>W || P.Y>W)continue;
            if(Zoom>=10. && Stop.Key>=2)continue;
            const double Width=(Stop.Key==1?207:122)+(bFull?26:0);
            const double Height=bFull?34:29;
            const double XOffset=Stop.Key==2?-Width*.56 : Stop.Key==3?Width*.56:0.;
            const double YOffset=Stop.Key==1?64:Stop.Key==2?-45:44;
            V At=P+V(XOffset-Width/2,YOffset-Height/2);
            At.X=FMath::Clamp(At.X,5.,W-Width-5.);
            At.Y=FMath::Clamp(At.Y,5.,W-Height-5.);
            // At the edge of a zoomed chart the normal offsets can put two labels on top
            // of each other. Try successive rows, retaining the original geographic anchor.
            const double TargetY=At.Y;
            for(int32 Row=0;Row<26;++Row)
            {
                const double Top=TargetY+((Row+1)/2)*(Row%2?1:-1)*(Height+7.);
                if(Top<4 || Top+Height>W-4)continue;
                auto Touches=[&](double X1,double Y1,double X2,double Y2)
                {
                    return Top<Y2+4 && Top+Height>Y1-4 && At.X<X2+4 && At.X+Width>X1-4;
                };
                if(Touches(Player.X-23,Player.Y-23,Player.X+23,Player.Y+23) ||
                   Touches(12,12,12+3*(TabW+5),47) || Touches(W-54,12,W-12,78) || Touches(12,W-47,W*.22+98,W-12) ||
                   Touches(P.X-4,P.Y-4,P.X+4,P.Y+4))continue;
                if(Hits.ContainsByPredicate([&](const FHit& H){
                    return Touches(H.Rect.Left,H.Rect.Top,H.Rect.Right,H.Rect.Bottom);
                }))continue;
                At.Y=Top;
                break;
            }
            const V End(FMath::Clamp(P.X,At.X+15,At.X+Width-15),At.Y+Height*.5);
            Path({FVector2f(P),FVector2f(End)},Ink,1.8f);
            Dot(P,6,Ink);
            Dot(P,3,Paper);
            Hits.Add({FSlateRect(At.X,At.Y,At.X+Width,At.Y+Height),Stop.Key});
            Hits.Add({FSlateRect(P.X-8,P.Y-8,P.X+8,P.Y+8),Stop.Key});
            Box(At,V(Width,Height),&PinBrush,Focus==Stop.Key?Lime:Ink);
            Text(At+V(8,5),FString::FromInt(Stop.Key),bFull?14:12,Focus==Stop.Key?Ink:Lime);
            Text(At+V(bFull?30:24,5),Stop.Name,bFull?14:12,Focus==Stop.Key?Ink:Paper);
        }
    }
    // Compass, scale and a heading arrow tied to the player's look direction.
    Box({W-54,12},{42,65},&PinBrush,Ink);
    Text({W-40,16},TEXT("N"),14,Paper);
    Path({{float(W-42),63.f},{float(W-33),43.f},{float(W-24),63.f},{float(W-33),58.f},{float(W-42),63.f}},Lime,2.f);
    double Metres=100;
    while(Metres*W*Zoom/Map->Span>W*.22)Metres/=2.;
    const double Bar=Metres*W*Zoom/Map->Span;
    Box({12,W-47},{Bar+85,35},&PinBrush,Ink);
    Box({24,W-30},{Bar,3},White,Paper);
    Box({24,W-35},{2,8},White,Paper);
    Box({22+Bar,W-35},{2,8},White,Paper);
    Text({33+Bar,W-39},FString::Printf(TEXT("%g m"),Metres),12,Paper);
    const V F(FMath::Sin(Map->Yaw),-FMath::Cos(Map->Yaw)),R(-F.Y,F.X);
    const double Radius=bFull?18:15;
    Dot(Player,Radius+5,Paper);
    Dot(Player,Radius+3,Ink);
    Dot(Player,Radius,Lime);
    // Filled chevron at any heading, including the two diagonal directions.
    const V Tip=Player+F*(Radius*.75);
    for(double Side : {-1.,1.})
    {
        const V Wing=Player+(R*Side-F)*(Radius*.54);
        const V Notch=Player-F*(Radius*.24);
        for(int32 N=0;N<=10;++N)
            Path({FVector2f(Tip),FVector2f(FMath::Lerp(Wing,Notch,N/10.))},Ink,2.1f);
    }
    {
        const double TabW=bFull?136.:111.;
        const int32 Focus=Hovered?Hovered:Selected;
        if(Region)
        {
            const TCHAR* Captions[]={TEXT("1  Ingress"),TEXT("2  App"),TEXT("3  Jobs"),TEXT("4  Data")};
            const double Width=bFull?136.:93.;
            for(int32 I=0;I<4;++I)
            {
                const V A(12+(Width+4)*I,52);
                Box(A,{Width,30},&PinBrush,Ink);
                Box(A+V(7,7),{4,16},White,Tiers[I]);
                Text(A+V(17,5),Captions[I],bFull?12:10,Paper);
            }
        }
        for(int32 I=0;I<3;++I)
        {
            const V A(12+(TabW+5)*I,12);
            const int32 Key=-1-I;
            Hits.Insert(FHit{FSlateRect(A.X,A.Y,A.X+TabW,A.Y+35),Key},0);
            Box(A,{TabW,35},&PinBrush,I==Region?Lime:Ink);
            Text(A+V(bFull?15:10,6),I?Map->Stops[I].Name:FString(TEXT("Overview")),bFull?14:12,
                I==Region?Ink:Focus==Key?Lime:Paper);
        }
    }
    return Layer;
}
}
