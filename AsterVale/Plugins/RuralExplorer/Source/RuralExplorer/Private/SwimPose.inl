// Shared FFit uses the actual limb lengths and local joint frames of the active preset.
// The swimmer's mesh origin is 94 cm below the hips, even while pitched into a dive.
void UBikeRider::Swim(const FStroke& S,const TArray<FTransform>& Walk)
{
    auto* Mesh=GetSkelMeshComponent();
    FFit Fit(Mesh->GetSkeletalMeshAsset()->GetRefSkeleton(),GetProxyOnGameThread<FBikePoseProxy>().Local,Mesh->GetComponentScale().Z);
    const int32 Pelvis=Fit.Index(TEXT("pelvis"));
    if(Pelvis<0)return;
    const double Run=S.Effort,Dive=S.Immersion,Phase=S.Cycle*2.*PI;
    const double Stroke=Run*(1.-Dive);
    const double Breath=Stroke*FMath::Square(.5-.5*cos(Phase));
    const double BodyPitch=FMath::Lerp(-9.,-72.,Run)-Dive*(1.-Run)*16.+Dive*Run*(S.Pitch-17.);
    const double Roll=4.*sin(Phase)*(1.-Run)+S.Turn*13.*Run+4.*sin(Phase*2)*Dive;
    const auto Spine=[&](double Flex,double Weight){
        return FRotator(BodyPitch+Flex,3.*sin(Phase)*Weight*(1.-Run),Roll*Weight).Quaternion();
    };
    const auto Hips=Spine(-6.*Stroke+6.*Dive*sin(2*Phase),.5);
    Fit.Place(Pelvis,Hips*Fit.Rest[Pelvis].GetRotation(),FVector(0,0,94));
    auto Bend=[&](const TCHAR* Name,double Delta,double Weight){
        const int I=Fit.Index(Name);
        if(I>=0)Fit.Twist(I,Spine(Delta,Weight));
    };
    const double Lift=13.*Breath+5.*Run-3.*Dive*cos(Phase*2.);
    Bend(TEXT("spine_01"),Lift*.26,.58);
    Bend(TEXT("spine_02"),Lift*.58,.73);
    Bend(TEXT("spine_03"),Lift*.85,.91);
    Bend(TEXT("spine_04"),Lift,.96);
    Bend(TEXT("spine_05"),Lift,1.);
    const double Look=Lift+Run*(1.-Dive)*43.+Dive*23.;
    Bend(TEXT("neck_01"),Look*.57,.76);
    Bend(TEXT("neck_02"),Look*.81,.61);
    Bend(TEXT("head"),Look,.45);

    // In chest coordinates the wrist sweeps outward, catches, presses back,
    // narrows underneath the chin, then shoots past the shoulders for the glide.
    const FVector Sweep[]={{1,0,0},{.96,.21,.08},{.73,.54,.22},{.25,.68,.44},
        {-.04,.36,.61},{.18,-.13,.53},{.61,-.14,.28},{.96,-.04,.04}};
    const double Time=8.*S.Cycle;
    const int I=FMath::FloorToInt(Time);
    auto At=[&](int Offset){return Sweep[(I+Offset+8)%8];};
    const FVector Pull=FMath::CubicInterp(At(0),.5*(At(1)-At(-1)),At(1),.5*(At(2)-At(0)),Time-I);
    for(const int Side:{-1,1})
    {
        const double Sign=Side;
        const double Offset=Phase+(Side==-1?PI:0.);
        auto Joint=[&](const TCHAR* Name){return Fit.Index(*(FString(Name)+(Side<0?TEXT("_l"):TEXT("_r"))));};
        const int Clav=Joint(TEXT("clavicle")),Upper=Joint(TEXT("upperarm")),Lower=Joint(TEXT("lowerarm")),Hand=Joint(TEXT("hand"));
        const int Thigh=Joint(TEXT("thigh")),Calf=Joint(TEXT("calf")),Foot=Joint(TEXT("foot")),Ball=Joint(TEXT("ball"));
        if(FMath::Min3(Clav,Upper,Lower)<0 || Hand<0 || FMath::Min3(Thigh,Calf,Foot)<0 || Ball<0)continue;
        auto Rest=[&](int J){return Fit.Rest[J].GetLocation();};
        const FQuat Chest=Spine(Lift,1.);
        const double Extend=Run*FMath::Lerp(Pull.X,.93,Dive);
        Fit.Twist(Clav,Chest*FRotator(0,-Sign*6.*Extend,-Sign*14.*Extend).Quaternion());
        Fit.Refresh(Upper);
        const double Reach=(Rest(Lower)-Rest(Upper)).Size()+(Rest(Hand)-Rest(Lower)).Size();
        const FVector Paddle(.49+.26*sin(2.*Phase),Sign*(.48+.18*cos(2.*Phase)),-.24-.085*sin(Offset));
        const double CatchAngle=-17.-8.*Breath;
        const FVector Swim=FRotator(CatchAngle,0,0).RotateVector(FVector(Pull.Z,Sign*Pull.Y,Pull.X));
        const FVector Streamline(.08+.058*sin(2.*Phase),-.145*Sign,.986);
        FVector Aim=FMath::Lerp(Paddle,FMath::Lerp(Swim,Streamline,Dive),Run);
        Aim=Aim.GetClampedToMaxSize(.994);
        const FVector Pole=FMath::Lerp(FVector(-.6,.57*Sign,-.84),FVector(-.33,.88*Sign,-.46),Run);
        const FVector Target=Fit.Space[Upper].GetLocation()+Chest.RotateVector(Aim)*Reach;
        // Match the hand axes from the actual fingers. Rotate the palm into
        // the water on the catch, flatten it as the wrist recovers.
        FQuat Turn=Chest;
        const int Middle=Joint(TEXT("middle_01")),Index=Joint(TEXT("index_01")),Small=Joint(TEXT("pinky_01"));
        if(FMath::Min3(Middle,Index,Small)>=0)
        {
            const FQuat From=FRotationMatrix::MakeFromXY(Rest(Middle)-Rest(Hand),Rest(Index)-Rest(Small)).ToQuat();
            const FVector SurfaceTip=FRotator(CatchAngle,0,0).RotateVector(FVector(.04+.89*Pull.Z,.36*Sign*Pull.Y,1.-.51*Pull.Z));
            const FVector Tip=FMath::Lerp(FVector(1,.17*Sign*cos(2.*Phase),-.12),
                FMath::Lerp(SurfaceTip,FVector(.01,0,1),Dive),Run);
            const FQuat To=FRotationMatrix::MakeFromXY(Tip,FVector(.12,-Sign,0)).ToQuat();
            Turn=Chest*To*From.Inverse();
        }
        Fit.Limb(Upper,Lower,Hand,Target,Chest.RotateVector(Pole),Turn*Fit.Rest[Hand].GetRotation());

        // The knees fold after the catch. Heels separate, then the feet whip
        // shut. In deeper water the propulsive wave travels hip to knee to foot.
        const double Fold=FMath::Pow(.5+.5*cos(Phase-3.63),2.6);
        const double Kick=FMath::Pow(.5+.5*cos(Phase-4.39),3.);
        const double HipAngle=FMath::Lerp(30.+21.*sin(Offset),FMath::Lerp(-9.+38.*Fold,
            1.+11.*sin(Phase*2.),Dive),Run);
        const double Flex=FMath::Lerp(59.+29.*sin(Offset-.86),FMath::Lerp(6.+94.*Fold,
            12.+11.*sin(Phase*2.-.98),Dive),Run);
        const double Open=FMath::Lerp(21.+10.*cos(Offset),FMath::Lerp(2.+23.*Kick,2.,Dive),Run);
        const FQuat HipTurn=Hips*FRotator(HipAngle,0,-Sign*Open).Quaternion();
        const FQuat ShinTurn=HipTurn*FRotator(-Flex,0,-Sign*7.*Kick*Stroke).Quaternion();
        Fit.Twist(Thigh,HipTurn);
        Fit.Twist(Calf,ShinTurn);
        const double Toe=FMath::Lerp(-24.,-48.+39.*Kick*(1.-Dive),Run);
        Fit.Twist(Foot,ShinTurn*FRotator(Toe,Sign*(5.+19.*Kick*Stroke),0).Quaternion());
    }
    if(S.Blend<1 && Walk.Num()==Fit.Local.Num())
        for(int J=0;J<Walk.Num();++J)Fit.Local[J].BlendWith(Walk[J],1.-S.Blend);
    Fit.StowAccessories();
}
