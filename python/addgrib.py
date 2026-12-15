#
# Add fields to existing grib-file in a post-processing step
#
# Based on a script by Daniel Deacu
#
# Florian Weidle Nov/2024

import argparse
try:
  import tomllib
except ImportError:
  try:
     import tomli as tomllib
  except ImportError:
      sys.exit('Error: This program requires either tomllib or tomli but neither is available')
import ctypes

import eccodes as ec
import earthkit.data
# see https://earthkit-data.readthedocs.io/en/latest/examples/index.html#grib

import addgrib_utils as util
import calculations as calc

def arome_addgrib(infile, infile_old, gribformat, config_file, outfile, decum="False", dynlib="/lustre/home/fweidle/CLAEF_1k/BIN/cy46t1/../addgrib_tools/addgrib.so"):

  # make _addgrib-library a global variable
  _addgrib = util.init(dynlib)

  # Configure the logger
  current_file = __file__
  log_file = '.'.join([current_file.split('.')[0], 'log'])

  logger = util.config_logger(log_file)

#  logger.info(f'Python version: {sys.version}')

  # For grib2 we can work with index
  # Open gribfile and store index
  # f_idx = earthkit.data.from_source("file", gribfile, indexing=True)

  ds = earthkit.data.from_source("file", infile)
  ds_old = earthkit.data.from_source("file", infile_old)

  # Read config-file
  with open(config_file, "rb") as fileObj:
    #cfg = tomli.load(fileObj)
    cfg = tomllib.load(fileObj)

  # empty fieldlist
  addfield = earthkit.data.FieldList()
  for field in cfg[gribformat]:
    # Check wether field should be calculated for current time step
    if (decum == "False") and not cfg[gribformat][field]["instant"]:
      continue
    func = getattr(calc, field)
    # Call the function
    addfield += func(ds, cfg[gribformat][field], logger, ds_old, _addgrib)
  
  addfield.save(outfile, append=True)

if __name__ == '__main__':

# Ensure the current versions match the versions the script was tested with
# Now sure we want something like this in our workflow?   
#  util.check_python_version('3.11')
#  util.check_module_version(ec, '2.38.0')


  
# Read in command-line arguments
  
  parser = argparse.ArgumentParser(description="Process a string and a number.")

  parser.add_argument('--infile', type=str, required=True, help="Input file")
  parser.add_argument('--infile_old', type=str, required=True, help="Input file from previous time step, or the same for fcst range 0")
  parser.add_argument('--outfile', type=str, required=True, help="Output file")
  parser.add_argument('--grib-format', type=str, required=True, help="Base directory for output files")
  parser.add_argument('--config', type=str, required=True, help="configuration file specifying fields to add")

  args = parser.parse_args()

  infile = args.infile
  infile_old = args.infile_old
  outfile = args.outfile
  grib_format = args.grib_format
  config = args.config

#  logger.info(f'Grib-file: {infile}')
#  logger.info(f'Grib format: {grib_format}')
#  logger.info(f'Run datetime: {config}')

  arome_addgrib(infile, infile_old, grib_format, config, outfile)
 
