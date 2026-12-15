#pragma once

#include "CoreMinimal.h"

class FRHITexture;

namespace RuralMetalFX
{
    // One retained MetalFX scaler per view history. All calls except Supported
    // are made on the render thread, with encoding on UE's direct Metal queue.
    class FScaler
    {
    public:
        static bool Supported();
        FScaler(FIntPoint Input, FIntPoint Output);
        ~FScaler();
        FScaler(const FScaler&) = delete;
        FScaler& operator=(const FScaler&) = delete;
        bool Valid() const { return Native != nullptr; }
        void Encode(FRHITexture* Color, FRHITexture* Depth, FRHITexture* Motion, FRHITexture* Output,
                    FVector2f Jitter, float PreExposure, bool bReset) const;
    private:
        void* Native = nullptr;
    };

    void Fail(const TCHAR* Reason);
}
