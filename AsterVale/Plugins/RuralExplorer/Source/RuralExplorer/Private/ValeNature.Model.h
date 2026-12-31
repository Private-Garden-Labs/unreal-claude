#pragma once

// Original voices and one small finch, written as plain formulas. Like the
// life kernel this has no Unreal types, clock or random source, so the same
// code can be rendered to WAV files and pictures without starting the game.
#include <cmath>
#include <cstdint>

namespace Weirfold::Nature
{
    inline constexpr int Rate = 24000;
    inline constexpr double Tau = 6.283185307179586;

    struct Dice
    {
        std::uint32_t State;
        explicit Dice(std::uint32_t Seed) : State(Seed * 747796405u + 2891336453u) {}
        double Unit()
        {
            State ^= State << 13;
            State ^= State >> 17;
            State ^= State << 5;
            return State / 4294967296.;
        }
        double Between(double A, double B) { return A + (B - A) * Unit(); }
    };

    enum class Voice { Tit, Finch, Blackbird, Cricket, Owl, Limit };
    inline constexpr const char* Voices[] = { "tit", "finch", "blackbird", "cricket", "owl" };
    static_assert(sizeof(Voices) / sizeof(*Voices) == int(Voice::Limit));
    inline constexpr int Takes[] = { 2, 2, 3, 2, 1 };

    // Room for the longest take of each voice, in seconds.
    inline constexpr double Longest[] = { 1.62, 2.34, 2.5, 2.6, 4.7 };
    inline constexpr int Samples(Voice Kind) { return int(Longest[int(Kind)] * Rate); }

    // One whistled note. Pitch moves on a logarithmic curve and the phase is
    // accumulated, so neither a glide nor a tremble can step the waveform.
    struct Note
    {
        double At, Long, From, To;
        double Gain = 1.;
        double Bend = 1.;                  // above 1 holds the first pitch longer
        double Depth = 0., Speed = 0.;     // vibrato in Hz
        double Second = .06;               // octave
        double Breath = .02;
        double Attack = .22, Release = .45; // fractions of the note
    };

    inline double Edge(double T) { return T <= 0. ? 0. : T >= 1. ? 1. : .5 - .5 * std::cos(Tau * .5 * T); }

    inline void Whistle(float* Out, int Count, const Note& N, Dice& Noise)
    {
        const int First = int(N.At * Rate), Span = int(N.Long * Rate);
        double Phase = 0., Air = 0.;
        for (int I = 0; I < Span; ++I)
        {
            const double S = double(I) / Span, T = double(I) / Rate;
            const double Raw = Noise.Between(-1., 1.);
            Air += .34 * (Raw - Air);
            const double Pitch = N.From * std::pow(N.To / N.From, std::pow(S, N.Bend)) +
                N.Depth * std::sin(Tau * N.Speed * T) * Edge(S * 3.);
            Phase += Tau * (Pitch * (1. + .0022 * Air)) / Rate;
            const double Level = Edge(S / N.Attack) * Edge((1. - S) / N.Release) * N.Gain;
            if (First + I >= Count) break;
            Out[First + I] += float(Level * (std::sin(Phase) + N.Second * std::sin(2. * Phase + .4) +
                .25 * N.Second * std::sin(3. * Phase) + N.Breath * (Raw - Air)));
        }
    }

    // A high note and a lower answer, over and over, like a gate.
    inline void Tit(float* Out, int Count, int Take, Dice& R)
    {
        const double High = Take ? 5480. : 4960., Low = Take ? 4120. : 3610.;
        double At = .012;
        for (int I = 0; I < (Take ? 5 : 4); ++I)
        {
            const double Lift = I == 0 ? .72 : 1., Tune = R.Between(.993, 1.007);
            if (Take)
            {
                Whistle(Out, Count, { At, .072, Low * 1.03 * Tune, Low * Tune, .78 * Lift, 1., 0., 0., .05, .03 }, R);
                Whistle(Out, Count, { At + .098, .118, High * Tune, High * .965 * Tune, Lift, 1.4, 0., 0., .04, .03 }, R);
                At += .276 + R.Between(-.004, .006);
            }
            else
            {
                Whistle(Out, Count, { At, .102, High * 1.02 * Tune, High * Tune, .86 * Lift, 1., 0., 0., .04, .03 }, R);
                Whistle(Out, Count, { At + .137, .158, Low * 1.04 * Tune, Low * Tune, Lift, .7, 0., 0., .07, .03 }, R);
                At += .372 + R.Between(-.006, .007);
            }
        }
    }

