using UnrealBuildTool;

public class RuralMetalFX : ModuleRules
{
    public RuralMetalFX(ReadOnlyTargetRules Target) : base(Target)
    {
        PCHUsage = PCHUsageMode.UseExplicitOrSharedPCHs;
        PrivateDependencyModuleNames.AddRange(new[] {
            "Core", "CoreUObject", "Engine", "Projects", "RHI", "RenderCore", "Renderer", "MetalRHI"
        });
        AddEngineThirdPartyPrivateStaticDependencies(Target, "MetalCPP");
        PublicFrameworks.AddRange(new[] { "Metal", "MetalFX" });
    }
}
