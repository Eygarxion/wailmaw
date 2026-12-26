// The slow parts of the sounds: a throat, a bowed string, things that ring.
#include <math.h>
#include <stdint.h>
#include <stdlib.h>
#include <string.h>

#define C 35000.0  // speed of sound in a warm mouth, cm/s
#define MAXN 128
#define NOSE 30

static uint64_t state = 1;

static double uni(void) {
    state ^= state << 13;
    state ^= state >> 7;
    state ^= state << 17;
    return (state >> 11) * (1.0 / 9007199254740992.0);
}

static double gauss(void) {
    double s = 0;
    for (int i = 0; i < 6; i++) s += uni();
    return (s - 3) * 1.41421356;
}

static void seed(uint64_t s) {
    state = s * 0x9E3779B97F4A7C15ull + 0x1234567ull;
    for (int i = 0; i < 20; i++) uni();
}

// ---- vocal folds: the pulse shape of Fant and Liljencrants. rd .4 is pressed and sharp, 2.7 is breathy

typedef struct {
    double te, alpha, e0, omega, eps, shift, delta;
} Pulse;

static void shape(Pulse *p, double rd) {
    if (rd < 0.4) rd = 0.4;
    if (rd > 2.7) rd = 2.7;
    double ra = -0.01 + 0.048 * rd;
    double rk = 0.224 + 0.118 * rd;
    double rg = (rk / 4) * (0.5 + 1.2 * rk) / (0.11 * rd - ra * (0.5 + 1.2 * rk));
    double tp = 1 / (2 * rg);
    double te = tp * (1 + rk);
    if (te > 0.97) te = 0.97;
    p->te = te;
    p->eps = 1 / ra;
    p->shift = exp(-p->eps * (1 - te));
    p->delta = 1 - p->shift;
    double back = ((p->shift - 1) / p->eps + (1 - te) * p->shift) / p->delta;
    double up = (te - tp) / 2 - back;
    p->omega = M_PI / tp;
    double s = sin(p->omega * te);
    double y = -M_PI * s * up / (tp * 2);
    if (y < 1e-6) y = 1e-6;
    p->alpha = log(y) / (tp / 2 - te);
    p->e0 = -1 / (s * exp(p->alpha * te));
}

static double pulse(const Pulse *p, double u) {
    if (u > p->te) return (-exp(-p->eps * (u - p->te)) + p->shift) / p->delta;
    return p->e0 * exp(p->alpha * u) * sin(p->omega * u);
}

// ---- a throat

enum { F0, FORCE, TENSE, WILD, AIR, WET, FLAP, FLAPRATE, VELUM, LENGTH, HISS, BRIGHT, VOICE, CONTROLS };

