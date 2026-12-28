#pragma once

// Hand-drawn stroke alphabet for the corn exchange. Distances in centimetres
// across/down the writing surface. No canvas, texture upload or engine font.
// The same strokes are measured by the offline clearance and legibility tests.
#include <cmath>
#include <cstdint>

namespace ValeLedger::Hand
{
    // One point per pair. Ascenders start at 0, the x-height starts at 3,
    // the baseline is 9 and a..c mark descenders. Lift at /, round at ~.
    struct Letter { int Width; const char* Path; };
    inline Letter Alphabet(char C)
    {
        switch (C)
        {
        case 'A': return {8, "09 40 89 / 16 66"};
        case 'B': return {7, "10 19 ~ 01 20 50 61 63 44 14 ~ 34 65 76 68 49 09"};
        case 'C': return {7, "~ 71 50 30 11 03 06 18 39 59 78"};
        case 'D': return {7, "10 19 ~ 01 20 40 61 73 76 68 49 09"};
        case 'E': return {7, "70 10 19 79 / 04 54"};
        case 'F': return {7, "19 10 70 / 04 54"};
        case 'G': return {7, "~ 71 50 20 02 06 18 39 59 78 / 75 79 / 44 74"};
        case 'H': return {7, "00 09 / 70 79 / 04 74"};
        case 'I': return {4, "00 40 / 20 29 / 09 49"};
        case 'J': return {6, "20 60 ~ 50 56 48 39 19 07"};
        case 'K': return {7, "00 09 / 70 05 / 34 79"};
        case 'L': return {6, "00 09 69"};
        case 'M': return {9, "09 10 45 80 99"};
        case 'N': return {7, "09 00 79 70"};
        case 'O': return {7, "~ 40 20 02 06 18 39 59 78 75 72 50 30"};
        case 'P': return {7, "10 19 ~ 01 20 50 71 73 55 15"};
        case 'Q': return {7, "~ 40 20 02 06 18 39 59 78 75 72 50 30 / 46 7a"};
        case 'R': return {7, "10 19 ~ 01 20 50 61 63 45 15 / 34 79"};
        case 'S': return {7, "~ 71 50 20 01 03 24 55 76 78 59 29 08"};
        case 'T': return {8, "01 80 / 40 49"};
        case 'U': return {7, "~ 00 07 18 39 59 78 70"};
        case 'V': return {8, "00 49 80"};
        case 'W': return {10,"00 29 53 89 a0"};
        case 'X': return {7, "00 79 / 70 09"};
        case 'Y': return {8, "00 45 80 / 45 49"};
        case 'Z': return {7, "00 70 09 79 / 24 54"};
        case 'a': return {6, "~ 54 43 23 04 07 19 38 56 ~ 53 58 69"};
        case 'b': return {5, "00 09 ~ 06 23 43 55 57 39 19 08"};
        case 'c': return {5, "~ 54 33 13 05 07 19 39 58"};
        case 'd': return {6, "~ 54 33 13 05 07 19 38 56 ~ 50 58 69"};
        case 'e': return {5, "~ 06 36 55 43 23 04 07 19 39 58"};
        case 'f': return {5, "~ 50 30 21 19 0b / 04 44"};
        case 'g': return {5, "~ 54 33 13 05 07 19 38 56 ~ 53 59 4b 2c 0b"};
        case 'h': return {5, "00 09 ~ 06 23 43 55 59"};
        case 'i': return {2, "~ 13 18 29 / 10 11"};
        case 'j': return {3, "~ 33 3a 2c 0c / 30 31"};
        case 'k': return {5, "00 09 / 53 06 / 25 59"};
        case 'l': return {2, "~ 00 07 09 29"};
        case 'm': return {8, "03 09 ~ 05 23 43 49 ~ 45 63 83 89"};
        case 'n': return {5, "03 09 ~ 05 23 43 55 59"};
        case 'o': return {5, "~ 33 13 05 07 19 39 58 55 43 23"};
        case 'p': return {5, "03 0c ~ 05 23 43 55 57 39 18 07"};
        case 'q': return {5, "~ 54 33 13 05 07 19 38 56 / 53 5c"};
        case 'r': return {4, "03 09 ~ 06 23 43"};
        case 's': return {5, "~ 54 33 13 04 15 46 58 39 19 08"};
        case 't': return {4, "~ 21 18 29 48 / 03 43"};
        case 'u': return {6, "~ 03 08 19 38 56 ~ 53 58 69"};
        case 'v': return {6, "03 39 63"};
        case 'w': return {8, "03 29 45 69 83"};
        case 'x': return {5, "03 59 / 53 09"};
        case 'y': return {5, "~ 03 08 19 38 56 ~ 53 59 4b 2c 0b"};
        case 'z': return {5, "03 53 09 59"};
        case '0': return {6, "~ 40 20 02 06 18 39 58 66 62 50 30"};
        case '1': return {4, "02 30 29 / 09 49"};
        case '2': return {6, "~ 02 11 30 50 62 54 18 / 18 09 69"};
        case '3': return {6, "~ 01 20 50 61 63 44 24 ~ 34 55 66 68 49 19 08"};
        case '4': return {7, "50 06 76 / 50 59"};
        case '5': return {6, "60 10 04 ~ 04 23 43 65 67 49 19 08"};
        case '6': return {6, "~ 50 30 11 03 06 18 39 58 66 54 34 15 06"};
        case '7': return {7, "00 70 29 / 24 64"};
        case '8': return {6, "~ 34 13 01 20 50 61 53 34 15 07 18 39 59 68 66 45 34"};
        case '9': return {6, "~ 65 46 26 04 02 20 40 61 65 58 49 29"};
        case '/': return {5, "09 50"};
        case '-': return {5, "05 54"};
        case ' ': return {3, ""};
        default:  return {6, "~ 02 20 50 62 35 36 / 38 39"};
        }
    }

