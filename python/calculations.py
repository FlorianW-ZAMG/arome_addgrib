"""
Functions to add fields to grib-files. Some fields are calculated in python, some are calling C-programs for performance reasons.
These C-Programs should be included in a dynamic library defined in the ctypes.CDLL call.

To call a C-program the following steps have to be implemented:(
- define argtypes: data types of the fields that are passed to the C-Program
- restype: Data type of the resulting field(s) (not 100% sure whether it is really necessary)
- call the C-Function

"""
import numpy as np
from earthkit.data import FieldList

import ctypes
from numpy.ctypeslib import ndpointer

import addgrib_utils as utils

def create_fieldlist(meta_outfield, meta_clonefield, newfield):
    """
    Creates a fieldlist entry by modifying the meta data taken from an existing field that can be cloned
    """
    # Modify grib meta data
    newfield_meta = [f.metadata().override(meta_outfield) for f in meta_clonefield]

    # combine new value array with updated meta data
    outfield = FieldList.from_array(newfield, newfield_meta)
    return outfield

def scalar_wind(ds, dict, logger, *args):
    """
    Calculate wind speed (or gust speed) from horizontal wind components
    """
    logger.debug("Function scalar_wind")
    u_component = ds.sel(dict["infields"]["U"])
    v_component = ds.sel(dict["infields"]["V"])

    # Calculate new field   
    newfield = calc_windspeed(u_component.values, v_component.values)

    return create_fieldlist(dict["outfields"], ds.sel(dict["clonefield"]), newfield)

def calc_windspeed(u, v):
    return np.sqrt(u**2 + v**2)

def calc_sum(values=[]):
    return sum(values)

def total_prec(ds, dict, logger, *args):
    """
    Calculate total precipitation from Rain, Snow and Graupel components
    """
    logger.debug("Function total_prec")
        
    snow = ds.sel(dict["infields"]["SNOW"])
    rain = ds.sel(dict["infields"]["RAIN"])
    graupel = ds.sel(dict["infields"]["GRAUPEL"])

    # Calculate new field   
    newfield = calc_sum([snow.values, rain.values, graupel.values])

    return create_fieldlist(dict["outfields"], ds.sel(dict["clonefield"]), newfield)

def geopot_height(ds, dict, logger, *args, **kwargs):
    """
    Calculate orography in m from Surface Geopotential height
    """
    logger.debug("Function geopot_height")
        
    surfgeo = ds.sel(dict["infields"]["SURF_GEOPOT"])

    # Calculate new field   
    newfield = surfgeo.values * 0.102

    if ("dataonly" in kwargs):
        if (kwargs.get("dataonly")):
            return newfield

    return create_fieldlist(dict["outfields"], ds.sel(dict["clonefield"]), newfield)

def visibility(ds, dict, logger, *args):
    """
    Get fields from grib-file that are required by C-Program to calculate visibility 
    """
    logger.debug("Function visibility")

    utils._addgrib.visibility.argtypes = (ndpointer(dtype=np.float32, flags="C_CONTIGUOUS"), ndpointer(ctypes.c_float, flags="C_CONTIGUOUS"),
                                    ndpointer(dtype=np.float32, flags="C_CONTIGUOUS"), ndpointer(ctypes.c_float, flags="C_CONTIGUOUS"),
                                    ndpointer(dtype=np.float32, flags="C_CONTIGUOUS"), ndpointer(ctypes.c_float, flags="C_CONTIGUOUS"),
                                    ndpointer(dtype=np.float32, flags="C_CONTIGUOUS"), ndpointer(ctypes.c_float, flags="C_CONTIGUOUS"), 
                                    ctypes.c_int, ndpointer(ctypes.c_float, flags="C_CONTIGUOUS"))

    utils._addgrib.visibility.restype = ndpointer(ctypes.c_float, flags="C_CONTIGUOUS")

    # get required fields from grib-file
    press = ds.sel(dict["infields"]["PRESS"])
    temp = ds.sel(dict["infields"]["TEMP"])
    lwc = ds.sel(dict["infields"]["LWC"])
    rh = ds.sel(dict["infields"]["RHUM"])  

    visibility = np.zeros(temp.sel(level=50).values.shape[1], dtype=np.float32)
    
    utils._addgrib.visibility(np.float32(press.sel(level=15).values), np.float32(press.sel(level=50).values),
                        np.float32(temp.sel(level=15).values), np.float32(temp.sel(level=50).values),
                        np.float32(rh.sel(level=15).values*dict["factors"]["RHUM"]), np.float32(rh.sel(level=50).values*dict["factors"]["RHUM"]),
                        np.float32(lwc.sel(level=15).values), np.float32(lwc.sel(level=50).values), 
                        temp.sel(level=50).values.shape[1], visibility)   

    return create_fieldlist(dict["outfields"], ds.sel(dict["clonefield"]), visibility)