// area: frames x sections in cm2, ctl: frames x CONTROLS. out: lips and nose, folds: what the chest gets
void throat(long n, double sr, long frames, double framerate, long N, const double *area, const double *ctl,
            long velumAt, long sd, double *out, double *folds) {
    seed(sd);
    double R[MAXN] = {0}, L[MAXN] = {0}, a[MAXN], k[MAXN + 1] = {0}, jr[MAXN + 1], jl[MAXN + 1];
    double nR[NOSE] = {0}, nL[NOSE] = {0}, nk[NOSE + 1] = {0}, njr[NOSE + 1], njl[NOSE + 1], na[NOSE];
    for (int i = 0; i < NOSE; i++) {
        double u = (double)i / NOSE;
        double d = u < 0.45 ? 0.5 + 2.2 * u : 1.49 * (1 - 0.8 * (u - 0.45) / 0.55);
        na[i] = d * d;
    }
    for (int i = 1; i < NOSE; i++) nk[i] = (na[i - 1] - na[i]) / (na[i - 1] + na[i]);
    double kl = 0, kr = 0, kn = 0;
    double phase = 0.999, amp = 1, per = 1, x = 0.4, t = 0, flow = 0;
    double flap = 0, flapDepth = 1, flapSkew = 1, lipLp = 0, noseLp = 0, snot = 0, air1 = 0, air2 = 0, hiss1 = 0;
    double dull1 = 0, dull2 = 0;
    double drip = 0, dripPhase = 0, dripStep = 0, dripDecay = 0;
    int dripAt = 0, tight = N / 2, step = 0;
    double q[CONTROLS], y[4] = {0}, g[4] = {0}, tn = 0, dt = 1 / sr;
    Pulse p;
    shape(&p, 1);
    int o = 0;
    while (o < n) {
        double fr = t * framerate;
        int f = (int)fr;
        if (f > frames - 2) f = frames - 2;
        double u = fr - f;
        if (u > 1) u = 1;
        for (int i = 0; i < CONTROLS; i++) {
            q[i] = ctl[f * CONTROLS + i] * (1 - u) + ctl[(f + 1) * CONTROLS + i] * u;
        }
        dt = q[LENGTH] / (N * C);

        // one turn of the folds after the other. x is the memory between them: from regular to every
        // second one different to complete chaos, the way real folds do it when they are pushed too hard
        phase += q[F0] * dt / per;
        if (phase >= 1) {
            phase -= floor(phase);
            double r = 2.75 + 1.24 * q[WILD];
            x = r * x * (1 - x) + 0.012 * gauss() * (0.4 + q[WILD]);
            if (x < 0.02 || x > 0.985) x = 0.3 + 0.3 * uni();
            double off = x - 0.62;
            amp = exp(3.2 * q[WILD] * off) * (1 + 0.05 * gauss());
            per = 1 - 0.42 * q[WILD] * off + 0.006 * gauss();
            if (per < 0.4) per = 0.4;
            shape(&p, 2.6 - 2.15 * q[TENSE] + 0.5 * q[WILD] * (0.5 - uni()));
        }
        // the flesh above the folds flutters
        flap += q[FLAPRATE] * dt * flapSkew;
        if (flap >= 1) {
            flap -= floor(flap);
            flapDepth = 0.55 + 0.45 * uni();
            flapSkew = 1 + 0.16 * gauss();
            if (flapSkew < 0.4) flapSkew = 0.4;
        }
        double shut = q[FLAP] * flapDepth * pow(0.5 - 0.5 * cos(2 * M_PI * flap), 1.6);

        double open = phase < p.te ? sin(M_PI * phase / p.te) : 0;
        double src = pulse(&p, phase) * amp * q[FORCE] * q[VOICE] * (1 - 0.94 * shut);
        flow += (open * amp * q[FORCE] - flow) * 0.08;

        // air that hisses through the gap
        double w = gauss();
        air1 += (w - air1) * (1 - exp(-2 * M_PI * 9000 * dt));
        air2 += (air1 - air2) * (1 - exp(-2 * M_PI * 260 * dt));
        double breath = (air1 - air2) * q[AIR] * q[FORCE] * 0.22 * (0.25 + 0.75 * open) * (1 - 0.7 * shut);

        if (step++ % 4 == 0) {
            double least = 1e9;
            for (int i = 0; i < N; i++) {
                double v = area[f * N + i] * (1 - u) + area[(f + 1) * N + i] * u;
                if (i > 1 && i < N * 0.24) {
                    double m = 1 - fabs(i - N * 0.12) / (N * 0.12);
                    v *= 1 - 0.985 * shut * m;
                }
                a[i] = v < 1e-4 ? 1e-4 : v;
                if (i > N * 0.3 && i < N - 1 && a[i] < least) {
                    least = a[i];
                    tight = i;
                }
            }
            for (int i = 1; i < N; i++) k[i] = (a[i - 1] - a[i]) / (a[i - 1] + a[i]);
            na[0] = 1e-4 + q[VELUM] * q[VELUM];
            nk[1] = (na[0] - na[1]) / (na[0] + na[1]);
            double sum = a[velumAt - 1] + a[velumAt] + na[0];
            kl = (2 * a[velumAt - 1] - sum) / sum;
            kr = (2 * a[velumAt] - sum) / sum;
            kn = (2 * na[0] - sum) / sum;
        }

        // spit: tiny things that burst in the stream of air
        if (uni() < q[WET] * 420 * dt * (0.3 + open) * q[FORCE]) {
            dripAt = (int)(N * (0.08 + 0.7 * uni()));
            drip = pow(uni(), 5) * 0.55 * (0.25 + q[FORCE]);
            dripStep = 2 * M_PI * (700 + 4200 * uni()) * dt;
            dripDecay = exp(-dt / (0.00015 + 0.0009 * uni() * uni()));
            dripPhase = 2 * M_PI * uni();
        }

        // the waves in the tube move on by one section
        double rg = 0.86 - 0.36 * open * (0.3 + 0.7 * fmin(q[AIR], 1));
        // big soft folds do not close with a click
        double soft = 1 - exp(-2 * M_PI * q[BRIGHT] * dt);
        dull1 += (src + breath - dull1) * soft;
        dull2 += (dull1 - dull2) * soft;
        jr[0] = L[0] * rg + dull2;
        for (int i = 1; i < N; i++) {
            double d = k[i] * (R[i - 1] + L[i]);
            jr[i] = R[i - 1] - d;
            jl[i] = L[i] + d;
        }
        int v = velumAt;
        jl[v] = kl * R[v - 1] + (1 + kl) * (nL[0] + L[v]);
        jr[v] = kr * L[v] + (1 + kr) * (R[v - 1] + nL[0]);
        njr[0] = kn * nL[0] + (1 + kn) * (L[v] + R[v - 1]);

        double wide = sqrt(a[N - 1] / M_PI) + 0.25;
        double b = 1 - exp(-dt * C / (0.62 * wide) * 0.8);
        lipLp += (R[N - 1] - lipLp) * b;
        jl[N] = -0.97 * lipLp;
        double lips = (R[N - 1] - 0.97 * lipLp) * sqrt(a[N - 1]);

        for (int i = 1; i < NOSE; i++) {
            double d = nk[i] * (nR[i - 1] + nL[i]);
            njr[i] = nR[i - 1] - d;
            njl[i] = nL[i] + d;
        }
        noseLp += (nR[NOSE - 1] - noseLp) * (1 - exp(-2 * M_PI * 5200 * dt));
        njl[NOSE] = -0.95 * noseLp;
        snot += (nR[NOSE - 1] - 0.95 * noseLp - snot) * (1 - exp(-2 * M_PI * 1500 * dt));
        double nostrils = snot * 0.8;

        double lossy = 0.9988 - 0.0006 * q[LENGTH] / 17;
        for (int i = 0; i < N; i++) {
            R[i] = jr[i] * lossy;
            L[i] = jl[i + 1] * lossy;
        }
        for (int i = 0; i < NOSE; i++) {
            nR[i] = njr[i] * 0.988;
            nL[i] = njl[i + 1] * 0.988;
        }
        if (drip > 1e-4) {
            double s = drip * sin(dripPhase);
            R[dripAt] += s;
            L[dripAt] += s;
            dripPhase += dripStep * (1 + 0.4 * (1 - drip));
            drip *= dripDecay;
        }
        // a narrow place in the mouth makes its own noise
        double jet = q[HISS] * (0.3 * q[FORCE] + flow) / (0.12 + a[tight]);
        double h = gauss();
        hiss1 += (h - hiss1) * (1 - exp(-2 * M_PI * 11000 * dt));
        R[tight + 1] += hiss1 * jet * 0.06;

        // the length of a step follows the length of the throat, the output does not
        memmove(y, y + 1, 3 * sizeof(double));
        memmove(g, g + 1, 3 * sizeof(double));
        y[3] = lips + nostrils;
        g[3] = flow;
        double before = tn;
        tn = t;
        while (o < n && o / sr <= tn) {
            double m = tn > before ? (o / sr - before) / (tn - before) : 0;
            if (m < 0) m = 0;
            double c0 = y[1], c1 = 0.5 * (y[2] - y[0]);
            double c2 = y[0] - 2.5 * y[1] + 2 * y[2] - 0.5 * y[3], c3 = 0.5 * (y[3] - y[0]) + 1.5 * (y[1] - y[2]);
            out[o] = c0 + m * (c1 + m * (c2 + m * c3));
            folds[o] = g[1] + m * (g[2] - g[1]);
            o++;
        }
        t += dt;
    }
}

