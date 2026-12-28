// Standalone QA. Exercise the exact lettering, live arithmetic and fit without
// touching a game save, renderer or imported font. Called by ledger.py.
#include "ValeLedger.Hand.h"
#include "ValeLife.Model.h"
#include <algorithm>
#include <array>
#include <cassert>
#include <chrono>
#include <cstdio>
#include <fstream>
#include <iomanip>
#include <string>
#include <vector>

namespace
{
    using namespace ValeLedger::Hand;
    struct Extent
    {
        double X1=200., X2=-200., Y1=200., Y2=-200.;
        int Pieces=0;
        void Include(Point P)
        {
            X1=std::min(X1,P.X);
            X2=std::max(X2,P.X);
            Y1=std::min(Y1,P.Y);
            Y2=std::max(Y2,P.Y);
        }
        double Clearance(const Extent& B) const
        {
            return std::max({X1-B.X2,B.X1-X2,Y1-B.Y2,B.Y1-Y2});
        }
    };
    double Cross(Point A, Point B, Point P)
    {
        return (B.X-A.X)*(P.Y-A.Y)-(B.Y-A.Y)*(P.X-A.X);
    }
    int MaxMarks=0, Pages=0;
    double Narrowest=100.;
    constexpr int Fields=int(Part::Lamps)+1;
    using Pieces=std::array<Extent,Fields>;
    Pieces Inspect(const Page& Book)
    {
        int Marks=0;
        Pieces Bounds;
        Draw(Book,[&](const Mark& M)
        {
            const bool Slate=M.Field==Part::Dust;
            const bool Back=Marks==0;
            assert(M.Depth>5.6 && M.Depth<6. && (!Back || Slate));
            assert(Cross(M.A,M.B,M.C)>0. && Cross(M.A,M.C,M.D)>0.);
            for (double C : {M.Colour.R,M.Colour.G,M.Colour.B})
                assert(C>0. && C<=1.);
            auto& Box=Bounds[int(M.Field)];
            ++Box.Pieces;
            for (auto P : {M.A,M.B,M.C,M.D})
            {
                assert(std::abs(P.X)<(Back?91.6:Slate?87.:84.));
                assert(std::abs(P.Y)<(Back?52.4:Slate?51.:48.5));
                Box.Include(P);
            }
            ++Marks;
        });
        assert(Marks<2400);
        ++Pages;
        MaxMarks=std::max(MaxMarks,Marks);
        for (int I=0; I<Fields; ++I)
        {
            const auto& A=Bounds[I];
            if (I==int(Part::Lamps) && !Book.Lamps)
            {
                assert(!A.Pieces);
                continue;
            }
            assert(A.Pieces>0);
            if (I<int(Part::Name)) continue;
            assert(A.Y2-A.Y1>6.2);
            for (int J=int(Part::Name); J<I; ++J)
            {
                const double Gap=A.Clearance(Bounds[J]);
                if (Gap<.57)
                    std::fprintf(stderr,"Fields %d & %d clearance %.3f Day %d\n",I,J,Gap,Book.Day);
                assert(Gap>=.57);
                Narrowest=std::min(Narrowest,Gap);
            }
        }
        return Bounds;
    }

    // Write original mesh geometry only, for the optional ortho drawing.
    void Capture(const std::string& Name, const Page& Book)
    {
        constexpr const char* Names[]={"dust","ornament","heading","date","farm","mill","flour","sold",
            "grain","stock","ground","sales","ford","race","lamps"};
        static_assert(sizeof(Names)/sizeof(*Names)==Fields);
        std::ofstream Out(Name+".txt");
        Out<<std::setprecision(9);
        Draw(Book,[&](const Mark& M)
        {
            Out<<Names[int(M.Field)]<<" ";
            for (auto P : {M.A,M.B,M.C,M.D}) Out<<P.X<<" "<<P.Y<<" ";
            Out<<M.Depth<<" "<<M.Colour.R<<" "<<M.Colour.G<<" "<<M.Colour.B<<"\n";
        });
        assert(Out.good());
    }
    const char* Seasons[]={"Spring","Summer","Autumn","Winter"};
    Page Live(const Weirfold::World& W)
    {
        return {Seasons[W.Season()], W.Day(), W.Grain, W.MillStock, W.Flour, W.Sold,
            W.Closed!=0, W.Debris!=0, W.Bridge.Opened?3:W.Bridge.Funded?2:W.Bridge.Requested?1:0};
    }
    // Each sale, load or warning must alter the corresponding strokes. A
    // comparison of just the state or its formatted string would miss a stale
    // field. Keep the unaffected quantities and their cut lines absolutely still.
    using Sample=std::array<std::vector<double>,Fields>;
    Sample Drawing(const Page& Book)
    {
        Sample Out;
        Draw(Book,[&](const Mark& M)
        {
            auto& V=Out[int(M.Field)];
            if (M.Field==Part::River)
                assert(Book.Flood ? M.Colour.R>M.Colour.G : M.Colour.G>M.Colour.R);
            V.insert(V.end(),{M.A.X,M.A.Y,M.B.X,M.B.Y,M.C.X,M.C.Y,M.D.X,M.D.Y,
                              M.Depth,M.Colour.R,M.Colour.G,M.Colour.B});
        });
        return Out;
    }

