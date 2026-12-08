## Build with make

    cd src
    make                  # ATOS, Intel classic (icc/ifort), default
    make COMP=intelx      # Cray / Intel oneAPI (icx/ifx)
    make COMP=gnu         # gcc/gfortran
    make test             # self test of the snowline routines
    make clean

Load the modules listed below first. The manual commands below do the same.

## Snowline routines

| Routine | File | Variant |
|---|---|---|
| `snowline(HGT, T, RH, topo, pniveau, nx, ny, nlev, zsnow)` | `snowline.c` | operational (Steinacker), Tw 1.5 C / T 3.0 C, unchanged |
| `snowline_v2(HGT, T, RH, topo, pniveau, nx, ny, nlev, zsnow, twb_crit, t_crit)` | `snowline_v2.c` | corrected: higher transition wins, no evaluation below ground; thresholds in deg C |

`snowline_v2` with `twb_crit=1.3, t_crit=2.5` is v2, with `twb_crit=1.3, t_crit=2.0` v3.
Arrays as for `snowline` (3-D index `k*nx*ny + i*ny + j`, levels bottom to top;
`pniveau` int64 in hPa); `twb_crit` and `t_crit` are passed as C `float`.

## Python wrapper (`python/`)

`python/` holds the addgrib wrapper (`addgrib.py`, `calculations.py`, `addgrib_utils.py`,
`config_addgrib_AT10.toml`). The snowline variant is chosen in the config section
`[grb.snowline]` / `[grb2.snowline]`. **Operational setting: v3**

    type = 2              # 0 = former operational snowline, 2 = snowline_v2
    twb_crit = 1.3        # type 2 only, deg C
    t_crit = 2.0          # type 2 only, deg C (2.0 = v3, 2.5 = v2)

Without `type` the former snowline (type 0) is used; without `twb_crit` / `t_crit`
type 2 uses 1.3 / 2.5 (v2). Only one variant is written per run (same GRIB parameter).
`type = 2` needs an `addgrib.so` that contains `snowline_v2` (build with `make`).

## How to compile manually and build a shared object library on ATOS


module load prgenv/intel  
module load intel/2021.4.0  



icc -Wall -fPIC -c snowline.c  
icc -Wall -fPIC -c snowline_v2.c  
icc -Wall -fPIC -c visibility.c  
icc -Wall -fPIC -c trigger.c  
icc -Wall -fPIC -c symbol_ww.c  
icc -Wall -fPIC -c temponheights.c  
ifort -fPIC -c VertIntpolLinExtra.f90  
ifort -fPIC -c func_show.f  
ifort -fPIC -c make_symbol_and_ww.f90  
icc -fPIC -c symbol_ww.c -o symbol_ww.o  
icc -g -std=c89 -fPIC -c showalter.c -o showalter.o  

ifort -shared -o addgrib.so snowline.o snowline_v2.o trigger.o visibility.o make_symbol_and_ww.o symbol_ww.o func_show.o showalter.o  VertIntpolLinExtra.o temponheights.o -Wl,--allow-multiple-definition

## Compilation on CRAY with INTEL 2401
module swap PrgEnv-cray PrgEnv-intel/8.6.0  
module load intel-oneapi/2024.1  
module load tbb  
module load cray-pals  
module unload cray-libsci perftools-base  
export LD_LIBRARY_PATH=/lustre/home/test-user/benchmarks/LIBS/available/all/lib:$LD_LIBRARY_PATH  

icx -Wall -fPIC -c snowline.c  
icx -Wall -fPIC -c snowline_v2.c  
icx -Wall -fPIC -c visibility.c  
icx -Wall -fPIC -c trigger.c  
icx -Wall -fPIC -Wno-error=implicit-function-declaration -c symbol_ww.c  
icx -Wall -fPIC -c temponheights.c  
ifx  -fPIC -c VertIntpolLinExtra.f90  
ifx  -fPIC -c func_show.f  
ifx  -fPIC -c make_symbol_and_ww.f90
icx -fPIC -Wno-error=implicit-function-declaration -c symbol_ww.c -o symbol_ww.o
icx -g -std=c89 -fPIC -c showalter.c -o showalter.o

ifx -shared -o addgrib.so snowline.o snowline_v2.o trigger.o visibility.o make_symbol_and_ww.o symbol_ww.o func_show.o showalter.o  VertIntpolLinExtra.o temponheights.o -Wl,--allow-multiple-definition


