#pragma once

#include "CoreMinimal.h"
#include "Brushes/SlateRoundedBoxBrush.h"
#include "Styling/CoreStyle.h"
#include "Widgets/Images/SImage.h"
#include "Widgets/Layout/SBox.h"
#include "Widgets/Layout/SScaleBox.h"
#include "Widgets/Text/STextBlock.h"

namespace Explorer::ValeUI
{
inline const FLinearColor Pine(.009f, .022f, .020f);
inline const FLinearColor Linen(.965f, .950f, .860f);
inline const FLinearColor Sage(.625f, .688f, .625f);
inline const FLinearColor Straw(.970f, .705f, .330f);
inline const FLinearColor Rule(.890f, .920f, .810f, .200f);
inline const FLinearColor Wash(.700f, .770f, .630f, .095f);

inline FLinearColor Alpha(FLinearColor Color, float Opacity)
{
    Color.A = Opacity;
    return Color;
}

inline FSlateFontInfo Font(int32 Points, const char* Weight = "Regular", int32 Tracking = 0)
{
    FSlateFontInfo Result = FCoreStyle::GetDefaultFontStyle(FName(Weight), Points);
    Result.LetterSpacing = Tracking;
    return Result;
}

inline TSharedRef<STextBlock> Label(const FString& Text, int32 Points, FLinearColor Color = Linen,
    const char* Weight = "Regular", int32 Tracking = 0)
{
    return SNew(STextBlock).Text(FText::FromString(Text)).Font(Font(Points, Weight, Tracking)).ColorAndOpacity(Color);
}

inline const FSlateBrush* White()
{
    return FCoreStyle::Get().GetBrush("WhiteBrush");
}

inline const FSlateBrush* Disc()
{
    static const FSlateRoundedBoxBrush Round(FLinearColor::White);
    return &Round;
}

inline const FSlateBrush* CaptionBrush()
{
    static const FSlateRoundedBoxBrush Brush(Alpha(Pine, .85f), 7.f);
    return &Brush;
}

inline const FButtonStyle* FlatButton()
{
    static const FButtonStyle Style = FButtonStyle()
        .SetNormal(FSlateNoResource()).SetHovered(FSlateNoResource()).SetPressed(FSlateNoResource())
        .SetDisabled(FSlateNoResource()).SetNormalPadding(FMargin(0)).SetPressedPadding(FMargin(0))
        .SetNormalForeground(Sage).SetHoveredForeground(Straw).SetPressedForeground(Linen);
    return &Style;
}

inline TSharedRef<SWidget> Divider()
{
    return SNew(SBox).HeightOverride(1)[ SNew(SImage).Image(White()).ColorAndOpacity(Rule) ];
}

// Layout in a fixed safe area. Scale together so text reflows identically at
// 720p and 2160p. A left-aligned menu keeps the horizon clear on wide monitors.
inline constexpr float CanvasWidth = 1600.f;
inline constexpr float CanvasHeight = 900.f;
inline TSharedRef<SWidget> Canvas(TSharedRef<SWidget> Body, EHorizontalAlignment Alignment = HAlign_Center)
{
    return SNew(SScaleBox).Visibility(EVisibility::SelfHitTestInvisible)
        .Stretch(EStretch::ScaleToFit).HAlign(Alignment).VAlign(VAlign_Center)
        [
            SNew(SBox).Visibility(EVisibility::SelfHitTestInvisible)
                .WidthOverride(CanvasWidth).HeightOverride(CanvasHeight)[ Body ]
        ];
}
}
