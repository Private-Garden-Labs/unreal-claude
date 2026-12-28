#pragma once

#include "CoreMinimal.h"

namespace RuralMetalFX
{
    RURALMETALFX_API void Initialize();
    RURALMETALFX_API bool Available();
    RURALMETALFX_API bool Active();
    RURALMETALFX_API void Select(bool bMetalFX);
    RURALMETALFX_API void ApplyScale();
    RURALMETALFX_API void SelectScale(int32 Index);
    RURALMETALFX_API int32 ScaleIndex();
}
