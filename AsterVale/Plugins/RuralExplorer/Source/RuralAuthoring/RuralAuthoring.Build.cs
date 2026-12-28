using UnrealBuildTool;

public class RuralAuthoring : ModuleRules
{
    public RuralAuthoring(ReadOnlyTargetRules Target) : base(Target)
    {
        PCHUsage = PCHUsageMode.UseExplicitOrSharedPCHs;
        PrivateDependencyModuleNames.AddRange(new[] {
            "Core", "CoreUObject", "Engine", "PCG", "Landscape", "UnrealEd",
            "AnimationCore", "AssetRegistry", "GeometryCore", "MeshDescription", "StaticMeshDescription",
            "SkeletalMeshDescription", "ModelingComponentsEditorOnly"
        });
    }
}
