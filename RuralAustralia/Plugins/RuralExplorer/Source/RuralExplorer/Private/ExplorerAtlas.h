#pragma once
#include "CoreMinimal.h"
#include "Widgets/SLeafWidget.h"
#include "Engine/Texture2D.h"
#include "ExplorerViewport.h"

namespace Explorer
{
struct FStop
{
    int32 Key;
    FString Name;
    FVector2D Position; // metres north and east
    FString Distance;
    FVector2D Arrival=FVector2D::ZeroVector;
};

struct FSurvey
{
    TArray<FStop> Stops;
    TArray<FStop> Buildings;
    FVector2D Player;
    double Yaw=0;
    double Span=1020;
    FString Name;
    explicit FSurvey(UExplorerViewport* Client);
};

class SAtlas : public SLeafWidget
{
public:
    SLATE_BEGIN_ARGS(SAtlas) {}
    SLATE_END_ARGS()
    void Construct(const FArguments&, UExplorerViewport* Owner, TSharedRef<FSurvey> Survey);
    virtual FVector2D ComputeDesiredSize(float) const override { return {480,480}; }
    virtual int32 OnPaint(const FPaintArgs&, const FGeometry& Geometry, const FSlateRect&,
        FSlateWindowElementList& Elements, int32 Layer, const FWidgetStyle&, bool) const override;
    virtual FReply OnMouseWheel(const FGeometry&, const FPointerEvent&) override;
    virtual FReply OnMouseButtonDown(const FGeometry&, const FPointerEvent&) override;
    virtual FReply OnMouseButtonUp(const FGeometry&, const FPointerEvent&) override;
    virtual FReply OnMouseMove(const FGeometry&, const FPointerEvent&) override;
    virtual FCursorReply OnCursorQuery(const FGeometry&, const FPointerEvent&) const override;
    virtual void OnMouseLeave(const FPointerEvent& Event) override;
    void ZoomBy(double Factor);
    bool Navigate(FKey Key);
#if !UE_BUILD_SHIPPING
    bool ClickForCheck(int32 Key);
#endif
private:
    struct FHit { FSlateRect Rect; int32 Key; };
    mutable TArray<FHit> Hits;
    TWeakObjectPtr<UExplorerViewport> Client;
    TSharedPtr<FSurvey> Map;
    FSlateBrush Terrain;
    FVector2D Center=FVector2D(.5,.5);
    FVector2D Grab=FVector2D::ZeroVector;
    double Zoom=1;
    bool bFull=false;
    int32 Region=0;
    int32 Selected=0;
    int32 Hovered=0;
    void ShowRegion(int32 Index);
    void Activate(int32 Key);
    void Constrain();
    FVector2D UV(FVector2D World) const;
    int32 Hit(FVector2D Point) const;
};
}
