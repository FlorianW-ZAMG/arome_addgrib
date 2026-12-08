#Some useful adminstration functions

import sys
import ctypes
import logging

def init(dynlib):
  global _addgrib 
  _addgrib = ctypes.CDLL(dynlib)

def check_python_version(required_version):
  """ Args:
    required_version (str): required version (e.g. '3.8')     
  """
  req_vers = tuple(map(int, required_version.split('.')[:2]))
  sys_vers = sys.version_info  # current version

  if (sys_vers.major, sys_vers.minor) != req_vers:
    raise Exception(f'Python {req_vers[0]}.{req_vers[1]} is required, ' 
                    f'but current version is {sys_vers.major}.{sys_vers.minor}')

  
def check_module_version(module, required_version):
  """ Args:
        module (str): module name
        required_version (str) : required version
  """
  module_name = module.__name__
  installed_version = module.__version__
  logger = logging.getLogger('my_logger')
  logger.info(f'Module: {module_name}, installed version: {installed_version}')
  
  if installed_version != required_version:
    raise Exception(f'{module_name} version {required_version} is required, '
                      f'but version {installed_version} is installed!')

def config_logger(log_file):
  """ Configure the logger
  """
# Create a logger object
  logger = logging.getLogger('my_logger')
  logger.setLevel(logging.DEBUG)

# Handler to log messages to stdout
  stdout_handler = logging.StreamHandler(sys.stdout)
  
# Create a file handler to log messages to a file
  try:
    file_handler = logging.FileHandler(log_file, mode='w')
#    file_handler.setLevel(logging.DEBUG)
  except PermissionError:
    print("Error: Unable to create log file due to permission issues.")
    raise
  
# Define the log message format
  formatter = logging.Formatter('%(asctime)s - %(name)s - %(levelname)s - %(message)s')
  file_handler.setFormatter(formatter)

# Attach the handlers to the logger
  logger.addHandler(stdout_handler)
  logger.addHandler(file_handler)
  return logger