    void Changes()
    {
        const Page Base{"Spring",8,12,16,24,18,false,false,1};
        const auto Ref=Drawing(Base);
        assert(Drawing(Base)==Ref);
        auto Check=[&](Page P, Part Expected)
        {
            const auto Trial=Drawing(P);
            for (int I=int(Part::Name); I<Fields; ++I)
                assert((Trial[I]!=Ref[I])==(I==int(Expected)));
        };
        auto P=Base;
        P.Day=28; Check(P,Part::Date);
        P=Base; P.Season="Autumn"; Check(P,Part::Date);
        P=Base; P.Farm=13; Check(P,Part::FarmCount);
        P=Base; P.Mill=15; Check(P,Part::MillCount);
        P=Base; P.Flour=25; Check(P,Part::FlourCount);
        P=Base; P.Sold=19; Check(P,Part::SoldCount);
        P=Base; P.Flood=true; Check(P,Part::River);
        P=Base; P.Debris=true; Check(P,Part::Wheel);
        P=Base; P.Lamps=2; Check(P,Part::Lamps);
        const auto Funded=Drawing(P);
        P.Lamps=3; Check(P,Part::Lamps);
        assert(Drawing(P)[int(Part::Lamps)]!=Funded[int(Part::Lamps)]);
    }

    void CheckMill()
    {
        for (int Sacks=0;Sacks<=24;++Sacks)
        for (int Flour=0;Flour<=48;++Flour)
        {
            Pieces Bounds;
            DrawMill(Sacks,Flour,[&](const Mark& M)
            {
                assert(M.Depth>5.76 && M.Depth<6.);
                assert(Cross(M.A,M.B,M.C)>0. && Cross(M.A,M.C,M.D)>0.);
                auto& Box=Bounds[int(M.Field)];
                ++Box.Pieces;
                for (auto P:{M.A,M.B,M.C,M.D})
                {
                    assert(std::abs(P.X)<20.7 && std::abs(P.Y)<13.7);
                    Box.Include(P);
                }
            });
            for (Part Key:{Part::Mill,Part::MillCount,Part::Flour,Part::FlourCount,Part::Ornament})
            {
                const auto& Box=Bounds[int(Key)];
                assert(Box.Pieces>=2);
                for (int I=0;I<int(Key);++I)
                    if (Bounds[I].Pieces) assert(Box.Clearance(Bounds[I])>1.);
            }
        }
        std::puts("Mill slate PASS. 1225 stock combinations.");
    }

    void Glyphs()
    {
        for (const char C : std::string("ABCDEFGHIJKLMNOPQRSTUVWXYZabcdefghijklmnopqrstuvwxyz0123456789 /-"))
        {
            const auto L=Alphabet(C);
            assert(L.Width>0 && std::string(L.Path)!=Alphabet('?').Path);
            bool Draw=false;
            for (auto P=L.Path; *P; )
            {
                if (*P=='~' || *P=='/')
                {
                    assert(P[1]==' ');
                    P+=2;
                    Draw=false;
                }
                assert(P[1] && Unit(P[0])>=0 && Unit(P[0])<=L.Width && Unit(P[1])>=0 && Unit(P[1])<=12);
                P+=2;
                if (*P)
                {
                    assert(*P==' ');
                    ++P;
                    if (*P=='~' || *P=='/') assert(Draw);
                }
                else assert(Draw);
                Draw=true;
            }
        }
    }
}

int main()
{
    using namespace ValeLedger::Hand;
    const auto Start=std::chrono::steady_clock::now();
    Glyphs();
    CheckMill();
    Changes();
    Weirfold::World W;
    Capture("Opening",Live(W));
    bool Double=false, FullSeason[4]{};
    for (int D=1;D<=112;++D)
    {
        const auto Sheet=Live(W);
        assert(Sheet.Day==D);
        FullSeason[W.Season()]=true;
        Inspect(Sheet);
        if (D==8 || D==28 || D==74) Capture("Day"+std::to_string(D),Sheet);
        Double|=D>=8 && Sheet.Sold>=10;
        W.Advance(Weirfold::DaySeconds);
    }
    assert(Double);
    for (bool Season:FullSeason) assert(Season);
    // Day 8 with two-digit farm and mill stocks, plus a two-digit total.
    Capture("Day8Full",{"Spring",8,22,17,18,29,true,true,3});
    const int Latest=1+Weirfold::MaxAge/Weirfold::DaySeconds;
    Capture("Late",{"Autumn",Latest,24,24,48,Weirfold::MaxAge,true,true,3});
    for (const auto* Season:Seasons)
    for (int D:{1,8,10,19,28,74,112,99999,Latest})
    for (int I=0;I<16;++I)
    for (int Sold:{0,9,10,17,29,100,7777,99999,444444,1111111,88888888,999999999,Weirfold::MaxAge})
    {
        assert(std::to_string(Sold)==Figure(Sold).Digits);
        Inspect({Season,D,(D+I)%25,24-I%10,(Sold+I)%49,Sold,(I&1)!=0,(I&2)!=0,I/4});
    }
    const double Seconds=std::chrono::duration<double>(std::chrono::steady_clock::now()-Start).count();
    std::printf("PASS %d layouts, 112 live days, 65 glyphs. Peak %d triangles, field clearance %.3f cm, %.3f ms/layout incl. checks.\n",
        Pages,2*MaxMarks,Narrowest,Seconds*1000./Pages);
}
