#include "MetalFXScaler.h"
#include "IMetalDynamicRHI.h"
#include "RHIResources.h"
#import <MetalFX/MetalFX.h>

namespace RuralMetalFX
{
bool FScaler::Supported()
{
    return IsRHIMetal() && [MTLFXTemporalScalerDescriptor supportsDevice:(id<MTLDevice>)GDynamicRHI->RHIGetNativeDevice()];
}

FScaler::FScaler(FIntPoint Input, FIntPoint Output)
{
    @autoreleasepool
    {
        MTLFXTemporalScalerDescriptor* Desc = [[MTLFXTemporalScalerDescriptor alloc] init];
        Desc.inputWidth = Input.X;
        Desc.inputHeight = Input.Y;
        Desc.outputWidth = Output.X;
        Desc.outputHeight = Output.Y;
        Desc.colorTextureFormat = MTLPixelFormatRGBA16Float;
        Desc.depthTextureFormat = MTLPixelFormatR32Float;
        Desc.motionTextureFormat = MTLPixelFormatRG16Float;
        Desc.outputTextureFormat = MTLPixelFormatRGBA16Float;
        Desc.autoExposureEnabled = YES;
        Native = [Desc newTemporalScalerWithDevice:(id<MTLDevice>)GDynamicRHI->RHIGetNativeDevice()];
        [Desc release];
    }
}

FScaler::~FScaler()
{
    [(id<MTLFXTemporalScaler>)Native release];
}

void FScaler::Encode(FRHITexture* Color, FRHITexture* Depth, FRHITexture* Motion, FRHITexture* Output,
                     FVector2f Jitter, float PreExposure, bool bReset) const
{
    id<MTLFXTemporalScaler> Scaler = (id<MTLFXTemporalScaler>)Native;
    // The caller has submitted all producer passes. Wait for submission only,
    // keeping GPU work ordered on the same queue without waiting for GPU idle.
    GetIMetalDynamicRHI()->RHIRunOnQueue([=](MTL::CommandQueue* Queue)
    {
        @autoreleasepool
        {
            id<MTLCommandBuffer> Commands = [(id<MTLCommandQueue>)Queue commandBuffer];
            if (!Commands)
            {
                Fail(TEXT("Metal command buffer unavailable"));
                return;
            }
            Commands.label = @"Rural MetalFX Temporal";
            Scaler.colorTexture = (id<MTLTexture>)Color->GetNativeResource();
            Scaler.depthTexture = (id<MTLTexture>)Depth->GetNativeResource();
            Scaler.motionTexture = (id<MTLTexture>)Motion->GetNativeResource();
            Scaler.outputTexture = (id<MTLTexture>)Output->GetNativeResource();
            Scaler.depthReversed = YES;
            Scaler.motionVectorScaleX = 1.0f;
            Scaler.motionVectorScaleY = 1.0f;
            Scaler.jitterOffsetX = Jitter.X;
            Scaler.jitterOffsetY = Jitter.Y;
            Scaler.preExposure = PreExposure;
            Scaler.reset = bReset;
            [Scaler encodeToCommandBuffer:Commands];
            [Commands addCompletedHandler:^(id<MTLCommandBuffer> Buffer)
            {
                if (Buffer.status == MTLCommandBufferStatusError)
                    Fail(TEXT("MetalFX GPU command failed"));
                else if (bReset && Buffer.status == MTLCommandBufferStatusCompleted)
                    UE_LOG(LogTemp, Display, TEXT("MetalFX frame completed"));
            }];
            [Commands commit];
        }
    }, true);
}
}