    // Three runs of falling chips and a flourish. The runs speed up as they drop.
    inline void Finch(float* Out, int Count, int Take, Dice& R)
    {
        const double Key = Take ? 1.075 : 1.;
        const int Runs[] = { Take ? 5 : 6, 5, Take ? 5 : 4 };
        const double Tops[] = { 5950., 5050., 4150. }, Falls[] = { 3900., 3050., 2350. };
        double At = .012;
        for (int K = 0; K < 3; ++K)
            for (int I = 0; I < Runs[K]; ++I)
            {
                const double Drift = 1. - .018 * I;
                Whistle(Out, Count, { At, .068 - .006 * K, Tops[K] * Key * Drift * R.Between(.99, 1.01), Falls[K] * Key * Drift,
                    (.42 + .2 * K + .035 * I), .72, 0., 0., .09, .05, .12, .55 }, R);
                At += .112 - .013 * K - .0015 * I + R.Between(-.003, .003);
            }
        At += .018;
        Whistle(Out, Count, { At, .118, 3300. * Key, 2250. * Key, .95, .8, 90., 31., .1, .04 }, R);
        Whistle(Out, Count, { At + .124, .092, 2500. * Key, 4850. * Key, 1., 1.2, 0., 0., .06, .04 }, R);
        Whistle(Out, Count, { At + .222, .185, 4600. * Key, 2650. * Key, .92, .62, 120., 27., .08, .04, .1, .6 }, R);
    }

    // Unhurried, low and round. Each take is a different line of the same song.
    inline void Blackbird(float* Out, int Count, int Take, Dice& R)
    {
        struct Step { double Rest, Long, From, To, Gain, Bend; };
        static constexpr Step Lines[3][6] = {
            { { 0., .31, 1890., 2010., .8, 1. }, { .035, .19, 2390., 2330., .92, 1. }, { .02, .42, 2060., 1690., 1., 1.8 },
              { .07, .16, 2210., 2520., .84, 1. }, { .015, .36, 2480., 2090., .95, 1.5 }, { 0., 0., 0., 0., 0., 0. } },
            { { 0., .22, 2170., 2230., .86, 1. }, { .02, .22, 1830., 1790., .9, 1. }, { .03, .17, 2290., 2590., .85, 1. },
              { .01, .47, 2610., 1920., 1., 2.1 }, { .06, .21, 1990., 1870., .8, 1. }, { 0., 0., 0., 0., 0., 0. } },
            { { 0., .38, 1720., 1760., .85, 1. }, { .03, .15, 2080., 2310., .84, 1. }, { .01, .15, 2310., 2080., .84, 1. },
              { .02, .15, 2090., 2350., .88, 1. }, { .03, .45, 2350., 1810., 1., 1.7 }, { 0., 0., 0., 0., 0., 0. } }
        };
        const double Key = R.Between(.985, 1.015);
        double At = .015;
        for (const Step& S : Lines[Take])
        {
            if (S.Long <= 0.) break;
            At += S.Rest;
            Whistle(Out, Count, { At, S.Long, S.From * Key, S.To * Key, S.Gain, S.Bend, 26., 6.3 + Take * .4, .13, .035, .16, .3 }, R);
            At += S.Long;
        }
        // The phrase breaks up into a quiet, thin scatter at the end.
        At += .03;
        for (int I = 0; I < 5; ++I)
        {
            const double F = R.Between(4300., 6200.);
            Whistle(Out, Count, { At, R.Between(.034, .062), F, F * R.Between(.78, 1.24), .17 - .017 * I, 1., 160., 58., .05, .1 }, R);
            At += R.Between(.055, .082);
        }
    }

    // Short groups of wing strokes. Several of these at different pitches,
    // started apart, knit into a bed without a loop point.
    inline void Cricket(float* Out, int Count, int Take, Dice& R)
    {
        const double Carrier = Take ? 4320. : 4710.;
        const int Strokes = Take ? 4 : 3;
        double At = .02;
        for (int Chirp = 0; At < Longest[int(Voice::Cricket)] - .2; ++Chirp)
        {
            const double Swell = .62 + .38 * std::sin(1.1 + Chirp * .93 + Take);
            for (int I = 0; I < Strokes; ++I)
                Whistle(Out, Count, { At + I * .0304, .0205, Carrier * R.Between(.996, 1.004), Carrier * .985,
                    Swell * (.66 + .15 * I), 1., 0., 0., .1, .06, .3, .6 }, R);
            At += (Take ? .46 : .365) + R.Between(-.018, .03);
        }
    }