def temponheights(ds, dict, logger, *args):
    """
    Calculate temperature on given heights
    """
    import earthkit as ek
    logger.debug("Function temponheights")

    utils._addgrib.temponheights.argtypes = (ndpointer(dtype=np.float32, flags="C_CONTIGUOUS", ndim=3), ndpointer(ctypes.c_float, flags="C_CONTIGUOUS", ndim=3), 
                            ctypes.c_int, ctypes.c_int, ctypes.c_int, ctypes.c_float,
                            ndpointer(ctypes.c_float, flags="C_CONTIGUOUS"))

    utils._addgrib.temponheights.restype = ndpointer(ctypes.c_float, flags="C_CONTIGUOUS")

    # Read the required fields from GRIB and write them into 3D xarrays
    geopot = ds.sel(dict["infields"]["GEOPOT"]).to_xarray(variable_key="param_level")
    temp = ds.sel(dict["infields"]["TEMP"]).to_xarray(variable_key="param_level")

    outdict = dict.copy()  
    t_heights = ek.data.FieldList()

    # Loop over the requested height levels
    for levels in dict["outfields"]["level"]:
        # create an empty result array
        # The access to the nx/ny values is a bit awkward and dangerous. But the resulting array is not of the same size when reading grib1
        # files (6 dimension) or grib2 (5 dimensions)
        height = np.zeros(temp['t'].values.shape[-2]* temp['t'].values.shape[-1], dtype=np.float32)
 
        # Call c-Routine. 3-d array of shape (nlev, nx, ny) translates to c-array of size (nlev*nx*ny). To loop through this array the gridpoints can be accessed
        # in c by arr[k*nx*ny+i*ny+j] where k is the loopvariable over nlev, i for nx and j for ny.
        utils._addgrib.temponheights(np.squeeze(geopot['z'].values/9.81), np.squeeze(temp['t'].values), 
                                temp['t'].values.shape[-2], temp['t'].values.shape[-1], len(dict["infields"]["TEMP"]["level"]),
                                levels, height)

        outdict["outfields"]["level"] = levels
        t_heights += create_fieldlist(outdict["outfields"], ds.sel(dict["clonefield"]), height)

    return t_heights

