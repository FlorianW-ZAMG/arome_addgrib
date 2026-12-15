/*
 * Self test for snowline() and snowline_v2()
 * Reference values: handover "Schneefallgrenze v1-v5", section 8.1
 * (single columns; on a 1x1 field the 5x5 mean is the identity).
 *
 *   make test            (from src/)
 */
#include <stdio.h>
#include <math.h>
#include <stdint.h>
#include "../snowline.h"

#define NLEV 13

static int64_t plev[NLEV] = {1000, 975, 950, 925, 900, 850, 800, 750, 700, 650, 600, 550, 500};
/* standard atmosphere heights, unrounded (the handover table shows them rounded to 1 m) */
static float   hlev[NLEV] = {110.88, 323.38, 540.33, 761.96, 988.49, 1457.29, 1948.97, 2466.2,
                             3012.15, 3590.65, 4206.38, 4865.17, 5574.38};

typedef struct {
   const char *name;
   float tc[NLEV];   /* deg C, 1000 -> 500 hPa */
   float rh;         /* % */
   float topo;
   float v0, v2, v3;
} Case;

static Case cases[] = {
 {"A feucht",     {8.0, 6.62, 5.21, 3.77, 2.3, -0.75, -3.95, -7.31, -10.86, -14.62, -18.62, -22.9, -27.51}, 95, 100, 1067, 1099, 1099},
 {"B trocken",    {8.0, 6.62, 5.21, 3.77, 2.3, -0.75, -3.95, -7.31, -10.86, -14.62, -18.62, -22.9, -27.51}, 40, 100,  880,  957, 1034},
 {"C kalt",       {0.0, -1.38, -2.79, -4.23, -5.7, -8.75, -11.95, -15.31, -18.86, -22.62, -26.62, -30.9, -35.51}, 80, 100, 0, 0, 0},
 {"D Berg",       {10.0, 8.62, 7.21, 5.77, 4.3, 1.25, -1.95, -5.31, -8.86, -12.62, -16.62, -20.9, -25.51}, 85, 1500, 1165, 1208, 1291},
 {"E Berg kalt",  {4.0, 2.62, 1.21, -0.23, -1.7, -4.75, -7.95, -11.31, -14.86, -18.62, -22.62, -26.9, -31.51}, 85, 1500, 165, 208, 291},
 {"F Inversion",  {-1.0, -2.38, -3.79, -5.23, 3.3, 0.25, -12.95, -16.31, -19.86, -23.62, -27.62, -31.9, -36.51}, 90, 100, 1034, 1203, 1203},
 {"G maessig",    {6.0, 4.62, 3.21, 1.77, 0.3, -2.75, -5.95, -9.31, -12.86, -16.62, -20.62, -24.9, -29.51}, 65, 300, 572, 649, 726},
 {"H Berg knapp", {9.0, 7.62, 6.21, 4.77, 3.3, 0.25, -2.95, -6.31, -9.86, -13.62, -17.62, -21.9, -26.51}, 85, 1500, 999, 1041, 1124},
};

static int nfail = 0;

static void check(const char *what, const char *name, float got, float want, float tol)
{
   int ok = fabsf(got - want) <= tol;
   if (!ok) nfail++;
   printf("  %-3s %-13s got %7.1f  want %7.1f  %s\n", what, name, got, want, ok ? "ok" : "FAIL");
}

int main(void)
{
   float H[NLEV], T[NLEV], RH[NLEV], z;
   int ic, k, nc = sizeof(cases) / sizeof(cases[0]);

   printf("single columns (handover 8.1)\n");
   for (ic = 0; ic < nc; ic++) {
      Case *c = &cases[ic];
      for (k = 0; k < NLEV; k++) {
         H[k]  = hlev[k];
         T[k]  = c->tc[k] + 273.15f;
         RH[k] = c->rh;
      }
      snowline(H, T, RH, &c->topo, plev, 1, 1, NLEV, &z);
      check("v0", c->name, z, c->v0, 1.0);
      snowline_v2(H, T, RH, &c->topo, plev, 1, 1, NLEV, &z, 1.3, 2.5);
      check("v2", c->name, z, c->v2, 1.0);
      snowline_v2(H, T, RH, &c->topo, plev, 1, 1, NLEV, &z, 1.3, 2.0);
      check("v3", c->name, z, c->v3, 1.0);
   }

   printf("field 4x5, uniform column A: smoothing keeps the value\n");
   {
      enum { NX = 4, NY = 5, N = NX * NY };
      float H3[NLEV*N], T3[NLEV*N], R3[NLEV*N], Z2[N], out[N];
      int i;
      for (k = 0; k < NLEV; k++)
         for (i = 0; i < N; i++) {
            H3[k*N+i] = hlev[k];
            T3[k*N+i] = cases[0].tc[k] + 273.15f;
            R3[k*N+i] = cases[0].rh;
         }
      for (i = 0; i < N; i++) Z2[i] = cases[0].topo;
      snowline_v2(H3, T3, R3, Z2, plev, NX, NY, NLEV, out, 1.3, 2.5);
      check("v2", "corner", out[0], cases[0].v2, 1.0);
      check("v2", "last", out[N-1], cases[0].v2, 1.0);
   }

   printf("\n%s (%d failures)\n", nfail ? "FAILED" : "ALL TESTS PASSED", nfail);
   return nfail ? 1 : 0;
}