    // A long hoot, a wait, one short breath and a quavering answer to itself.
    inline void Owl(float* Out, int Count, int, Dice& R)
    {
        Whistle(Out, Count, { .02, .78, 742., 812., .82, .6, 5., 5.2, .11, .05, .2, .42 }, R);
        Whistle(Out, Count, { 2.5, .115, 770., 800., .4, 1., 0., 0., .1, .07, .3, .5 }, R);
        const int First = int(2.86 * Rate), Span = int(1.72 * Rate);
        double Phase = 0., Air = 0.;
        for (int I = 0; I < Span && First + I < Count; ++I)
        {
            const double S = double(I) / Span, T = double(I) / Rate;
            const double Raw = R.Between(-1., 1.);
            Air += .12 * (Raw - Air);
            // The quaver is strongest at the start and settles into one held note.
            const double Shake = .5 - .5 * std::cos(Tau * 9.4 * T);
            const double Quaver = 1. - .82 * (1. - Edge(S * 2.1 - .25)) * Shake;
            const double Pitch = 792. + 36. * Edge(S * 2.4) - 58. * Edge(S * 2. - 1.) + 9. * Shake * (1. - S);
            Phase += Tau * Pitch * (1. + .004 * Air) / Rate;
            const double Level = Edge(S / .07) * Edge((1. - S) / .34) * Quaver;
            Out[First + I] += float(Level * (std::sin(Phase) + .12 * std::sin(2. * Phase + .3) + .03 * std::sin(3. * Phase) + .22 * Air));
        }
    }

    // Fills Work with the take, evens out its level and writes 16-bit mono.
    // Both arrays hold Samples(Kind). Returns the used length in samples.
    inline int Sing(Voice Kind, int Take, float* Work, std::int16_t* Out)
    {
        const int Count = Samples(Kind);
        for (int I = 0; I < Count; ++I) Work[I] = 0.f;
        Dice R(4091u + 677u * unsigned(Kind) + 59u * unsigned(Take));
        switch (Kind)
        {
            case Voice::Tit: Tit(Work, Count, Take, R); break;
            case Voice::Finch: Finch(Work, Count, Take, R); break;
            case Voice::Blackbird: Blackbird(Work, Count, Take, R); break;
            case Voice::Cricket: Cricket(Work, Count, Take, R); break;
            default: Owl(Work, Count, Take, R); break;
        }
        float Peak = 1e-6f;
        int Used = 0;
        for (int I = 0; I < Count; ++I)
        {
            const float Size = std::fabs(Work[I]);
            if (Size > Peak) Peak = Size;
            if (Size > 1e-5f) Used = I + 1;
        }
        // Every voice peaks at the same level. The caller sets loudness.
        const float Scale = .5f * 32767.f / Peak;
        for (int I = 0; I < Used; ++I)
        {
            const int Left = Used - 1 - I;
            Out[I] = std::int16_t(Work[I] * Scale * (Left < 96 ? Left / 96.f : 1.f));
        }
        return Used;
    }

    // ---- One finch, in centimetres. The feet stand on the origin, the bill
    // points along +X and +Y is the bird's right. About 15 cm from end to end.
    struct Point
    {
        double X, Y, Z;
        Point operator+(const Point& B) const { return { X + B.X, Y + B.Y, Z + B.Z }; }
        Point operator-(const Point& B) const { return { X - B.X, Y - B.Y, Z - B.Z }; }
        Point operator*(double S) const { return { X * S, Y * S, Z * S }; }
    };
    inline Point Cross(const Point& A, const Point& B)
    {
        return { A.Y * B.Z - A.Z * B.Y, A.Z * B.X - A.X * B.Z, A.X * B.Y - A.Y * B.X };
    }
    inline Point Unit(const Point& A)
    {
        const double L = std::sqrt(A.X * A.X + A.Y * A.Y + A.Z * A.Z);
        return L > 1e-9 ? A * (1. / L) : Point{ 0., 0., 1. };
    }

    // Shoulder on the bird's right. Mirror Y for the left.
    inline constexpr Point Shoulder{ 1.35, 1.45, 7.2 };
    inline constexpr double WingSpan = 10.8;

    struct Corner { Point At, Normal, Colour; };

    // Draw receives three corners at a time, seen from outside in clockwise
    // order in Unreal's left-handed axes.
    template <class Draw>
    struct Modeller
    {
        Draw& Emit;

