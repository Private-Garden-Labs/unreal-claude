using UnrealBuildTool;

public class RuralExplorer : ModuleRules
{
    public RuralExplorer(ReadOnlyTargetRules Target) : base(Target)
    {
        PCHUsage = PCHUsageMode.UseExplicitOrSharedPCHs;
        PrivateDependencyModuleNames.AddRange(new[] {
            "Core", "CoreUObject", "Engine", "InputCore", "Slate", "SlateCore",
            "RHI", "Landscape", "EnhancedInput", "UMG", "Json"
        });
        if (Target.Platform == UnrealTargetPlatform.Win64)
            PrivateDependencyModuleNames.Add("DLSSBlueprint");
        if (Target.Platform == UnrealTargetPlatform.Mac)
            PrivateDependencyModuleNames.Add("RuralMetalFX");
        RuntimeDependencies.Add("$(ProjectDir)/AgentBridge/runner.cjs", StagedFileType.NonUFS);
    }
}
