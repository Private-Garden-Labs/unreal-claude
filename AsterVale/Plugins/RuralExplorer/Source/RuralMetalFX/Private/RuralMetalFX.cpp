#include "RuralMetalFX.h"
#include "MetalFXScaler.h"
#include "GlobalShader.h"
#include "Interfaces/IPluginManager.h"
#include "Modules/ModuleManager.h"
#include "RenderGraphUtils.h"
#include "RHIStaticStates.h"
#include "SceneViewExtension.h"
#include "ShaderCore.h"
#include "TemporalUpscaler.h"
#include <atomic>

DEFINE_LOG_CATEGORY_STATIC(LogRuralMetalFX, Log, All);

namespace RuralMetalFX
{
using UE::Renderer::Private::ITemporalUpscaler;

static constexpr TCHAR Name[] = TEXT("RuralMetalFX");
static constexpr TCHAR Section[] = TEXT("RuralExplorer");
static constexpr float Scales[] = {50.f, 58.f, 100.f * 2.f / 3.f};
static int32 Scale = 2;
static bool bSupported = false;
static bool bRequested = false;
static std::atomic<bool> Failed{false};

void Fail(const TCHAR* Reason)
{
    if (!Failed.exchange(true))
        UE_LOG(LogRuralMetalFX, Warning, TEXT("%s. Falling back to TSR for this session."), Reason);
}

bool Available() { return bSupported && !Failed.load(); }
bool Active() { return bRequested && Available(); }
int32 ScaleIndex() { return Scale; }

void ApplyScale()
{
    auto& CVars = IConsoleManager::Get();
    CVars.FindConsoleVariable(TEXT("r.AntiAliasingMethod"))->Set(4, ECVF_SetByConsole);
    CVars.FindConsoleVariable(TEXT("r.ScreenPercentage"))->Set(Scales[Scale], ECVF_SetByConsole);
    UE_LOG(LogRuralMetalFX, Display, TEXT("Selected %s at %.3f%%, MetalFX available %d"),
        Active() ? TEXT("MetalFX") : TEXT("TSR"), Scales[Scale], Available());
}

void SelectScale(int32 Index)
{
    if (Index < 0 || Index >= UE_ARRAY_COUNT(Scales)) return;
    Scale = Index;
    ApplyScale();
    GConfig->SetInt(Section, TEXT("MacScaleIndex"), Scale, GGameUserSettingsIni);
    GConfig->Flush(false, GGameUserSettingsIni);
}

void Select(bool bMetalFX)
{
    if (bMetalFX && !Available()) return;
    bRequested = bMetalFX;
    ApplyScale();
    GConfig->SetString(Section, TEXT("MacUpscaler"), bRequested ? TEXT("MetalFX") : TEXT("TSR"), GGameUserSettingsIni);
    GConfig->Flush(false, GGameUserSettingsIni);
}

class FPrepareMetalFXCS : public FGlobalShader
{
    DECLARE_GLOBAL_SHADER(FPrepareMetalFXCS);
    SHADER_USE_PARAMETER_STRUCT(FPrepareMetalFXCS, FGlobalShader);
public:
    BEGIN_SHADER_PARAMETER_STRUCT(FParameters, )
        SHADER_PARAMETER_STRUCT_REF(FViewUniformShaderParameters, View)
        SHADER_PARAMETER(FIntPoint, InputOrigin)
        SHADER_PARAMETER(FIntPoint, InputSize)
        SHADER_PARAMETER_RDG_TEXTURE(Texture2D, InputColor)
        SHADER_PARAMETER_RDG_TEXTURE(Texture2D, InputDepth)
        SHADER_PARAMETER_RDG_TEXTURE(Texture2D, InputVelocity)
        SHADER_PARAMETER_RDG_TEXTURE_UAV(RWTexture2D<float4>, OutColor)
        SHADER_PARAMETER_RDG_TEXTURE_UAV(RWTexture2D<float>, OutDepth)
        SHADER_PARAMETER_RDG_TEXTURE_UAV(RWTexture2D<float2>, OutMotion)
    END_SHADER_PARAMETER_STRUCT()
};
IMPLEMENT_GLOBAL_SHADER(FPrepareMetalFXCS, "/RuralMetalFX/Private/PrepareMetalFX.usf", "PrepareMetalFXCS", SF_Compute);

BEGIN_SHADER_PARAMETER_STRUCT(FEncodeParameters, )
    RDG_TEXTURE_ACCESS(Color, ERHIAccess::SRVCompute)
    RDG_TEXTURE_ACCESS(Depth, ERHIAccess::SRVCompute)
    RDG_TEXTURE_ACCESS(Motion, ERHIAccess::SRVCompute)
    RDG_TEXTURE_ACCESS(Output, ERHIAccess::UAVCompute)
END_SHADER_PARAMETER_STRUCT()

class FHistory final : public ITemporalUpscaler::IHistory, public FRefCountedObject
{
public:
    FHistory(FIntPoint In, FIntPoint Out) : Input(In), Output(Out), Scaler(In, Out) {}
    void AddRef() const override { FRefCountedObject::AddRef(); }
    FReturnedRefCountValue Release() const override { return FRefCountedObject::Release(); }
    FReturnedRefCountValue GetRefCount() const override { return FRefCountedObject::GetRefCount(); }
    const TCHAR* GetDebugName() const override { return Name; }
    uint64 GetGPUSizeBytes() const override { return 0; } // MetalFX owns its opaque history.
    const FIntPoint Input, Output;
    FScaler Scaler;
};

class FUpscaler final : public ITemporalUpscaler
{
public:
    const TCHAR* GetDebugName() const override { return Name; }
    float GetMinUpsampleResolutionFraction() const override { return 0.5f; }
    float GetMaxUpsampleResolutionFraction() const override { return 1.f; }
    ITemporalUpscaler* Fork_GameThread(const FSceneViewFamily&) const override { return new FUpscaler; }

