#include <stdio.h>
#include <stdlib.h>
#include <stdint.h>
#include <math.h>
#include "snowline.h"

/*
 * Snowline, corrected variant (v2 / v3 of the Modellarium)
 *
 * Differences to the operational snowline() in snowline.c:
 *  - if both criteria (T and Tw) are met, the higher transition wins
 *    (snowline() always takes the T transition)
 *  - a stop level below ground is not evaluated; instead the lowest level
 *    above ground is extrapolated downwards with 6 K/km
 *  - thresholds are arguments:
 *      v2: twb_crit = 1.3, t_crit = 2.5 (deg C, as in ICON/COSMO)
 *      v3: twb_crit = 1.3, t_crit = 2.0
 *  - 5x5 smoothing ignores missing values (NaN)
 *
 * Same arrays as snowline(): 3-D index k*nx*ny + i*ny + j (levels from
 * bottom to top), 2-D index i*ny + j. HGT in m, T in K, RH in %, topo in m,
 * pniveau = pressure of each level in hPa.
 * Returns zsnow_arr2d (m), or NULL if out of memory.
 *
 * All helpers are static, so nothing clashes with snowline.c / trigger.c.
 */

#define SL_CT 273.15

static float sl_es(float T)            /* T in K; es in Pa, over water */
{
   return 610.8 * exp(17.27 * (T - SL_CT) / (T - 35.86));
}

static float sl_wetbulb(float p, float T, float rh)   /* p in Pa, rh 0..1 */
{
   const float L = 2.5e6, cp = 1005., eps = 0.622;
   float r, rs, twet, err;

   r    = rh * eps * sl_es(T) / p;
   twet = T;
   rs   = eps * sl_es(T) / p;
   err  = (L / cp) * (rs - r) - (T - twet);
   while (err > 0.2) {
      twet = twet - 0.1;
      rs   = eps * sl_es(twet) / p;
      err  = (L / cp) * (rs - r) - (T - twet);
   }
   return twet;
}

/* one column; H, T, TW from bottom to top; thresholds in K */
static float sl_column(const float *H, const float *T, const float *TW, float Z, int nlev,
                       float tc, float twc)
{
   const float gam = 0.006;
   float t, w, z, zt, zw;
   int il, up;

   /* 1. from the top downwards as long as T < twc (sic, as in snowline()) */
   il = nlev - 1;
   while (T[il] < twc && il > 0 && H[il] > Z) il--;
   il++;

   /* 2. further down to the first hit, the lowest level or the first
         level below ground */
   do {
      il--;
      t = T[il];
      w = TW[il];
   } while (t < tc && w < twc && il > 0 && H[il] > Z);

   up = (il + 1 < nlev) ? il + 1 : nlev - 1;

   if (!(H[il] > Z) || !isfinite(T[il]) || !isfinite(TW[il])) {
      /* stop level below ground (or missing): extrapolate from the lowest
         level above ground, the criteria are not met there */
      z = H[up] + (T[up] - tc) / gam;
   } else {
      /* 3. transitions between il and the level above, the higher one wins */
      zt = -INFINITY;
      zw = -INFINITY;
      if (t >= tc)
         zt = (T[il] != T[up]) ? H[il] + (H[up] - H[il]) * (tc - T[il]) / (T[up] - T[il]) : H[il];
      if (w >= twc)
         zw = (TW[il] != TW[up]) ? H[il] + (H[up] - H[il]) * (twc - TW[il]) / (TW[up] - TW[il]) : H[il];
      z = (zt > zw) ? zt : zw;
      if (z == -INFINITY) z = H[il] + (T[il] - tc) / gam;   /* nothing found: extrapolate */
   }
   if (z < 1.0) z = 0.0;
   return z;
}

/* 5x5 mean; at the border only the available points, NaN not counted */
static void sl_box_mean(const float *in, float *out, int nx, int ny, int di, int dj)
{
   int i, j, ii, jj, i1, i2, j1, j2, n;
   float sum, v;

   for (i = 0; i < nx; i++) {
      i1 = (i - di < 0) ? 0 : i - di;
      i2 = (i + di >= nx) ? nx - 1 : i + di;
      for (j = 0; j < ny; j++) {
         j1 = (j - dj < 0) ? 0 : j - dj;
         j2 = (j + dj >= ny) ? ny - 1 : j + dj;
         sum = 0.;
         n = 0;
         for (ii = i1; ii <= i2; ii++)
            for (jj = j1; jj <= j2; jj++) {
               v = in[ii*ny+jj];
               if (!isnan(v)) { sum += v; n++; }
            }
         out[i*ny+j] = (n > 0) ? sum / n : NAN;
      }
   }
}

float *snowline_v2(float *HGT_arr3d, float *T_arr3d, float *RH_arr3d, float *topo_arr2d,
                   int64_t *pniveau, int nx, int ny, int nlev, float *zsnow_arr2d,
                   float twb_crit, float t_crit)
{
   int i, j, k, n = nx * ny;
   float tc  = t_crit   + SL_CT;
   float twc = twb_crit + SL_CT;
   float *col, *raw;

   col = (float *) malloc(3 * nlev * sizeof(float));   /* H, T, Tw of one column */
   raw = (float *) malloc(n * sizeof(float));
   if (col == NULL || raw == NULL) {
      free(col);
      free(raw);
      fprintf(stderr, "snowline_v2: out of memory\n");
      return NULL;
   }

   for (i = 0; i < nx; i++) {
      for (j = 0; j < ny; j++) {
         for (k = 0; k < nlev; k++) {
            col[k]        = HGT_arr3d[k*n+i*ny+j];
            col[nlev+k]   = T_arr3d[k*n+i*ny+j];
            col[2*nlev+k] = sl_wetbulb(1e2*pniveau[k], T_arr3d[k*n+i*ny+j], 0.01*RH_arr3d[k*n+i*ny+j]);
         }
         raw[i*ny+j] = sl_column(col, col+nlev, col+2*nlev, topo_arr2d[i*ny+j], nlev, tc, twc);
      }
   }

   sl_box_mean(raw, zsnow_arr2d, nx, ny, 2, 2);

   free(col);
   free(raw);
   return zsnow_arr2d;
}