        // Oriented from a point behind the surface, so mirrored parts and
        // rings that close to a tip need no care.
        void Triangle(const Corner& A, const Corner& B, const Corner& C, const Point& Behind)
        {
            const Point Face = Cross(B.At - A.At, C.At - A.At), Out = A.At + B.At + C.At - Behind * 3.;
            // Unreal treats clockwise triangles as the front of a surface.
            if (Face.X * Out.X + Face.Y * Out.Y + Face.Z * Out.Z > 0.) Emit(A, C, B);
            else Emit(A, B, C);
        }
        void Quad(const Corner& A, const Corner& B, const Corner& C, const Corner& D, const Point& Behind)
        {
            Triangle(A, B, C, Behind);
            Triangle(A, C, D, Behind);
        }

        // Elliptical rings along a spine in the bird's plane of symmetry,
        // or beside it when Y is set.
        struct Ring { Point At; double Wide, High; };
        template <class Paint>
        void Loft(const Ring* Rings, int Count, int Sides, Paint&& Tone)
        {
            auto Place = [&](int I, int J) -> Corner
            {
                const Ring& R = Rings[I];
                const Point Along = Unit(Rings[I + 1 < Count ? I + 1 : I].At - Rings[I > 0 ? I - 1 : 0].At);
                const Point Side{ 0., 1., 0. };
                const Point Up = Unit(Cross(Along, Side));
                const double T = Tau * J / Sides, C = std::cos(T), S = std::sin(T);
                // Upright spines, such as a leg, turn about the forward axis.
                const double Flip = (std::fabs(Up.Z) > .3 ? Up.Z : Up.X) < 0. ? -1. : 1.;
                const Point Rim = Side * (C * R.Wide) + Up * (S * Flip * R.High);
                const Point Out = Unit(Side * (C / (R.Wide + .02)) + Up * (S * Flip / (R.High + .02)));
                // Tilt the normal toward the end that closes.
                const double Taper = (Rings[I > 0 ? I - 1 : 0].Wide - Rings[I + 1 < Count ? I + 1 : I].Wide);
                const Point Reach = Rings[I + 1 < Count ? I + 1 : I].At - Rings[I > 0 ? I - 1 : 0].At;
                const double Run = std::sqrt(Reach.X * Reach.X + Reach.Y * Reach.Y + Reach.Z * Reach.Z) + .01;
                return { R.At + Rim, Unit(Out + Along * (Taper / Run)), Tone(I, S, C) };
            };
            for (int I = 0; I + 1 < Count; ++I)
                for (int J = 0; J < Sides; ++J)
                    Quad(Place(I, J), Place(I, J + 1), Place(I + 1, J + 1), Place(I + 1, J), (Rings[I].At + Rings[I + 1].At) * .5);
        }

        // A thin leaf that can be seen from both sides.
        void Leaf(const Point& A, const Point& B, const Point& C, const Point& D, const Point& Tone, const Point& Under)
        {
            Point N = Unit(Cross(B - A, C - A) + Cross(C - A, D - A));
            if (N.Z < 0.) N = N * -1.;
            const Point Down = N * -1., Middle = (A + B + C + D) * .25;
            Quad({ A, N, Tone }, { B, N, Tone }, { C, N, Tone }, { D, N, Tone }, Middle + Down * 9.);
            Quad({ A, Down, Under }, { B, Down, Under }, { C, Down, Under }, { D, Down, Under }, Middle + N * 9.);
        }
    };

    struct Plumage { Point Crown, Back, Breast, Belly, Wing, Edge, Tail, Bill; };
    // Linear colour. Plaster in the shared finish darkens these by a quarter.
    inline Plumage Feathers(bool bCock)
    {
        if (bCock)
            return { { .115, .165, .225 }, { .205, .105, .06 }, { .50, .20, .125 }, { .66, .50, .41 },
                     { .045, .036, .032 }, { .86, .83, .74 }, { .04, .04, .045 }, { .19, .20, .23 } };
        return { { .175, .145, .095 }, { .185, .145, .09 }, { .40, .33, .235 }, { .62, .56, .45 },
                 { .06, .05, .04 }, { .76, .72, .60 }, { .055, .05, .045 }, { .30, .235, .18 } };
    }