def snowline(ds, dict, logger, *args):
    """
    Calculate snowfall line
    """
    logger.debug("Function snowline")

    utils._addgrib.snowline.argtypes = (ndpointer(dtype=np.float32, flags="C_CONTIGUOUS", ndim=3), ndpointer(ctypes.c_float, flags="C_CONTIGUOUS", ndim=3), 
                            ndpointer(ctypes.c_float, flags="C_CONTIGUOUS", ndim=3),ndpointer(ctypes.c_float, flags="C_CONTIGUOUS", ndim=2), 
                            ndpointer(ctypes.c_int64, flags="C_CONTIGUOUS"), ctypes.c_int, ctypes.c_int, ctypes.c_int,
                            ndpointer(ctypes.c_float, flags="C_CONTIGUOUS"))

    utils._addgrib.snowline.restype = ndpointer(ctypes.c_float, flags="C_CONTIGUOUS")

    # Read the required fields from GRIB and write them into 3D xarrays
    geopot = ds.sel(dict["infields"]["GEOPOT"]).to_xarray(variable_key="param_level")
    temp = ds.sel(dict["infields"]["TEMP"]).to_xarray(variable_key="param_level")
    rhum = ds.sel(dict["infields"]["RHUM"]).to_xarray(variable_key="param_level")
    orog = ds.sel(dict["infields"]["SURF_GEOPOT"]).to_xarray(variable_key="param_level")

    # Turn order of pressure levels to meet the order of the 3D Arrays
    pniveaus = dict["infields"]["TEMP"]["level"]
    pniveaus.reverse()       
 
    # create an empty result array
    # The access to the nx/ny values is a bit awkward and dangerous. But the resulting array is not of the same size when reading grib1
    # files (6 dimension) or grib2 (5 dimensions)
    zsnow = np.zeros(temp['t'].values.shape[-2]* temp['t'].values.shape[-1], dtype=np.float32)
 
    # Call c-Routine. 3-d array of shape (nlev, nx, ny) translates to c-array of size (nlev*nx*ny). To loop through this array the gridpoints can be accessed
    # in c by arr[k*nx*ny+i*ny+j] where k is the loopvariable over nlev, i for nx and j for ny. Relative humidity is not in the same units in grib1 and grib2,
    # so we multiply by a factor given in the config-file
    # Variant from the config: type = 0 (default) operational snowline,
    # type = 2 snowline_v2 with thresholds twb_crit / t_crit in deg C (default 1.3 / 2.5; t_crit = 2.0 gives v3)
    c_snowline = utils._addgrib.snowline
    thresholds = ()
    if dict.get("type", 0) == 2:
        c_snowline = utils._addgrib.snowline_v2
        c_snowline.argtypes = utils._addgrib.snowline.argtypes + (ctypes.c_float, ctypes.c_float)
        c_snowline.restype = utils._addgrib.snowline.restype
        thresholds = (dict.get("twb_crit", 1.3), dict.get("t_crit", 2.5))
    elif dict.get("type", 0) != 0:
        raise ValueError(f"snowline: unknown type {dict['type']} in config, allowed: 0, 2")

    c_snowline(np.squeeze(geopot['z'].values/9.81), np.squeeze(temp['t'].values), 
                            np.squeeze(rhum[list(rhum.data_vars)[0]].values*dict["factors"]["RHUM"]), np.squeeze(orog[list(orog.data_vars)[0]].values/9.81),
                            np.array(pniveaus), temp['t'].values.shape[-2], temp['t'].values.shape[-1], len(dict["infields"]["TEMP"]["level"]),
                            zsnow, *thresholds)
    return create_fieldlist(dict["outfields"], ds.sel(dict["clonefield"]), zsnow)

