#include "ExplorerAtlas.h"
#include "ValeStyle.h"
#include "Engine/World.h"
#include "GameFramework/Pawn.h"
#include "GameFramework/PlayerController.h"
#include "Layout/Clipping.h"
#include "Rendering/DrawElements.h"

namespace Explorer
{
// A moving crop of the atlas, in metres. Only the heading needle rotates.
// The texture, coverage and landmarks all come from the same regional survey.
class SMiniMap : public SLeafWidget
{
public:
    SLATE_BEGIN_ARGS(SMiniMap) {}
    SLATE_END_ARGS()

    void Construct(const FArguments&, UExplorerViewport* Owner)
    {
        Client = Owner;
        Terrain.DrawAs = ESlateBrushDrawType::RoundedBox;
        Terrain.ImageType = ESlateBrushImageType::FullColor;
        SetVisibility(EVisibility::HitTestInvisible);
        ForceVolatile(true);
    }

    virtual void Tick(const FGeometry&, double, float) override
    {
        if (!Client.IsValid() || !Client->ShowMiniMap()) return;
        UTexture2D* Atlas = Client->Atlas();
        if (!Atlas || (Survey && Atlas == Source.Get())) return;
        const auto* PC = Client->GetWorld() ? Client->GetWorld()->GetFirstPlayerController() : nullptr;
        if (!PC || !PC->GetPawn()) return;
        Source = Atlas;
        Terrain.SetResourceObject(Atlas);
        Terrain.ImageSize = FVector2f(Atlas->GetSizeX(), Atlas->GetSizeY());
        Survey = MakeShared<FSurvey>(Client.Get());
    }