    struct Page
    {
        const char* Season;
        int Day, Farm, Mill, Flour, Sold;
        bool Flood, Debris;
        int Lamps; // 0 bare, 1 requested, 2 funded, 3 open
    };

    struct Point { double X, Y; };
    struct Tint { double R, G, B; };
    enum class Part : unsigned char
    {
        Dust, Ornament, Name, Date, Farm, Mill, Flour, Sold,
        FarmCount, MillCount, FlourCount, SoldCount, River, Wheel, Lamps
    };

    // Four chronological corners in face coordinates. Cut once down the
    // diagonal to leave no T-junctions in the slender chalk marks.
    struct Mark
    {
        Point A, B, C, D;
        double Depth;
        Tint Colour;
        Part Field;
    };

    constexpr Tint Ivory{.93, .875, .714}, Pale{.789, .789, .68}, Straw{.947, .672, .287};
    constexpr Tint RiverGreen{.426, .866, .723}, Clay{.998, .443, .253};
    constexpr Tint Line{.376, .375, .297};
    inline Tint Tone(Tint T, double K) { return {T.R*K, T.G*K, T.B*K}; }
    inline Point Half(Point A, Point B) { return {(A.X+B.X)*.5, (A.Y+B.Y)*.5}; }
    inline int Unit(char C) { return C >= 'a' ? C-'a'+10 : C-'0'; }

    struct Figure
    {
        char Digits[12]{};
        explicit Figure(int Value)
        {
            int Count=0;
            do
            {
                Digits[Count++]=char('0'+Value%10);
                Value/=10;
            } while (Value>0);
            for (int I=0; I<Count/2; ++I)
            {
                const char C=Digits[I];
                Digits[I]=Digits[Count-1-I];
                Digits[Count-1-I]=C;
            }
        }
    };

    // Independent seeds keep the permanent marks still when a date,
    // condition or quantity is rubbed out and replaced.
    template<class Writer>
    struct Chalk
    {
        Writer& Emit;
        std::uint32_t Seed=1;
        Part Field=Part::Dust;
        double Depth=5.795;

