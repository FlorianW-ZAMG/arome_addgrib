#ifndef SNOWLINE_H
#define SNOWLINE_H

#include <stdint.h>

/* Arrays: 3-D index k*nx*ny + i*ny + j (k = level, bottom to top),
   2-D index i*ny + j. HGT in m, T in K, RH in %, topo in m,
   pniveau = pressure of each level in hPa. Result in m. */

/* operational snowline (snowline.c), Tw 1.5 C / T 3.0 C */
float *snowline(float *HGT_arr3d, float *T_arr3d, float *RH_arr3d, float *topo_arr2d,
                int64_t *pniveau, int nx, int ny, int nlev, float *zsnow_arr2d);

/* corrected snowline (snowline_v2.c), thresholds in deg C:
   v2: twb_crit 1.3, t_crit 2.5;  v3: twb_crit 1.3, t_crit 2.0 */
float *snowline_v2(float *HGT_arr3d, float *T_arr3d, float *RH_arr3d, float *topo_arr2d,
                   int64_t *pniveau, int nx, int ny, int nlev, float *zsnow_arr2d,
                   float twb_crit, float t_crit);

#endif