def trigger(ds, dict, logger, *args):
    """
    Calculate convective temperature
    """
    logger.debug("Function trigger")

    utils._addgrib.trigger.argtypes = (ndpointer(dtype=np.float32, flags="C_CONTIGUOUS", ndim=3), ndpointer(ctypes.c_float, flags="C_CONTIGUOUS", ndim=3), 
                            ndpointer(ctypes.c_float, flags="C_CONTIGUOUS", ndim=3), ndpointer(ctypes.c_float, flags="C_CONTIGUOUS", ndim=2), 
                            ndpointer(ctypes.c_float, flags="C_CONTIGUOUS", ndim=2),
                            ndpointer(ctypes.c_float, flags="C_CONTIGUOUS"), ctypes.c_int, ctypes.c_int, ctypes.c_int,
                            # ndpointer(ctypes.c_int64, flags="C_CONTIGUOUS"), ctypes.c_int, ctypes.c_int, ctypes.c_int,
                            ndpointer(ctypes.c_float, flags="C_CONTIGUOUS"))

    utils._addgrib.trigger.restype = ndpointer(ctypes.c_float, flags="C_CONTIGUOUS")

    # Read the required fields from GRIB and write them into 3D xarrays
    geopot = ds.sel(dict["infields"]["GEOPOT"]).to_xarray(variable_key="param_level")
    temp = ds.sel(dict["infields"]["TEMP"]).to_xarray(variable_key="param_level")
    rhum = ds.sel(dict["infields"]["RHUM"]).to_xarray(variable_key="param_level")
    orog = ds.sel(dict["infields"]["SURF_GEOPOT"]).to_xarray(variable_key="param_level")
    surf_press = ds.sel(dict["infields"]["SURF_PRESS"]).to_xarray(variable_key="param_level")

    # Turn order of pressure levels to meet the order of the 3D Arrays
    pniveaus = dict["infields"]["TEMP"]["level"]
    pniveaus.reverse()  
    
    test = np.float32(np.array(pniveaus))
    # create an empty result array
    # The access to the nx/ny values is a bit awkward and dangerous. But the resulting array is not of the same size when reading grib1
    # files (6 dimension) or grib2 (5 dimensions)
    Tausl = np.zeros(temp['t'].values.shape[-2]* temp['t'].values.shape[-1], dtype=np.float32)

    # Call c-Routine. 3-d array of shape (nlev, nx, ny) translates to c-array of size (nlev*nx*ny). To loop through this array the gridpoints can be accessed
    # in c by arr[k*nx*ny+i*ny+j] where k is the loopvariable over nlev, i for nx and j for ny.
    utils._addgrib.trigger(np.squeeze(geopot['z'].values/9.81), np.squeeze(temp['t'].values), 
                            np.squeeze(rhum[list(rhum.data_vars)[0]].values*dict["factors"]["RHUM"]), np.squeeze(surf_press['sp'].values/100.),
                            np.squeeze(orog[list(orog.data_vars)[0]].values/9.81), test, temp['t'].values.shape[-2], 
                            # np.squeeze(orog['unknown'].values[:,:,:,:,:,:]), np.array(pniveaus), temp['t'].values.shape[4], 
                            temp['t'].values.shape[-1], len(dict["infields"]["TEMP"]["level"]), Tausl)

    # Security check, used for testing but maybe it makes sense to include it here?
    if any(np.isinf(Tausl)):
        logger.warning("Infinity values found in trigger, set to -999")
        Tausl[Tausl == np.inf] = -9999.99
        
    return create_fieldlist(dict["outfields"], ds.sel(dict["clonefield"]), Tausl)

def showalter(ds, dict, logger, ds_prev, internal=False, *args):
    """ 
    Call c-routines to calculate showalter index
    """
    logger.debug("Function showalter")
    utils._addgrib.showalter.argtypes = (ndpointer(ctypes.c_float, flags="C_CONTIGUOUS", ndim=1), ndpointer(ctypes.c_float, flags="C_CONTIGUOUS"), 
                            ndpointer(ctypes.c_float, flags="C_CONTIGUOUS"), ctypes.c_int, 
                            ndpointer(ctypes.c_float, flags="C_CONTIGUOUS"))

    utils._addgrib.showalter.restype = ndpointer(ctypes.c_float, flags="C_CONTIGUOUS")

    # Read the required fields from GRIB
    temp = ds.sel(dict["infields"]["TEMP"])
    rh = ds.sel(dict["infields"]["RH850"]) 

    showalter_1d = np.zeros(temp.sel(level=850).values.shape[1], dtype=np.float32)

    utils._addgrib.showalter(np.float32(temp.sel(level=850).values-273.15).flatten(), np.float32(temp.sel(level=500).values-273.15).flatten(), 
                    np.float32(rh.sel(level=850).values*dict["factors"]["RH850"]).flatten(), temp.sel(level=850).values.shape[1], showalter_1d)   

    # showalter is also used for GeoSphere weather symbols, so we need to check whether we need to call create_fieldlist or simply return the results
    if internal:
        return showalter_1d
    else:    
        return create_fieldlist(dict["outfields"], ds.sel(dict["clonefield"]), showalter_1d)