    FOutputs AddPasses(FRDGBuilder& Graph, const FSceneView& View, const FInputs& Inputs) const override
    {
        const FIntPoint In = Inputs.SceneColor.ViewRect.Size();
        const FIntPoint Out = Inputs.OutputViewRect.Size();
        TRefCountPtr<FHistory> History = static_cast<FHistory*>(Inputs.PrevHistory.GetReference());
        const bool bNew = !History || History->Input != In || History->Output != Out;
        if (bNew) History = new FHistory(In, Out);

        auto MakeTexture = [&Graph](FIntPoint Size, EPixelFormat Format, const TCHAR* Label)
        {
            return Graph.CreateTexture(FRDGTextureDesc::Create2D(Size, Format, FClearValueBinding::None,
                TexCreate_ShaderResource | TexCreate_UAV | TexCreate_RenderTargetable), Label);
        };
        auto Output = MakeTexture(Out, PF_FloatRGBA, TEXT("RuralMetalFX.Output"));
        FOutputs Result;
        Result.FullRes = FScreenPassTexture(Output, Inputs.OutputViewRect);
        Result.NewHistory = History.GetReference();
        if (!History->Scaler.Valid() || !Inputs.SceneDepth.Texture || !Inputs.SceneVelocity.Texture)
        {
            // This view family already selected a third party upscaler. Supply a
            // valid frame now and let Unreal select its own TSR on the next one.
            Fail(TEXT("MetalFX scaler or temporal inputs unavailable"));
            AddDrawTexturePass(Graph, View, Inputs.SceneColor.Texture, Output,
                Inputs.SceneColor.ViewRect.Min, In, Inputs.OutputViewRect.Min, Out,
                TStaticSamplerState<SF_Bilinear>::GetRHI());
            return Result;
        }

        auto* Encode = Graph.AllocParameters<FEncodeParameters>();
        Encode->Color = MakeTexture(In, PF_FloatRGBA, TEXT("RuralMetalFX.Color"));
        Encode->Depth = MakeTexture(In, PF_R32_FLOAT, TEXT("RuralMetalFX.Depth"));
        Encode->Motion = MakeTexture(In, PF_G16R16F, TEXT("RuralMetalFX.Motion"));
        Encode->Output = Output;
        auto* Prep = Graph.AllocParameters<FPrepareMetalFXCS::FParameters>();
        Prep->View = View.ViewUniformBuffer;
        Prep->InputOrigin = Inputs.SceneColor.ViewRect.Min;
        Prep->InputSize = In;
        Prep->InputColor = Inputs.SceneColor.Texture;
        Prep->InputDepth = Inputs.SceneDepth.Texture;
        Prep->InputVelocity = Inputs.SceneVelocity.Texture;
        Prep->OutColor = Graph.CreateUAV(Encode->Color);
        Prep->OutDepth = Graph.CreateUAV(Encode->Depth);
        Prep->OutMotion = Graph.CreateUAV(Encode->Motion);
        TShaderMapRef<FPrepareMetalFXCS> Shader(GetGlobalShaderMap(View.GetFeatureLevel()));
        FComputeShaderUtils::AddPass(Graph, RDG_EVENT_NAME("Prepare MetalFX"), Shader, Prep,
            FComputeShaderUtils::GetGroupCount(In, 8));

        Graph.AddPass(RDG_EVENT_NAME("MetalFX Temporal"), Encode, ERDGPassFlags::Compute | ERDGPassFlags::NeverParallel,
            [History, Encode, Jitter = Inputs.TemporalJitterPixels, Exposure = Inputs.PreExposure,
             bReset = bNew || View.bCameraCut, bNew](FRHICommandListImmediate& Cmd)
            {
                Cmd.ImmediateFlush(EImmediateFlushType::FlushRHIThread);
                History->Scaler.Encode(Encode->Color->GetRHI(), Encode->Depth->GetRHI(),
                    Encode->Motion->GetRHI(), Encode->Output->GetRHI(), Jitter, Exposure, bReset);
                if (bNew)
                    UE_LOG(LogRuralMetalFX, Display, TEXT("MetalFX history %dx%d -> %dx%d"),
                        History->Input.X, History->Input.Y, History->Output.X, History->Output.Y);
            });
        return Result;
    }
};

class FViewExtension final : public FSceneViewExtensionBase
{
public:
    explicit FViewExtension(const FAutoRegister& Register) : FSceneViewExtensionBase(Register) {}
    void BeginRenderViewFamily(FSceneViewFamily& Family) override
    {
        if (!Active() || Family.GetTemporalUpscalerInterface() || Family.Views.Num() != 1) return;
        const FSceneView* View = Family.Views[0];
        if (View->bIsGameView && !View->bIsSceneCapture && !View->bIsPlanarReflection &&
            View->State && View->AntiAliasingMethod == AAM_TSR)
            Family.SetTemporalUpscalerInterface(new FUpscaler);
    }
};
static TSharedPtr<FViewExtension, ESPMode::ThreadSafe> Extension;

void Initialize()
{
    FString Method = TEXT("MetalFX");
    GConfig->GetString(Section, TEXT("MacUpscaler"), Method, GGameUserSettingsIni);
    GConfig->GetInt(Section, TEXT("MacScaleIndex"), Scale, GGameUserSettingsIni);
    Scale = FMath::Clamp(Scale, 0, 2);
    bSupported = FScaler::Supported();
    bRequested = Method == TEXT("MetalFX");
#if !UE_BUILD_SHIPPING
    if (FParse::Param(FCommandLine::Get(), TEXT("RuralMetalFX"))) bRequested = true;
    if (FParse::Param(FCommandLine::Get(), TEXT("RuralTSR"))) bRequested = false;
    if (FParse::Param(FCommandLine::Get(), TEXT("RuralNoMetalFX"))) bSupported = false;
#endif
    if (bSupported && !Extension) Extension = FSceneViewExtensions::NewExtension<FViewExtension>();
    ApplyScale();
}
}

class FRuralMetalFXModule final : public IModuleInterface
{
public:
    void StartupModule() override
    {
        const auto Plugin = IPluginManager::Get().FindPlugin(TEXT("RuralExplorer"));
        AddShaderSourceDirectoryMapping(TEXT("/RuralMetalFX"), Plugin->GetBaseDir() / TEXT("Shaders"));
    }
    void ShutdownModule() override { RuralMetalFX::Extension.Reset(); }
};
IMPLEMENT_MODULE(FRuralMetalFXModule, RuralMetalFX)