// ---- a bowed string. force: how hard the hair is pressed on it, too hard is what makes it ugly

#define LINE 16384

static double line(const double *d, int w, double back) {
    int i = (int)back;
    double u = back - i;
    const int m = LINE - 1;
    double a = d[(w - i + 1) & m], b = d[(w - i) & m], c = d[(w - i - 1) & m], e = d[(w - i - 2) & m];
    return b + 0.5 * u * (c - a + u * (2 * a - 5 * b + 4 * c - e + u * (3 * (b - c) + e - a)));
}

void bow(long n, double sr, const double *f0, const double *speed, const double *force, const double *place,
         double damp, long sd, double *out) {
    seed(sd);
    double *up = calloc(LINE, sizeof(double)), *down = calloc(LINE, sizeof(double));
    double lpb = 0, lpn = 0, grit = 0;
    int w = 0;
    for (int i = 0; i < n; i++) {
        double len = sr / f0[i] - 1.6;
        double br = len * place[i], nut = len - br;
        lpb += (line(down, w, br) - lpb) * damp;
        lpn += (line(up, w, nut) - lpn) * 0.92;
        double fromBridge = -0.965 * lpb, fromNut = -0.995 * lpn;
        double v = fromBridge + fromNut;
        grit += (gauss() - grit) * 0.35;
        double d = speed[i] * (1 + 0.11 * grit) - v;
        double s = fabs(d * (5 - 4 * force[i])) + 0.75;
        double stick = 1 / (s * s * s * s);
        if (stick > 0.985) stick = 0.985;
        double push = d * stick;
        w = (w + 1) & (LINE - 1);
        up[w] = fromBridge + push;
        down[w] = fromNut + push;
        out[i] = lpb;
    }
    free(up);
    free(down);
}

// ---- things that ring: in goes into every mode, out is the sum

void modes(long n, double sr, const double *in, long count, const double *f, const double *decay, const double *gain,
           double *out) {
    for (int m = 0; m < count; m++) {
        double r = exp(-1 / (decay[m] * sr)), w = 2 * M_PI * f[m] / sr;
        double a1 = 2 * r * cos(w), a2 = -r * r, g = gain[m] * sin(w) * (1 - r) * 8;
        double y1 = 0, y2 = 0;
        for (int i = 0; i < n; i++) {
            double y = g * in[i] + a1 * y1 + a2 * y2;
            y2 = y1;
            y1 = y;
            out[i] += y;
        }
    }
}

// ---- limiter: g follows at once downwards and slowly upwards

void follow(long n, const double *want, double release, double *g) {
    double now = 1;
    for (int i = 0; i < n; i++) {
        now = 1 - (1 - now) * release;
        if (want[i] < now) now = want[i];
        g[i] = now;
    }
}