    virtual FVector2D ComputeDesiredSize(float) const override { return FVector2D::ZeroVector; }
    virtual int32 OnPaint(const FPaintArgs&, const FGeometry& G, const FSlateRect&,
        FSlateWindowElementList& Out, int32 Layer, const FWidgetStyle&, bool) const override
    {
        if (!Client.IsValid() || Client->Conversing() || !Client->ShowMiniMap() || !Client->GetWorld() || !Source.IsValid() ||
            !Survey || !(Survey->Span > 0.)) return Layer;
        const auto* PC = Client->GetWorld()->GetFirstPlayerController();
        if (!PC || !PC->GetPawn()) return Layer;

        using V = FVector2D;
        using namespace ValeUI;
        constexpr auto None = ESlateDrawEffect::None;
        constexpr double Radius = 79.;
        constexpr double Metres = 116.;
        const V View = G.GetLocalSize();
        const double Unit = FMath::Min(View.Y / 1080., View.X / 1440.);
        if (Unit <= 0.) return Layer;
        const double Scale = Unit * FMath::Clamp(Client->MiniMapScale(), .8f, 1.25f);
        const double Margin = 37. * Unit + (Radius + 6.) * Scale;
        const V Center(Margin, View.Y - Margin);
        const V Player = V(PC->GetPawn()->GetActorLocation()) / 100.;
        const V UV = V(.5, .5) + V(Player.Y, -Player.X) / Survey->Span;
        const V Start = UV - V(Metres, Metres) / Survey->Span;
        const V End = UV + V(Metres, Metres) / Survey->Span;
        Terrain.SetUVRegion(FBox2f(FVector2f(Start), FVector2f(End)));

        auto Geo = [&](V At, V Size) {
            return G.ToPaintGeometry(FVector2f(Size), FSlateLayoutTransform(float(Scale), FVector2f(Center + At * Scale)));
        };
        auto Circle = [&](V At, double R, FLinearColor Color) {
            FSlateDrawElement::MakeBox(Out, ++Layer, Geo(At - V(R,R), V(2*R,2*R)), Disc(), None, Color);
        };
        auto Stroke = [&](TArray<FVector2f> Points, float Thickness, FLinearColor Color) {
            FSlateDrawElement::MakeLines(Out, ++Layer, Geo({0,0},{1,1}), MoveTemp(Points), None, Color, true, Thickness);
        };

        // Keep the needle centred at the very edge of the survey. Clip the
        // sampled terrain there to avoid mirrored or stretched scenery.
        Circle({0,1.5}, Radius + 7., Alpha(Pine, .40f));
        Circle({0,0}, Radius + 5.5, Alpha(Pine, .82f));
        Circle({0,0}, Radius + 1.25, Alpha(Linen, .75f));
        Circle({0,0}, Radius, Pine);
        const bool Partial = Start.X < 0. || Start.Y < 0. || End.X > 1. || End.Y > 1.;
        if (Partial)
        {
            const V ClipOrigin = -UV * (Survey->Span * Radius / Metres);
            const V ClipSize = V(1,1) * (Survey->Span * Radius / Metres);
            Out.PushClip(FSlateClippingZone(Geo(ClipOrigin, ClipSize)));
        }
        FSlateDrawElement::MakeBox(Out, ++Layer, Geo({-Radius,-Radius},{2*Radius,2*Radius}), &Terrain, None,
            FLinearColor(.97f, .98f, .92f, .93f));
        if (Partial) Out.PopClip();

        for (const FStop& Stop : Survey->Stops)
        {
            const V Point = V(Stop.Position.Y - Player.Y, Player.X - Stop.Position.X) * (Radius / Metres);
            const double R = Point.SizeSquared();
            if (R > FMath::Square(Radius - 10.) || R < 18. * 18.) continue;
            Circle(Point, 4., Alpha(Pine, .87f));
            Circle(Point, 2.45, Linen);
        }

        // North stays on the bezel and out of the survey, even at small sizes.
        for (FVector2f Axis : {FVector2f(-1,0), FVector2f(1,0), FVector2f(0,1)})
            Stroke({Axis * 79.f, Axis * 84.f}, 1.6f, Linen);
        Circle({0,-82}, 11., Alpha(Pine, .95f));
        Stroke({{-3.3f,-77.5f},{-3.3f,-86.5f},{3.3f,-77.5f},{3.3f,-86.5f}}, 1.75f, Linen);

        // Survey X points north and Y points east. The camera, rather than a
        // turning animation on the character, establishes where we're looking.
        const double Yaw = FMath::DegreesToRadians(PC->GetControlRotation().Yaw);
        const V Forward(FMath::Sin(Yaw), -FMath::Cos(Yaw)), East(-Forward.Y, Forward.X);
        const V Tip = Forward * 12.5, Left = -Forward * 8. - East * 8.5;
        const V Tail = -Forward * 4., Right = -Forward * 8. + East * 8.5;
        Stroke({FVector2f(Tip),FVector2f(Left),FVector2f(Tail),FVector2f(Right),FVector2f(Tip)}, 4.f, Pine);
        auto Vertex = [&](V At, FLinearColor Color) {
            return FSlateVertex::Make(G.GetAccumulatedRenderTransform(), FVector2f(Center + At * Scale),
                FVector2f(.5f,.5f), Color.ToFColorSRGB());
        };
        const TArray<FSlateVertex> Needle = {Vertex(Tip, Linen), Vertex(Left, Linen), Vertex(Tail, Straw), Vertex(Right, Straw)};
        const TArray<SlateIndex> Indices = {0,1,2, 0,2,3};
        FSlateDrawElement::MakeCustomVerts(Out, ++Layer, White()->GetRenderingResource(FVector2f(1,1), float(Scale)),
            Needle, Indices, nullptr, 0, 0);
        return Layer;
    }
private:
    TWeakObjectPtr<UExplorerViewport> Client;
    TWeakObjectPtr<UTexture2D> Source;
    TSharedPtr<FSurvey> Survey;
    mutable FSlateBrush Terrain;
};

TSharedRef<SWidget> MakeMiniMap(UExplorerViewport* Client)
{
    return SNew(SMiniMap, Client);
}
}
