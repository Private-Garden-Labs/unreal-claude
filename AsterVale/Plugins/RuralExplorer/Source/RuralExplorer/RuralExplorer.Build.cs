using UnrealBuildTool;

public class RuralExplorer : ModuleRules
{
    public RuralExplorer(ReadOnlyTargetRules Target) : base(Target)
    {
        PCHUsage = PCHUsageMode.UseExplicitOrSharedPCHs;
        PrivateDependencyModuleNames.AddRange(new[] {
            "Core", "CoreUObject", "Engine", "InputCore", "Slate", "SlateCore",
            "RHI", "Landscape", "EnhancedInput", "UMG", "Json", "ApplicationCore", "ProceduralMeshComponent",
            "HTTP", "Water", "Niagara", "RenderCore", "ImageCore", "Soundscape", "GameplayTags", "AudioMixer"
        });
        if (Target.Platform == UnrealTargetPlatform.Win64)
        {
            PrivateDependencyModuleNames.Add("DLSSBlueprint");
            AddEngineThirdPartyPrivateStaticDependencies(Target, "GameInputLibrary");
            PublicSystemLibraries.Add("hid.lib");
        }
        if (Target.Platform == UnrealTargetPlatform.Mac)
            PrivateDependencyModuleNames.Add("RuralMetalFX");
    }
}