    // The body in one of its two shapes. Perched has closed wings and legs.
    template <class Draw>
    void Body(bool bCock, bool bFlying, Draw&& Emit)
    {
        Modeller<Draw> M{ Emit };
        const Plumage C = Feathers(bCock);
        using Ring = typename Modeller<Draw>::Ring;
        auto Mix = [](const Point& A, const Point& B, double T) { return A + (B - A) * (T < 0. ? 0. : T > 1. ? 1. : T); };

        static constexpr Ring Trunk[] = {
            { { -4.9, 0., 3.75 }, .42, .3 }, { { -3.7, 0., 4.1 }, 1.02, .88 }, { { -2.3, 0., 4.72 }, 1.6, 1.5 },
            { { -.7, 0., 5.5 }, 2., 1.98 }, { { .75, 0., 6.4 }, 2.08, 2.1 }, { { 1.75, 0., 7.45 }, 1.8, 1.82 },
            { { 2.4, 0., 8.4 }, 1.34, 1.34 }, { { 2.85, 0., 9.15 }, .7, .7 }
        };
        M.Loft(Trunk, 8, 12, [&](int I, double Up, double)
        {
            const Point Under = I < 3 ? Mix(C.Edge, C.Belly, I / 2.) : Mix(C.Belly, C.Breast, (I - 2) / 2.);
            const Point Over = I > 6 ? C.Crown : I < 2 ? Mix(C.Back, { .16, .17, .07 }, .7) : C.Back;
            return Mix(Under, Over, .5 + (Up - .12) * 2.1);
        });

        // In flight the trunk levels out and the head has to come up with it.
        const Point Neck{ 2.3, 0., 8.4 };
        const double Nod = bFlying ? .3 : 0.;
        auto Turn = [&](const Point& P) -> Point
        {
            const Point D = P - Neck;
            return Neck + Point{ D.X * std::cos(Nod) - D.Z * std::sin(Nod), D.Y, D.X * std::sin(Nod) + D.Z * std::cos(Nod) };
        };
        Ring Head[] = {
            { { 1.72, 0., 9.35 }, .12, .12 }, { { 1.95, 0., 9.36 }, .8, .82 }, { { 2.55, 0., 9.4 }, 1.27, 1.27 },
            { { 3.25, 0., 9.42 }, 1.36, 1.34 }, { { 3.95, 0., 9.36 }, 1.1, 1.06 }, { { 4.5, 0., 9.24 }, .62, .6 },
            { { 4.72, 0., 9.2 }, .3, .3 }
        };
        for (Ring& R : Head) R.At = Turn(R.At);
        M.Loft(Head, 7, 12, [&](int I, double Up, double)
        {
            const Point Cheek = bCock ? C.Breast : Mix(C.Breast, C.Back, .35);
            const Point Face = I >= 5 && bCock ? C.Wing : Cheek;
            return Mix(Face, C.Crown, .5 + (Up - (I < 2 ? -.5 : .3)) * 3.2);
        });
        Ring Bill[] = { { { 4.42, 0., 9.17 }, .5, .47 }, { { 5.05, 0., 9.05 }, .3, .28 }, { { 5.75, 0., 8.9 }, .03, .03 } };
        for (Ring& R : Bill) R.At = Turn(R.At);
        M.Loft(Bill, 3, 8, [&](int, double, double) { return C.Bill; });
        for (int Side = -1; Side <= 1; Side += 2)
        {
            // A dark bead and one catch of light make the face read at once.
            Ring Eye[] = { { { 3.4, Side * 1.2, 9.72 }, .03, .03 }, { { 3.53, Side * 1.2, 9.71 }, .17, .24 },
                           { { 3.76, Side * 1.14, 9.69 }, .2, .28 }, { { 3.99, Side * 1.06, 9.66 }, .16, .22 },
                           { { 4.1, Side * 1.02, 9.65 }, .03, .03 } };
            for (Ring& R : Eye) R.At = Turn(R.At);
            M.Loft(Eye, 5, 8, [&](int I, double Up, double)
            { return I == 3 && Up > .6 ? Point{ .7, .7, .7 } : Point{ .006, .005, .005 }; });
        }

        // Two vanes with a notch. A bird in the air spreads them.
        const double Fan = bFlying ? 1.75 : 1.;
        for (int Side = -1; Side <= 1; Side += 2)
        {
            const Point A{ -4.2, 0., 4.05 }, B{ -4.3, Side * .5, 3.95 };
            const Point D{ -9.0, Side * .12, 2.18 }, E{ -9.75, Side * .72 * Fan, 1.92 }, F{ -9.3, Side * 1.02 * Fan, 2.02 };
            M.Leaf(A, B, F, D, C.Tail, C.Tail * 1.6);
            M.Leaf(D, F, E, E, C.Tail, C.Tail * 1.6);
            // White outer feathers show as it leaves.
            const Point G{ -5.6, Side * .8 * Fan, 3.42 }, H{ -9.2, Side * 1.32 * Fan, 2.02 };
            M.Leaf(B + Point{ 0., 0., -.04 }, G, H, F + Point{ 0., 0., -.04 }, C.Edge, C.Edge);
        }
        if (bFlying) return;

        for (int Side = -1; Side <= 1; Side += 2)
        {
            // The closed wing lies along the flank from the shoulder to the rump.
            const Ring Fold[] = {
                { { 2.05, Side * 1.5, 7.35 }, .12, .14 }, { { 1.55, Side * 1.72, 7.12 }, .4, .92 }, { { .6, Side * 1.86, 6.66 }, .48, 1.24 },
                { { -.35, Side * 1.84, 6.18 }, .47, 1.2 }, { { -.75, Side * 1.8, 5.98 }, .46, 1.15 }, { { -1.75, Side * 1.6, 5.5 }, .42, .98 },
                { { -2.1, Side * 1.52, 5.32 }, .4, .9 }, { { -3.9, Side * 1.02, 4.52 }, .28, .52 }, { { -6.3, Side * .42, 3.5 }, .1, .12 }
            };
            M.Loft(Fold, 9, 8, [&](int I, double Up, double)
            {
                if (I == 3) return C.Edge;
                if (I == 2) return Mix(C.Edge, C.Crown, .22);
                if (I == 5) return Mix(C.Edge, C.Wing, .35);
                return I < 2 ? Mix(C.Wing, C.Crown, .6) : Mix(C.Wing, C.Back, Up > .3 ? .55 : .1);
            });
            const Point Horn{ .22, .13, .1 };
            const Ring Leg[] = { { { .1, Side * .72, 4.1 }, .3, .3 }, { { -.22, Side * .76, 2.5 }, .13, .13 }, { { .18, Side * .8, .12 }, .1, .1 } };
            M.Loft(Leg, 3, 5, [&](int I, double, double) { return I ? Horn : C.Belly; });
            for (int Toe = -1; Toe <= 2; ++Toe)
            {
                const double Angle = Toe == 2 ? 3.14 : Toe * .48;
                const Point Tip{ .18 + 1.0 * std::cos(Angle), Side * .8 + 1.0 * std::sin(Angle), .05 };
                const Point Across{ -.07 * std::sin(Angle), .07 * std::cos(Angle), 0. };
                const Point Root{ .18, Side * .8, .13 };
                M.Leaf(Root - Across, Root + Across, Tip + Across, Tip - Across, Horn, Horn);
            }
        }
    }