        double Jitter()
        {
            Seed=Seed*1664525u+1013904223u;
            return double(Seed>>8)*(1./8388608.)-1.;
        }
        void Begin(Part Area, double Offset=5.941)
        {
            Seed=27539u+307459u*std::uint32_t(Area);
            Field=Area;
            Depth=Offset;
        }
        void Stroke(Point A, Point B, double Size, Tint Colour, double Tail=.97)
        {
            const double X=B.X-A.X, Y=B.Y-A.Y, L=std::sqrt(X*X+Y*Y);
            if (L<.02) return;
            const double U=X/L, V=Y/L;
            const double R=Size*(.492+.042*Jitter()), S=Size*Tail*(.48+.051*Jitter());
            const double L1=.79*R, L2=.72*S;
            Emit(Mark{
                {A.X-U*L1+V*R, A.Y-V*L1-U*R}, {B.X+U*L2+V*S, B.Y+V*L2-U*S},
                {B.X+U*L2-V*S, B.Y+V*L2+U*S}, {A.X-U*L1-V*R, A.Y-V*L1+U*R},
                Depth, Tone(Colour,.913+.084*Jitter()), Field});
        }
        void Glyph(const char* Path, double X, double Y, double SX, double SY,
                   double Size, Tint Colour)
        {
            const double Lean=.092+.057*Jitter();
            const auto Node=[&](const char* P)
            {
                const double H=Unit(P[1])-4.5;
                return Point{X+(Unit(P[0])-H*Lean+.082*Jitter())*SX, Y+(H+.058*Jitter())*SY};
            };
            while (*Path)
            {
                const bool Smooth=*Path=='~';
                if (Smooth || *Path=='/') Path+=2;
                Point Last=Node(Path);
                Path+=2;
                while (*Path)
                {
                    ++Path;
                    if (*Path=='/' || *Path=='~') break;
                    const Point P=Node(Path);
                    Path+=2;
                    if (Smooth && *Path && Path[1]!='/' && Path[1]!='~')
                    {
                        const Point Next=Node(Path+1);
                        // Quadratic corner, in the same hand as the straight strokes.
                        const Point End=Half(P,Next);
                        const Point Corner=Half(P,Half(Last,End));
                        Stroke(Last,Corner,Size,Colour);
                        Stroke(Corner,End,Size,Colour);
                        Last=End;
                    }
                    else
                    {
                        Stroke(Last,P,Size,Colour);
                        Last=P;
                    }
                }
            }
        }
        static double Width(const char* Text, double Gap)
        {
            double Span=0.;
            for (auto P=Text; *P; ++P)
                Span+=Alphabet(*P).Width+(P!=Text ? Gap : 0.);
            return Span;
        }
        // Centre on (X,Y) unless aligned to one side of it. Very long
        // cumulative sales are condensed only within their own field.
        double Write(Part Area, const char* Text, Tint Colour, double X, double Y,
                     double Height, double Limit, double Gap=2.65, double Align=.5)
        {
            Begin(Area);
            const double Scale=Height/9., Units=Width(Text,Gap);
            const double SX=Scale*Units>Limit ? Limit/Units : Scale;
            const double SY=(.58*Scale+.42*SX);
            const double Span=SX*Units;
            X-=Span*Align;
            for (auto P=Text; *P; ++P)
            {
                const auto Lettering=Alphabet(*P);
                const double Pressure=SX*(1.109+.074*Jitter());
                const double Rise=Y+.225*SY*Jitter(), HeightScale=SY*(1.+.037*Jitter());
                Glyph(Lettering.Path,X,Rise,SX,HeightScale,Pressure,Colour);
                X+=SX*(Gap+Lettering.Width);
            }
            return Span;
        }
        void Slate()
        {
            Begin(Part::Dust,5.742);
            // The iron nail heads and timber frame stand proud of this rubbed
            // surface. A low-contrast streak should disappear at a distance.
            Emit(Mark{{-91.46,-52.06},{91.46,-52.06},{91.46,52.32},{-91.46,52.32},
                      Depth,{.027,.041,.039},Field});
            Depth=5.788;
            for (int I=0; I<83; ++I)
            {
                const double X=68.*Jitter(), Y=47.*Jitter();
                const double Length=2.+7.5*(1.+Jitter()), Tilt=Jitter()*Length*.19;
                const double Size=.114+.228*(1.+Jitter());
                const double Dust=.96+.279*Jitter();
                Stroke({X-Length,Y-Tilt},{X+Length,Y+Tilt},Size,Tone({.051,.065,.061},Dust),.31);
            }
            for (int I=0; I<105; ++I)
            {
                const double X=86.*Jitter(), Y=48.*Jitter();
                const double Length=.492+.392*Jitter(), Tilt=.24*Jitter();
                Stroke({X,Y},{X+Length,Y+Tilt},.165,{.146,.149,.136},.45);
            }
        }
        void Wheat(double Side)
        {
            const auto Stalk=[&](double X){ return Point{Side*X,-41.+(X-65.)*.221}; };
            Stroke(Stalk(53.),Stalk(80.),.61,Straw,.42);
            for (int I=0; I<5; ++I)
            {
                const auto Node=Stalk(57.+3.28*I);
                for (int J=-1; J<=1; J+=2)
                {
                    Point P{Node.X-Side*1.54, Node.Y+J*1.85-.15};
                    Point Q{Node.X-Side*5.13, Node.Y+J*3.9-1.11};
                    Stroke(Node,P,.58,Straw,2.4);
                    Stroke(P,Q,1.31,Straw,.14);
                    Stroke({P.X+Side*.4,P.Y+.64*J},Q,.357,Straw,.42);
                }
            }
            Stroke(Stalk(55.),Stalk(49.),1.4,Straw,.24);
        }
        void Rule(double X1, double X2, double Y)
        {
            for (int I=0; I<8; ++I)
            {
                const double X=X1+(X2-X1)*I/8., R=X1+(X2-X1)*(I+1)/8.;
                const double Lift=.205*Jitter();
                Stroke({X,Y},{R,Y+Lift},.483,Line,I==7 ? .28 : .95);
            }
        }
        void Entry(Part Label, Part Count, const char* Text, int Value, double Left, double Y)
        {
            const Figure Number(Value);
            const bool LongTotal=Value>=10000;
            const double Margin=LongTotal ? 69. : 64.;
            const double Space=Write(Label,Text,Ivory,Left,Y,9.43,LongTotal?20.:36.,2.8,0.);
            const double Used=Write(Count,Number.Digits,Straw,Left+Margin,Y-.46,10.03,Margin-3.-Space,2.78,1.);
            Begin(Part::Ornament,5.86);
            for (double X=Left+Space+4.; X<Left+60.-Used; X+=3.48)
            {
                const double Drop=.177*Jitter();
                Stroke({X,Y+2.68},{X+.53,Y+2.72+Drop},.678,Line);
            }
        }
        void Render(const Page& Book)
        {
            Slate();
            Begin(Part::Ornament,5.861);
            Wheat(-1.);
            Wheat(1.);
            Write(Part::Name,"WEIRFOLD",Ivory,0.,-40.67,10.73,87.,3.12);

            const Figure Day(Book.Day);
            char Date[32]{};
            int N=0;
            for (auto P=Book.Season; *P && N<9; ++P) Date[N++]=*P;
            for (auto P="  /  Day "; *P; ++P) Date[N++]=*P;
            for (auto P=Day.Digits; *P; ++P) Date[N++]=*P;
            const double HalfDate=Write(Part::Date,Date,Pale,0.,-27.46,7.44,115.)*.5;

            Begin(Part::Ornament,5.859);
            Rule(-79.,-HalfDate-5.,-26.);
            Rule(HalfDate+5.,79.,-26.);
            Stroke({.181,-17.65},{-.135,8.03},.55,Line,.55);
            Entry(Part::Farm,Part::FarmCount,"Farm",Book.Farm,-74.,-12.14);
            Entry(Part::Mill,Part::MillCount,"Mill",Book.Mill,10.,-12.14);
            Entry(Part::Flour,Part::FlourCount,"Flour",Book.Flour,-74.,2.32);
            Entry(Part::Sold,Part::SoldCount,"Sold",Book.Sold,10.,2.32);

            Begin(Part::Ornament,5.86);
            Rule(-79.,-.15,10.57);
            Rule(79.,.21,10.7);
            const Tint Water=Book.Flood ? Clay : RiverGreen;
            const char* Notice=Book.Flood ? "HIGH WATER / BRIDGE ONLY" : "FORD OPEN";
            const double Span=Write(Part::River,Notice,Water,0.,19.04,7.97,151.,2.91);
            if (Span<120.)
            {
                Begin(Part::Ornament,5.862);
                for (int S=-1; S<=1; S+=2)
                {
                    for (int I=0; I<2; ++I)
                    {
                        Point Last{S*(Span*.5+7.),18.8+I*2.35};
                        for (int K=1; K<=12; ++K)
                        {
                            Point Next{Last.X+S*1.72,18.8+I*2.35+.91*std::sin(K*1.04)};
                            Stroke(Last,Next,.603,Water,K==12?.215:.987);
                            Last=Next;
                        }
                    }
                }
            }

            const char* Race=Book.Debris ? "Wheel race obstructed" : "Mill feed clear";
            Write(Part::Wheel,Race,Pale,0.,Book.Lamps ? 30.12 : 32.21,7.33,151.);
            if (Book.Lamps)
            {
                const char* Status=Book.Lamps==3 ? "Bridge lamps installed" :
                    Book.Lamps==2 ? "Lamps in the works" : "Lamps requested";
                Write(Part::Lamps,Status,Straw,0.,41.14,6.94,151.);
            }
            else
            {
                Begin(Part::Ornament,5.859);
                Rule(-23.,22.,42.);
                Rule(-15.,12.,43.29);
            }
        }
    };

    template<class Writer>
    void DrawMill(int Sacks,int Flour,Writer&& Emit)
    {
        // The small slate has a clear face of 42.7 x 31.1 cm. Reserve the
        // lower edge for a chalk rest, use straw for figures as at market.
        Chalk<Writer> Pen{Emit};
        Pen.Write(Part::Mill,"Sacks",Ivory,-18.5,-6.91,6.65,22.5,2.4,0.);
        Pen.Write(Part::MillCount,Figure(Sacks).Digits,Straw,18.3,-7.16,7.56,11.23,2.4,1.);
        Pen.Begin(Part::Ornament,5.86);
        Pen.Rule(-18.85,18.85,-.71);
        Pen.Write(Part::Flour,"Flour",Ivory,-18.5,5.84,6.65,22.5,2.4,0.);
        Pen.Write(Part::FlourCount,Figure(Flour).Digits,Straw,18.3,5.58,7.56,11.23,2.4,1.);
    }

    template<class Writer>
    void Draw(const Page& Book, Writer&& Emit)
    {
        Chalk<Writer>{Emit}.Render(Book);
    }
}