def symbol_ww(ds, dict, logger, ds_prev, *args):

    """ 
    Call c-routines to calculate weather symbol and synoptic weahter code. Decumulation of accumulated fields is done in c-program 
    """
    import earthkit as ek
    logger.debug("Function symbol_ww")

    utils._addgrib.symbolww.argtypes = (ndpointer(ctypes.c_float, flags="C_CONTIGUOUS", ndim=2), ndpointer(ctypes.c_float, flags="C_CONTIGUOUS", ndim=2), 
                               ndpointer(ctypes.c_float, flags="C_CONTIGUOUS", ndim=2), ndpointer(ctypes.c_float, flags="C_CONTIGUOUS", ndim=2), 
                               ndpointer(ctypes.c_float, flags="C_CONTIGUOUS", ndim=2), ndpointer(ctypes.c_float, flags="C_CONTIGUOUS", ndim=2), 
                               ndpointer(ctypes.c_float, flags="C_CONTIGUOUS", ndim=2), ndpointer(ctypes.c_float, flags="C_CONTIGUOUS", ndim=1), 
                               ctypes.c_int,
                               ndpointer(ctypes.c_int, flags="C_CONTIGUOUS"), ndpointer(ctypes.c_int, flags="C_CONTIGUOUS"))

    utils._addgrib.symbolww.restype = ndpointer(ctypes.c_int, flags="C_CONTIGUOUS")

    # Read the required fields from GRIB
    rain = ds.sel(dict["infields"]["RAIN"])
    rain_previous = ds_prev.sel(dict["infields"]["RAIN"])
    snow = ds.sel(dict["infields"]["SNOW"])
    snow_previous = ds_prev.sel(dict["infields"]["SNOW"])
    grpl = ds.sel(dict["infields"]["GRAUPEL"])
    grpl_previous = ds_prev.sel(dict["infields"]["GRAUPEL"])
    totcc = ds.sel(dict["infields"]["TOTCC"])

    showalter_1d = showalter(ds, dict, logger, ds_prev, internal=True)

    try:
        np_rainprev = np.float32(rain_previous.values)
        np_snowprev = np.float32(snow_previous.values)
        np_grplprev = np.float32(grpl_previous.values)
    except:
        # If the above test fails we assume that none of the accumulated fields are present in previous timestep (e.g. in fcst-range 0)
        np_rainprev = np.zeros(rain.values.shape, dtype=np.float32)
        np_snowprev = np.zeros(snow.values.shape, dtype=np.float32)
        np_grplprev = np.zeros(grpl.values.shape, dtype=np.float32)
    
    SYMB = np.zeros(rain.values.shape[1], dtype=np.int32)
    WW = np.zeros(rain.values.shape[1], dtype=np.int32)

    utils._addgrib.symbolww(np.float32(rain.values), np_rainprev, np.float32(snow.values), np_snowprev, 
                   np.float32(grpl.values), np_grplprev,
                   np.float32(totcc.values)*dict["factors"]["TOTCC"], showalter_1d, rain.values.shape[1], SYMB, WW)
    sym_ww_fields = ek.data.FieldList()

    outdict = {}
    # Hard coded number of outfields
    for entry in range(2):
        for field in dict["outfields"]:
            outdict.update({field: dict["outfields"][field][entry]})
            # This is a bit nasty hardcoding....
            if dict["outfields"][field][entry] == 234:
                sym_ww_fields += create_fieldlist(outdict, ds.sel(dict["clonefield"]), SYMB)
            elif dict["outfields"][field][entry] == 233:
                sym_ww_fields += create_fieldlist(outdict, ds.sel(dict["clonefield"]), WW)
    return sym_ww_fields