    // One open wing from the shoulder outward. Side is +1 for the right.
    template <class Draw>
    void Wing(bool bCock, int Side, Draw&& Emit)
    {
        Modeller<Draw> M{ Emit };
        const Plumage C = Feathers(bCock);
        struct Rib { double Out, Front, Back, Rise; };
        static constexpr Rib Ribs[] = {
            { 0., 1.15, -3.0, 0. }, { 2.1, 1.7, -3.5, .32 }, { 4.6, 1.75, -3.35, .46 },
            { 7.2, .75, -3.3, .4 }, { 9.3, -.75, -3.25, .2 }, { WingSpan, -2.35, -3.0, -.02 }
        };
        // Chordwise bands: covert, pale bar, second covert, thin bar, flight feathers.
        static constexpr double Bands[] = { 0., .27, .39, .5, .55, 1. };
        auto At = [&](int I, double T) -> Point
        {
            const Rib& R = Ribs[I];
            return { R.Front + (R.Back - R.Front) * T, Side * R.Out, R.Rise + .34 * std::sin(3.1416 * T) * (1. - R.Out / 14.) };
        };
        for (int I = 0; I < 5; ++I)
            for (int K = 0; K < 5; ++K)
            {
                const bool bBar = (K == 1 || K == 3) && I < 4;
                const Point Tone = bBar ? C.Edge : K == 0 ? C.Wing + (C.Crown - C.Wing) * .5 : C.Wing;
                const Point Under = K == 4 ? Point{ .16, .15, .145 } : Point{ .42, .40, .37 };
                M.Leaf(At(I, Bands[K]), At(I + 1, Bands[K]), At(I + 1, Bands[K + 1]), At(I, Bands[K + 1]), Tone, Under);
            }
    }
}
